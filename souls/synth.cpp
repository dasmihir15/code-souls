// Code Souls ensemble. Full renders use f32 stereo; frame ranges use PCM16.
// Plucked instruments share cached, stretched partials. Each string note has
// its own ensemble of slowly wandering bows. No sound fonts or samples.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <map>
#include <utility>
#include <vector>

using namespace std;
constexpr int rate = 44100;
constexpr double tau = 6.283185307179586;
constexpr int tableSize = 4096;
using Wave = vector<float>;

static double hz(int key) { return 440 * exp2((key - 69) / 12.); }
static double smooth(double x) {
    x = clamp(x, 0., 1.);
    return x*x*(3-2*x);
}

#include "band.h"

static Wave hammer(int key, char voice) {
    bool bell = voice == 'b', harp = voice == 'h';
    double f = hz(key);
    Wave sample(rate * 6);
    int strings = bell || harp || key < 40 ? 1 : 3;
    double stiffness = bell ? 0 : harp ? .00007 : .00020 + .00014 * pow((key-52)/19.,2);
    for (int k=1; k<=20; ++k) {
        double partial = k*sqrt(1+stiffness*(k*k-1));
        if (bell) {
            constexpr double modes[] = {1,2.003,3.011,4.086,5.43};
            if (k>5) break;
            partial = modes[k-1];
        }
        if (partial*f>12000) break;
        double a = exp(-partial*f/(harp ? 3850:2020))/pow(k,harp ? 1.15:1.34);
        if (bell) a = k==1 ? .75 : k==2 ? .25 : .10/k;
        else if (harp) a *= .91*abs(sin(k*1.12));
        else a *= abs(sin(k*.43)) * 2.12;
        if (key<47 && k==1) a *= .72;
        if (key>64) a *= 1.12;
        double decay = (harp? 2.05:bell? 1.24:.64) * pow(f/300.,.33) + .15*k + .056*k*k;
        double step = exp(-decay/rate);
        for (int s=0; s<strings; ++s) {
            double omega = tau * partial*f * (s==1?1.0013:s==2?.9983:1.) / rate;
            double phase = k*k*.07+s*.31;
            double prev = sin(phase-omega)/step, now = sin(phase);
            double coeff = 2*step*cos(omega), gain = a / strings;
            int count = min(int(sample.size()),int(10*rate/decay));
            for(int n=0; n<count; ++n) {
                sample[n] += now * gain;
                double next = coeff*now - step*step*prev;
                prev = now;
                now = next;
            }
        }
    }
    for (int n=0; n<int(sample.size()); ++n) {
        double t = double(n)/rate;
        sample[n] *= smooth(t/(harp?.0015:bell?.008:.004)) * (.78 + .35*exp(-t*13));
    }
    return sample;
}

static Wave bow(int key) {
    Wave table(tableSize+1);
    for(int h=1; h<=40; ++h) {
        double f = hz(key)*h;
        if (f>8500) break;
        double level = (1 + .7*exp(-pow((f-540)/200.,2)) + .34*exp(-pow((f-1600)/390.,2)))
                     * exp(-f/2900) / pow(h,1.03);
        for(int i=0;i<=tableSize;++i)
            table[i] += level * sin(tau*i*h/tableSize+.37*h*h);
    }
    return table;
}

struct Note {
    int start, hold, key;
    char kind;
    float left, right;
    float send = 1;
    const Wave* wave;
    array<double,6> phases, steps;
    double envelope = 0;
    bool done(int i) const {
        if(kind=='s') return i >= hold+rate*8/10;
        return i>=min(int(wave->size()),hold+rate*6/10);
    }
    float tick(int i) {
        if(kind!='s') {
            double damp = i<=hold ? 1 : exp(-band::damping(kind)*(i-hold)/rate);
            return (*wave)[i]*damp;
        }
        if (i%128==0) {
            double t = double(i)/rate, f = hz(key)*tableSize/rate;
            for(int j=0;j<6;++j) {
                double vibrato = sin(tau*(4.55+.119*j)*t+j*2.4+key);
                double drift = sin(1.7*t + key*j)*.0016;
                steps[j] = f*(1+(j-2.5)*.0022+.0033*vibrato+drift);
            }
        }
        double sum = 0;
        for(int j=0;j<6;++j) {
            int a = int(phases[j]);
            sum += (*wave)[a] + (phases[j]-a)*((*wave)[a+1]-(*wave)[a]);
            phases[j] += steps[j];
            if(phases[j]>=tableSize) phases[j] -= tableSize;
        }
        envelope = smooth(double(i)/min(hold*.48,rate*.64)) *
                   smooth(double(hold+rate*.8-i)/(rate*.86));
        return sum*envelope*.24;
    }
};

// An orthogonal feedback matrix keeps the late reflections diffuse.
struct Room {
    array<int,8> lengths = {1493, 1601, 1867, 2029, 2237, 2411, 2609, 2833};
    array<Wave,8> lines;
    array<float,8> low{};
    array<int,8> pos{};
    Room() { for(int j=0;j<8;++j) lines[j].resize(lengths[j]); }
    void process(float& l, float& r) {
        float sum=0;
        for(int j=0;j<8;++j) {
            low[j] += .47f*(lines[j][pos[j]]-low[j]);
            sum += low[j];
        }
        for(int j=0;j<8;++j) {
            float input = j%2 ? l:r;
            lines[j][pos[j]] = (j<4?input:-input) + .863f*(low[j]-.25f*sum);
            if(++pos[j]==lengths[j]) pos[j]=0;
        }
        l += .124f*(low[0]-low[2]+low[5]-low[7]);
        r += .124f*(low[1]-low[3]+low[4]-low[6]);
    }
};

int main(int argc, char** argv) {
    if(argc!=3 && argc!=5) return 1;
    double beat = 60./atof(argv[1]);
    int length = int(rate*atof(argv[2]));
    bool preview = argc==5;
    int first = preview ? atoi(argv[3]) : 0;
    int end = preview ? atoi(argv[4]) : length;
    if(first<0 || first>=end || end>length) return 1;
    // Include the longest sustained notes, their release and the room tail.
    // Seeking to the last bar needn't synthesize the preceding movements.
    int warmup = max(0,first-9*rate);
    map<pair<char,int>, Wave> timbres;
    vector<Note> notes;
    double t,dyn,duration,pan;
    char kind;
    int key;
    while(cin >> t >> kind >> key >> duration >> dyn >> pan) {
        if(key<21 || key>100 || duration<=0 || t<-.2 || t>5000) return 2;
        bool chamber = string_view("phsb").find(kind) != string_view::npos;
        double gain = dyn*(kind=='s'?.065:kind=='p'?.14:kind=='b'?.141:kind=='h'?.161:.14);
        double angle=(pan+1)*tau/8;
        Note n{};
        n.start = max(0,int(rate*(.08+t*beat)));
        if(n.start<warmup || n.start>=end) continue;
        n.hold = int(rate*duration*beat);
        n.left = gain*cos(angle);
        n.right = gain*sin(angle);
        n.key = key;
        n.kind = kind;
        if(!chamber) n.send = band::send(kind);
        for(int j=0;j<6;++j) n.phases[j] = (j*1237 + n.start + 517*key)%tableSize;
        notes.push_back(n);
    }
    Room room;
    vector<Note*> playing;
    size_t cursor=0;
    array<float,4096> out;
    array<unsigned char,8192> pcm;
    for (int i=warmup;i<end;++i) {
        while(cursor<notes.size() && notes[cursor].start<=i) {
            auto& n = notes[cursor++];
            // Start sending audio as soon as the first chord is ready.
            auto& wave = timbres[{n.kind,n.key}];
            if(wave.empty()) {
                if(n.kind=='s') wave = bow(n.key);
                else if(n.kind=='p' || n.kind=='h' || n.kind=='b') wave = hammer(n.key,n.kind);
                else wave = band::sound(n.kind,n.key);
            }
            n.wave = &wave;
            playing.push_back(&n);
        }
        float l=0,r=0,dryL=0,dryR=0;
        for(size_t j=0;j<playing.size();) {
            auto& note = *playing[j];
            int age = i-note.start;
            if(note.done(age)) {
                playing[j] = playing.back();
                playing.pop_back();
                continue;
            }
            float x = note.tick(age);
            float wet = x*note.send;
            l += wet*note.left;
            r += wet*note.right;
            dryL += (x-wet)*note.left;
            dryR += (x-wet)*note.right;
            ++j;
        }
        room.process(l,r);
        l += dryL;
        r += dryR;
        if(i<first) continue;
        double fade = smooth((length-i)/(rate*1.35));
        int k = 2*((i-first)%2048);
        out[k] = .89*fade*tanh(l*2.35);
        out[k+1] = .89*fade*tanh(r*2.35);
        if(k==4094 || i==end-1) {
            if(preview) {
                for(int j=0;j<k+2;++j) {
                    uint16_t value = uint16_t(lround(out[j]*32767));
                    pcm[2*j] = value & 255;
                    pcm[2*j+1] = value >> 8;
                }
                cout.write(reinterpret_cast<char*>(pcm.data()),(k+2)*2);
            } else {
                cout.write(reinterpret_cast<char*>(out.data()),(k+2)*sizeof(float));
            }
            if(!cout) return 1;
        }
    }
}
