// Code Souls instruments. Generated once per voice and pitch per performance.
// The same timbre must be available after a seek with no previous random state.
#pragma once
#include <string_view>

namespace band {
struct Noise {
    uint32_t state;
    double next() {
        state = 1664525u * state + 1013904223u;
        return double(state) / 2147483648. - 1.;
    }
};

struct LowPass {
    double alpha, y = 0;
    explicit LowPass(double f) : alpha(1 - exp(-tau * f / rate)) {}
    double operator()(double x) { return y += alpha * (x - y); }
};

enum Filter { Band, Low, High };
struct Resonator {
    double b0, b1, b2, a1, a2, s0 = 0, s1 = 0;
    Resonator(double f, double q, Filter mode = Band) { set(f, q, mode); }
    void set(double f, double q, Filter mode) {
        double w = tau * f / rate, c = cos(w), alpha = sin(w) / (2*q), d = 1 + alpha;
        a1 = -2*c/d;
        a2 = (1-alpha)/d;
        if (mode == Band) {
            b0 = alpha/d;
            b1 = 0;
            b2 = -b0;
        } else {
            b0 = b2 = (mode == Low ? 1-c : 1+c) * .5/d;
            b1 = (mode == Low ? 2 : -2) * b0;
        }
    }
    double operator()(double x) {
        double y = x*b0 + s0;
        s0 = x*b1 + s1 - y*a1;
        s1 = x*b2 - y*a2;
        return y;
    }
};

// Phase in cycles. Interpolate for the inharmonic string and pickup models.
inline double sine(double phase) {
    static const auto wave = [] {
        array<double, tableSize+1> table{};
        for (int i = 0; i <= tableSize; i++) table[i] = sin(tau*i/tableSize);
        return table;
    }();
    double x = (phase - floor(phase))*tableSize;
    int i = min(tableSize - 1, int(x));
    return wave[i] + (x-i)*(wave[i+1]-wave[i]);
}

static Wave cello(double f, Noise noise) {
    Wave table(tableSize+1), result(4*rate);
    for (int k = 1; k <= 40 && f*k < 13000; ++k) {
        auto peak = [&](double center, double width) { return exp(-pow((k*f-center)/width, 2)); };
        double a = (1+.7*peak(270,80)+.9*peak(490,120)+.7*peak(1210,320)+1.4*peak(2550,480))
                 * sin(k*.42)*exp(-k*f/6300)/pow(k,1.05);
        for (int j = 0; j <= tableSize; ++j)
            table[j] += a * sin(tau*k*j/tableSize-.14*k*k);
    }
    LowPass body(1000);
    Resonator air(2600,.9);
    double ph = .35, drift = noise.next()*.2;
    for (int i = 0; i < int(result.size()); ++i) {
        double t = double(i)/rate;
        ph += f/rate * (1-.007*exp(-t*23)+.005*smooth(t/.33)*sine((5.27+drift)*t));
        ph -= floor(ph);
        double x = ph*tableSize;
        int j = int(x);
        double y = table[j] + (x-j)*(table[j+1]-table[j]) + air(noise.next())*(.021+.11*exp(-t*19));
        result[i] = smooth(t/.21) * (1-.16*sin(t*3+1.7)) * (.61*y+.39*body(y));
    }
    return result;
}

static Wave keyboard(double f, bool organ, Noise noise) {
    Wave result(3*rate);
    LowPass cut(6800);
    for (int i = 0; i < int(result.size()); ++i) {
        double t = double(i)/rate, p = t*f;
        double x;
        if (organ) {
            p += .018*sine(5.41*t);
            x = (.93*sine(p)+.35*sine(2*p)+.19*sine(3*p)+.13*sine(4*p)+.24*sine(p*.5))
                * (1+.09*sine(5.89*t));
            x += .045*noise.next()*exp(-t*260);
        } else {
            double depth = (1.75*exp(-t*6)+.27*exp(-t*1.1))*(343./(f+140.))/tau;
            x = sine(p+depth*sine(2.004*p))+.14*sine(p*3.007)*exp(-t*6.5)+.15*sine(1.003*p);
            x *= exp(-t*1.39)*(.89+.11*sine(4.46*t));
            x += .15*exp(-95*t)*noise.next();
        }
        result[i] = .75*cut(x)*smooth(t/.004);
    }
    return result;
}

static Wave bass(double f, char kind, Noise noise) {
    bool upright = kind == 'u', sub = kind == 'x';
    double p = 0;
    Resonator grip(950,.69);
    LowPass tone(750);
    Wave result(3*rate);
    for (int i = 0; i < int(result.size()); ++i) {
        double t = double(i)/rate;
        p += f/rate*(1+.012*exp(-t*42));
        double x = sine(p)+.49*sine(p*2.001+.06)*exp(-t*2.3)+.29*sine(3.005*p)*exp(-t*4.2)
                 + .15*sine(5.009*p)*exp(-t*5.2);
        if (upright) x += .32*grip(noise.next())*exp(-t*18)+.1*sine(p*7)*exp(-t*10);
        double y = sub ? .85*tanh(1.35*sine(p))+.21*tanh(1.5*sine(2*p)) : tone(tanh(1.55*x));
        result[i] = y*smooth(t/(upright?.012:.004))*exp(-t*(upright?3.15:sub?.14:.93));
    }
    return result;
}

static Wave guitar(double f, char kind, Noise noise) {
    bool rhythm = kind == 'w', lead = kind == 'l', blue = kind == 'v', clean = kind == 'g';
    double phase = .006, detune = noise.next()*.0014;
    LowPass hp(rhythm?78:100), speaker(5300);
    Resonator body(rhythm?212:295,1.3), bite(1470,.78), cab(rhythm?4250:4900,.68,Low);
    Resonator cab2(5700,.73,Low), pick(3400,.8), air(3070,1.5);
    double drive = rhythm ? 5.6 : lead ? 4.1 : blue ? 1.86 : .92;
    Wave result(int((rhythm ? 2.4 : clean ? 1.45 : 2.1)*rate));
    for (int i = 0; i < int(result.size()); ++i) {
        double t = double(i)/rate;
        // A blues player bends into pitch and adds vibrato after the attack.
        double bend = blue ? -.78*(1-smooth(t/.105)) : -.14*exp(-t*31);
        double vibrato = smooth(t/.25)*sine((blue?5.9:5.37)*t+.02);
        phase += f*(1+detune+(lead||blue?.007:.001)*vibrato)*exp2(bend/12)/rate;
        double p = phase, bright = exp(-t*(rhythm?3:5.5));
        double y = .83*sine(p)+.49*sine(2.0005*p+.024)+.24*sine(3.002*p)
                 + bright*(.21*sine(4.006*p-.064)+.13*sine(5.01*p)+.092*sine(7.03*p));
        y += .21*pick(noise.next())*exp(-t*105);
        y *= exp(-t*(rhythm?1.54:clean?5.3:1.7))*smooth(t/.0013);
        y -= hp(y);
        double z = drive*(y+(rhythm?.86:lead?.58:.28)*bite(y));
        z = tanh(z+.12)-tanh(.12);
        z = cab(cab2(.66*z+(rhythm?.11:.23)*body(z)+(rhythm?.54:lead?.34:.13)*air(z)));
        result[i] = (.87*z+.13*speaker(z))*(.84+.29*exp(-t*11.2)+.15*exp(-t*57));
    }
    return result;
}

// Polynomial band-limited step at each wrap keeps high synth leads smooth.
inline double saw(double x, double step) {
    double y = x*2-1;
    if (x < step) { x /= step; y += (1-x)*(1-x); }
    else if (x > 1-step) { x = (x-1)/step; y -= (1+x)*(1+x); }
    return y;
}

static Wave synth(double f, char kind, Noise noise) {
    bool pluck = kind == 'q', pad = kind == 'd';
    int count = pluck ? 3 : 7;
    LowPass high(180);
    Resonator filter(2500,.82,Low), air(5100,.88,Low);
    double phase[7] = {0,.28,.57,.035,.82,.43,.13};
    const double pitch[7] = {1,.994,1.006,.987,1.013,.998,1.002};
    for (int j = 0; j < count; ++j) phase[j] += .5+noise.next()*.3;
    Wave result(int((pluck?.55:2.25)*rate));
    for (int i = 0; i < int(result.size()); ++i) {
        double t = double(i)/rate, x = 0;
        for (int j = 0; j < count; ++j) {
            double step = f/rate*pitch[j];
            phase[j] += step;
            phase[j] -= floor(phase[j]);
            x += saw(phase[j],step);
        }
        if (i%48 == 0) {
            double cutoff = pad ? 1200+700*sin(2.55*t) :
                            pluck ? 950+6000*exp(-t*23) : 2900+3900*exp(-t*4.1);
            filter.set(cutoff, pluck?1.2:.8, Low);
        }
        x *= 2./count;
        x = air(filter(x-.5*high(x)));
        double env = smooth(t/(pad?.13:.004))*exp(-t*(pluck?8.5:.33));
        x = pluck ? 1.14*x+.62*sine(t*f) : pad ? x : .95*x+.55*sine(t*f)+.16*sine(2*t*f);
        result[i] = env*tanh(x*1.45);
    }
    return result;
}

static Wave drum(char kind, Noise noise) {
    bool club = kind == 'D', kick = club || kind == 'K';
    bool jazz = kind == 'F', tom = kind == 'T', snare = kind == 'N', clap = kind == 'A';
    Resonator tap(3600,1), band(5300,.73,High), pop(1550,.91), shell(500,.5,High), wire(8700,.7,Low);
    double phase = 0;
    Wave result(int(.54*rate));
    for (int i = 0; i < int(result.size()); ++i) {
        double t = double(i)/rate, n = noise.next(), x;
        if (kick || jazz || tom) {
            double fund = tom ? 110 : club ? 49 : jazz ? 68 : 55;
            phase += (fund+(tom?48:club?112:76)*exp(-t*(tom?35:club?56:66))+223*exp(-t*310))/rate;
            double tone = sine(phase)+.21*sine(phase*2.03+.03)*exp(-t*26);
            double tick = (.61*tap(n)+.42*pop(n))*exp(-t*(tom?110:177));
            x = tanh(tone*(club?1.58:1.17))*exp(-t*(club?7.6:tom?8.5:jazz?18:13.3))
                + tick*(jazz?.14:club?.8:1.13);
            x *= 1+.19*exp(-t*56);
        } else {
            phase += (185+74*exp(-t*63))/rate;
            double tone = (sine(phase)*.7+.33*sine(1.54*phase+.04)+.2*sine(2.22*phase+.086))*exp(-t*24);
            double burst = clap ? 0 : exp(-t*(snare?15:10));
            if (clap) {
                for (int j = 0; j < 4; ++j)
                    if (t >= j*.0092) burst += exp(-(t-j*.0092)*(j<3?265.:17));
            }
            double a = shell(n);
            double grit = wire(.47*a+.73*pop(a)+.54*band(a))*burst;
            x = clap ? grit*1.36 : snare ? grit+.84*tone : grit*.75+.12*tone;
            x = tanh(1.36*x);
        }
        result[i] = x*smooth(t/.00055);
    }
    return result;
}

static Wave cymbal(char kind, Noise noise) {
    bool ride = kind == 'R', crash = kind == 'C', open = kind == 'O';
    Resonator hi(ride?4550:crash?3700:open?6500:7350,.73,High);
    Resonator sh(10900,.6,Low), sh2(10800,.6,Low), stick(2860,3.8), air(8000,.88), mid(5920,.65);
    array<double,10> phases{}, steps{};
    for (int k = 0; k < 10; ++k) {
        steps[k] = ((ride?2020:3800)+k*693+noise.next()*330)/rate;
        phases[k] = noise.next();
    }
    double level = noise.next();
    Wave result(int((ride?1.55:crash?2.1:open?.48:.2)*rate));
    for (int i = 0; i < int(result.size()); ++i) {
        double t = double(i)/rate, n = noise.next(), h = hi(n), metal = 0;
        for (int k = 0; k < 10; ++k) {
            phases[k] += steps[k]*(1+.0015*level);
            metal += sine(phases[k]);
        }
        if (i%55 == 0) level = noise.next();
        double s = sh(sh2(h))+air(h)*.28, x;
        if (ride)
            x = (.8*stick(n)+s*.73+metal*.053)*exp(-t*15)+(.41*s+.046*metal)*exp(-t*2.65);
        else if (crash)
            x = (s+.3*stick(n)+metal*.019)*(.67*exp(-t*2.26)+.75*exp(-t*13.8))*(.93+.087*sin(39*t));
        else
            x = (s+.21*mid(h)+.029*metal)*exp(-t*(open?8:34))*(1+.5*exp(-t*59));
        result[i] = x*smooth(t/(crash?.009:.001));
    }
    return result;
}

static Wave sound(char kind, int key) {
    double f = hz(key);
    Noise noise{201234u + unsigned(kind)*257u + unsigned(key)};
    Wave wave;
    switch (kind) {
        case 'c': wave = cello(f, noise); break;
        case 'e': case 'o': wave = keyboard(f, kind == 'o', noise); break;
        case 'a': case 'u': case 'x': wave = bass(f, kind, noise); break;
        case 'g': case 'l': case 'v': case 'w': wave = guitar(f, kind, noise); break;
        case 'd': case 'q': case 'z': wave = synth(f, kind, noise); break;
        case 'R': case 'H': case 'O': case 'C': wave = cymbal(kind, noise); break;
        default: wave = drum(kind, noise);
    }
    for (int i = 1; i < rate/20; ++i) wave[wave.size()-i] *= smooth(20.*i/rate);
    return wave;
}

static double send(char kind) {
    if (kind == 'K' || kind == 'D' || kind == 'x') return .04;
    if (kind >= 'A' && kind <= 'Z') return .26;
    if (kind == 'a' || kind == 'u' || kind == 'w') return .14;
    return kind == 'c' ? .87 : .43;
}

static inline double damping(char kind) {
    switch (kind) {
        case 'c': return 8;
        case 'q': case 'd': case 'w': return 30;
        case 'v': case 'l': case 'z': case 'e': return 17;
        case 'p': case 'h': case 'b': return 11;
        default: return 26;
    }
}
} // namespace band
