"""Pip the parrot and Momo the baby elephant, drawn in code.

Drawing them ourselves keeps them 100% original and identical in every video.
`t` is time in seconds and `beat` is the beat length, so they dance in time.
"""
import math


def _e(d, cx, cy, rx, ry, fill, outline=None, w=0):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill, outline=outline, width=w)


def blink(t, seed):
    return ((t + seed) % 3.7) < 0.12


def draw_pip(d, cx, cy, s, t, beat, singing=False):
    hop = abs(math.sin(math.pi * t / beat)) * 18 * s
    cy -= hop
    flap = math.sin(2 * math.pi * t / (beat / 2)) * 0.5 + 0.5
    ink = (40, 40, 60)
    _e(d, cx + 8 * s, cy + 70 * s, 28 * s, 10 * s, (0, 0, 0, 40))  # shadow-ish tail
    d.polygon([(cx - 10 * s, cy + 40 * s), (cx + 30 * s, cy + 95 * s), (cx + 5 * s, cy + 45 * s)], fill=(40, 150, 220))
    _e(d, cx, cy + 20 * s, 42 * s, 52 * s, (60, 190, 80), ink, max(1, int(3 * s)))   # body
    _e(d, cx + 6 * s, cy + 30 * s, 24 * s, 32 * s, (255, 215, 70))                   # belly
    wy = cy + 15 * s - flap * 25 * s
    d.polygon([(cx - 30 * s, cy + 5 * s), (cx - 75 * s, wy), (cx - 35 * s, cy + 45 * s)], fill=(40, 160, 70), outline=ink)
    _e(d, cx + 5 * s, cy - 40 * s, 34 * s, 32 * s, (60, 190, 80), ink, max(1, int(3 * s)))  # head
    for i in range(3):                                                                 # red tuft
        d.polygon([(cx - 5 * s + i * 9 * s, cy - 68 * s), (cx - 15 * s + i * 12 * s, cy - 95 * s),
                   (cx + 6 * s + i * 9 * s, cy - 70 * s)], fill=(230, 60, 60))
    if blink(t, 0.3):
        d.line([cx + 8 * s, cy - 45 * s, cx + 22 * s, cy - 45 * s], fill=ink, width=max(1, int(3 * s)))
    else:
        _e(d, cx + 15 * s, cy - 46 * s, 9 * s, 10 * s, "white")
        _e(d, cx + 17 * s, cy - 45 * s, 5 * s, 6 * s, ink)
    gape = (abs(math.sin(math.pi * t / (beat / 2))) * 8 * s) if singing else 0
    d.polygon([(cx + 32 * s, cy - 40 * s), (cx + 58 * s, cy - 30 * s), (cx + 32 * s, cy - 26 * s - gape / 2)], fill=(255, 150, 40), outline=ink)
    if gape:
        d.polygon([(cx + 32 * s, cy - 24 * s), (cx + 50 * s, cy - 22 * s + gape), (cx + 32 * s, cy - 16 * s + gape)], fill=(240, 130, 30), outline=ink)
    for dx in (-12, 12):
        d.line([cx + dx * s, cy + 70 * s, cx + dx * s, cy + 88 * s + hop], fill=(255, 150, 40), width=max(1, int(5 * s)))


def draw_momo(d, cx, cy, s, t, beat, singing=False):
    sway = math.sin(2 * math.pi * t / (beat * 2)) * 10 * s
    bob = abs(math.sin(math.pi * t / beat)) * 8 * s
    cy -= bob
    ink = (40, 40, 60)
    grey = (150, 170, 200)
    for dx in (-45, -15, 20, 50):                                                       # legs
        d.rounded_rectangle([cx + dx * s - 13 * s, cy + 40 * s, cx + dx * s + 13 * s, cy + 100 * s + bob],
                            radius=int(8 * s), fill=grey, outline=ink, width=max(1, int(3 * s)))
    _e(d, cx, cy + 20 * s, 85 * s, 60 * s, grey, ink, max(1, int(3 * s)))              # body
    hx, hy = cx + 70 * s + sway, cy - 35 * s
    ear = math.sin(2 * math.pi * t / beat) * 10 * s
    _e(d, hx - 38 * s, hy, 34 * s + ear, 44 * s, (240, 160, 190), ink, max(1, int(3 * s)))  # ear
    _e(d, hx, hy, 50 * s, 46 * s, grey, ink, max(1, int(3 * s)))                         # head
    # curly trunk: a chain of circles
    curl = math.sin(2 * math.pi * t / (beat * 2))
    px, py = hx + 35 * s, hy + 10 * s
    for i in range(10):
        ang = 0.25 + i * (0.22 + 0.12 * curl)
        px += math.cos(ang) * 9 * s
        py += math.sin(ang) * 9 * s
        r = (15 - i) * s
        _e(d, px, py, r, r, grey)
    d.pieslice([hx - 42 * s, hy - 70 * s, hx + 40 * s, hy - 5 * s], 180, 360, fill=(70, 120, 230), outline=ink)  # cap
    d.rectangle([hx + 15 * s, hy - 40 * s, hx + 55 * s, hy - 33 * s], fill=(70, 120, 230))
    if blink(t, 1.9):
        d.line([hx + 8 * s, hy - 5 * s, hx + 24 * s, hy - 5 * s], fill=ink, width=max(1, int(3 * s)))
    else:
        _e(d, hx + 16 * s, hy - 6 * s, 10 * s, 11 * s, "white")
        _e(d, hx + 18 * s, hy - 5 * s, 5 * s, 6 * s, ink)
    if singing:
        o = abs(math.sin(math.pi * t / (beat / 2))) * 7 * s + 2 * s
        _e(d, hx + 18 * s, hy + 30 * s, 9 * s, o, (120, 40, 60))
    _e(d, hx + 30 * s, hy + 18 * s, 8 * s, 5 * s, (255, 170, 190))                       # cheek
