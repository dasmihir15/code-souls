"""Accompaniment for one bar of the source score, in four quarter-note beats."""


def near(pitch, low):
    return low + (pitch - low) % 12


def voicing(bar, low=49):
    return sorted({near(key, low) for key in [bar.root, *bar.chord]})


def classical(band, bar, following, index, end):
    play = band.play
    power = bar.energy
    play("p", 0, bar.root, 3.8, 0.59 * power, -0.19)
    band.chord("p", 0.025, bar.chord, 3.45, 0.32 * power, -0.23, 0.038)
    for i, pitch in enumerate(voicing(bar, 47)[:3]):
        play("s", i * 0.026, pitch, 3.98, power * (0.5 - 0.06 * i), 0.35 - i * 0.36)
    line = voicing(bar, 42)
    play("c", 0.02, near(bar.root, 37), 3.8 if end else 2.34, 0.48 * power, -0.24)
    if not end:
        target = near(following.root, 37)
        answer = min(line, key=lambda p: abs(p - target) + 6 * (p % 12 == bar.root % 12))
        play("c", 2.27, answer, 1.62, 0.4 * power, -0.22)

    # The revised harp answers the piano. Leave the downbeat and fifth hit
    # clear, land on shared chord tones, and release before the harmony turns.
    anchor = near(band.tonic, 56)
    tones = voicing(bar, anchor)
    common = sorted(set(tones).intersection(voicing(following, anchor)))
    low = common[0] if common else tones[0]
    # Prefer a close answer to a leap when the shared tones are far apart.
    close = [p for p in tones if 0 < p - low <= 5]
    high = next((p for p in close if p in common), close[0] if close else low)
    pickup = near(bar.chord[0], anchor - 12)
    pitches = (pickup, low, high, low)
    if bar.figure:
        pitches = [near(k, 53) for k in bar.figure]
    times = (0.4, 1.125, 2.94, 3.31) if index % 2 == 0 else (0.445, 1, 2.958, 3.344)
    for i, (t, pitch) in enumerate(zip(times, pitches)):
        if (bar.replies or end) and i >= 2:
            break
        play("h", t, pitch, min(0.74, 3.93 - t), power * (0.72, 0.55, 0.65, 0.49)[i], -0.32)


def jazz(band, bar, following, index, end):
    play, hit = band.play, band.hit
    bass = near(bar.root, 30)
    chord = voicing(bar, 50)
    path = voicing(bar, bass)
    target = near(following.root, 30)
    # A walking line approaches the next downbeat from one semitone away.
    approach = target + (1 if target < bass else -1)
    walk = [bass, path[min(1, len(path) - 1)], path[min(2, len(path) - 1)], approach]
    if bar.figure:
        walk[1:3] = [near(p, 31) for p in bar.figure[:2]]
    two_feel = index % 24 in (8, 9, 10, 11) and not end
    for i, pitch in enumerate(walk):
        if two_feel:
            if i % 2:
                hit("J", i + 0.04, 0.33, 0.13)
            else:
                play("u", i, pitch, 1.73, 0.93, -0.075)
                hit("R", i, 0.23, 0.45)
            continue
        play("u", i, pitch, 3.25 if end else 0.88, (1.0, 0.79, 0.92, 0.72)[i], -0.075)
        hit("F", i, 0.36 if not i else 0.26)
        hit("R", i, 0.4 if i % 2 else 0.31, 0.45)
        if end:
            break
        if i % 2:
            hit("R", i + 0.66, 0.26, 0.45)
            hit("H", i, 0.36, -0.42)
            hit("J", i + 0.025, 0.42 if i == 3 else 0.34, 0.09)
    hits = [(0, 3.5)] if end else (
        [(0.01, 0.54), (1.66, 0.35), (2.66, 0.94)] if index % 2 == 0
        else [(0.02, 1.04), (1.68, 0.53), (3.02, 0.68)]
    )
    for t, length in hits:
        band.chord("e", t, chord, length, 0.32 * bar.energy + 0.10, -0.3)
    if not end:
        hit("J", 2.64, 0.23, 0.11)
        if index % 4 == 3:
            hit("J", 3.38, 0.32, -0.21)
            hit("J", 3.7, 0.32, 0.25)


def blues(band, bar, following, index, end):
    play, hit = band.play, band.hit
    bass = near(bar.root, 30)
    tones = voicing(bar, bass)
    third, fifth = tones[min(1, len(tones) - 1)], tones[min(2, len(tones) - 1)]
    chord = voicing(bar, 52)
    band.chord("o", 0.05, chord, 3.63 if end else 2.62, 0.19 * bar.energy, 0.55)
    walk = [bass, third, fifth, third] if index % 2 else [bass, fifth, third, fifth]
    if index % 4 == 3:
        walk[-1] = near(following.root, 30) - 1
    for i, key in enumerate(walk):
        play("a", i, key, 3.1 if end else 0.61, 0.69, -0.04)
        shape = [bass + 12, (fifth if i % 2 == 0 else third) + 12]
        band.chord("g", i + 0.01, shape, 2.8 if end else 0.46, 0.38, -0.53)
        hit("H", i, 0.37, -0.34)
        hit("N" if i % 2 else "K", i + (0.021 if i % 2 else 0), 0.6 if i % 2 else 0.88)
        if end:
            break
        play("a", i + 0.657, key, 0.22, 0.4, -0.03)
        hit("H", i + 0.66, 0.23, -0.36)
        if i in (1, 3):
            pickup = bar.figure[i % len(bar.figure)] if bar.figure else shape[1]
            play("g", i + 0.656, near(pickup, 52), 0.24, 0.34, 0.3)
    if not end:
        hit("K", 2.66, 0.55)
        hit("T" if index % 4 == 3 else "J", 3.68, 0.44, 0.22)


def rock(band, bar, following, index, end):
    play, hit = band.play, band.hit
    bass = near(bar.root, 29)
    fifth = bass + (6 if (bass + 6) % 12 in {p % 12 for p in bar.chord} else 7)
    # Two guitar takes strum open fifths from opposite sides of the stage.
    quiet = index % 24 in (8, 9, 10, 11) and not end
    strums = [(0, 3.7)] if end or quiet else [(0, 1.29), (1.5, 0.31), (2, 0.37), (2.54, 0.82)]
    for t, length in strums:
        for delay, pan in [(0.001, -0.81), (0.029, 0.78)]:
            strength = (0.39 + 0.14 * bar.energy) * (0.8 if t else 1)
            band.chord("w", t + delay, [bass + 12, fifth + 12], length, strength, pan, 0.009)
    if quiet:
        play("a", 0, bass, 1.9, 0.93)
        play("a", 2, fifth, 1.78, 0.71)
        hit("K", 0, 1.08)
        hit("N", 2.02, 0.8)
        for i in range(4):
            hit("H", i, 0.28, -0.38)
        return
    if index % 4 == 0 or end:
        hit("C", 0, 0.55, -0.52)
    for i in range(8):
        pitch = fifth if i == 7 and index % 2 else bass
        play("a", i / 2, pitch, 3.6 if end else 0.425, 0.69 if i % 2 else 0.88, -0.02)
        if end:
            hit("K", 0, 1.12)
            return
        if index % 4 != 3 or i < 5:
            hit("O" if i in (3, 7) else "H", i / 2, 0.29 if i % 2 else 0.44, -0.37)
    for t in ((0, 1.5, 2, 2.5) if index % 2 == 0 else (0, 0.5, 1.5, 2.5, 3.5)):
        hit("K", t, 1.18 if not t else 0.98)
    if bar.figure:
        play("w", 3.48, near(bar.figure[-1], 52), 0.4, 0.51, -0.54)
    hit("N", 1.017, 0.93, 0.1)
    hit("N", 3.017, 0.99, 0.08)
    if index % 4 == 3:
        for i in range(3):
            hit("T", 3.25 + i * 0.25, 0.59 + i * 0.09, 0.4 - i * 0.39)


def edm(band, bar, following, index, end):
    play, hit = band.play, band.hit
    bass = near(bar.root, 29)
    chord = voicing(bar, 53)
    drop = index % 8 == 7
    breakdown = index % 24 in (8, 9, 10, 11) and not end
    if index % 4 == 0 or end:
        hit("C", 0, 0.39, 0.54)
    for i in range(4):
        if breakdown:
            if i % 2 == 0:
                play("x", i + 0.04, bass, 1.86, 0.6)
                band.chord("d", i, chord, 1.91, 0.32, -0.2)
            else:
                hit("A", i, 0.34, 0.12)
            if index % 24 == 11:
                hit("N", i + 0.5, 0.24 + 0.1 * i)
            continue
        if drop and i == 3 and not end:
            for j in range(4):
                hit("N", i + j / 4, 0.25 + j * 0.12, j * 0.11 - 0.18)
            break
        hit("D", i, 1.2)
        # The pad swells into the space after the kick, with an offbeat bass octave.
        play("x", i + 0.17, bass, 2.95 if end else 0.74, 0.94)
        band.chord("d", i + 0.025, chord, 3.32 if end else 0.89, 0.34, -0.32, 0.003)
        if end:
            break
        play("x", i + 0.5, bass + 12, 0.36, 0.31, -0.1)
        hit("O", i + 0.5, 0.44, -0.39)
        hit("H", i + 0.75, 0.19, -0.31)
        if i % 2:
            hit("A", i, 0.71, 0.12)
            hit("N", i, 0.32)
    pattern = (1, 2, 3, 2, 0, 1, 3, 2)
    count = 2 if end else 6 if drop else 8
    for i, step in enumerate(pattern[:count]):
        tone = bar.figure[i % len(bar.figure)] if bar.figure else chord[step % len(chord)]
        strength = 0.31 if i % 2 else 0.24
        play("q", i * 0.5 + 0.25, near(tone, 65), 0.23, strength, 0.39 if i % 2 else -0.44)
