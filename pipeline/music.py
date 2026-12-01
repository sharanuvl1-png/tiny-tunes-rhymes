"""Music: an original melody per line, a backing track, and sung vocals.

Everything is synthesised here, so the music is 100% ours (no samples, no
copied tunes). Vocals use Piper TTS re-pitched onto the melody with pyworld
when those are installed (the GitHub Action installs them); otherwise the
melody is played on a soft "xylophone" so the video still works.
"""
import math, random, re, shutil, subprocess, tempfile, wave
from pathlib import Path
import numpy as np

SR = 22050
SCALES = {"C": 60, "D": 62, "E": 64, "F": 65, "G": 67, "A": 57}
MAJOR = [0, 2, 4, 5, 7, 9, 11]
PROGRESSIONS = [[0, 4, 5, 3], [0, 3, 4, 0], [0, 5, 3, 4]]  # I-V-vi-IV etc.
BEATS_PER_LINE = 8
INTRO_BEATS = 8
OUTRO_BEATS = 8


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def syllables(text):
    words = re.findall(r"[a-zA-Z']+", text.lower())
    n = 0
    for w in words:
        k = len(re.findall(r"[aeiouy]+", w))
        if w.endswith("e") and k > 1 and not w.endswith("le"):
            k -= 1
        n += max(1, k)
    return max(1, n)


def plan(rhyme):
    """Timeline: list of (start_sec, end_sec, text) per line + melody notes."""
    bpm = rhyme.get("tempo_bpm", 96)
    beat = 60.0 / bpm
    root = SCALES.get(rhyme.get("key", "C"), 60)
    rng = random.Random(rhyme["slug"])
    prog = rng.choice(PROGRESSIONS)
    melodies = {}
    lines = []
    t = INTRO_BEATS * beat
    for scene_i, sc in enumerate(rhyme["scenes"]):
        for text in sc["lines"]:
            key = text.strip().lower()
            if key not in melodies:  # repeated lyric -> repeated tune (catchy)
                n = syllables(text)
                deg, notes = rng.choice([0, 2, 4]), []
                for i in range(n):
                    deg += rng.choice([-1, 0, 1, 1, 2, -2]) if i else 0
                    deg = min(9, max(-2, deg))
                    notes.append(deg)
                notes[-1] = rng.choice([0, 2, 4])  # land on a chord tone
                melodies[key] = notes
            degs = melodies[key]
            midis = [root + 12 + MAJOR[d % 7] + 12 * (d // 7) for d in degs]
            dur = BEATS_PER_LINE * beat
            lines.append({"start": t, "end": t + dur, "text": text,
                          "scene": scene_i, "notes": midis,
                          "sing_end": t + (BEATS_PER_LINE - 1) * beat})
            t += dur
    total = t + OUTRO_BEATS * beat
    return {"bpm": bpm, "beat": beat, "root": root, "prog": prog,
            "lines": lines, "total": total}


def env(n, a=0.01, r=0.25):
    e = np.ones(n)
    na, nr = int(a * SR), int(r * SR)
    if na: e[:na] = np.linspace(0, 1, na)
    if nr and nr < n: e[-nr:] *= np.linspace(1, 0, nr)
    return e


def tone(f, dur, kind="tri", amp=0.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    if kind == "tri":
        w = 2 / math.pi * np.arcsin(np.sin(2 * math.pi * f * t))
    elif kind == "bell":
        w = np.sin(2 * math.pi * f * t) * np.exp(-3.5 * t) + 0.3 * np.sin(4 * math.pi * f * t) * np.exp(-6 * t)
    else:
        w = np.sin(2 * math.pi * f * t)
    return amp * w * env(n)


def add(buf, sig, at):
    i = int(at * SR)
    j = min(len(buf), i + len(sig))
    if i < j: buf[i:j] += sig[: j - i]


def backing(p, guide_melody=True):
    buf = np.zeros(int(p["total"] * SR) + SR)
    beat, root = p["beat"], p["root"]
    nbeats = int(p["total"] / beat)
    rng = np.random.default_rng(7)
    for b in range(nbeats):
        bar = b // 4
        deg = p["prog"][bar % 4]
        chord_root = root + MAJOR[deg]
        third = root + MAJOR[(deg + 2) % 7] + (12 if deg + 2 > 6 else 0)
        fifth = root + MAJOR[(deg + 4) % 7] + (12 if deg + 4 > 6 else 0)
        at = b * beat
        if b % 4 in (0, 2):
            add(buf, tone(hz(chord_root - 24), beat * 1.8, "sine", 0.28), at)
        for m in (chord_root, third, fifth):  # soft pad, off-beat bounce
            add(buf, tone(hz(m), beat * 0.45, "tri", 0.045), at + beat * 0.5)
        shaker = rng.standard_normal(int(0.05 * SR)) * np.linspace(0.08, 0, int(0.05 * SR))
        add(buf, shaker, at)
        add(buf, shaker * 0.5, at + beat / 2)
    if guide_melody:
        for ln in p["lines"]:
            notes = ln["notes"]
            step = (ln["sing_end"] - ln["start"]) / len(notes)
            for k, m in enumerate(notes):
                add(buf, tone(hz(m), step * 1.6, "bell", 0.16), ln["start"] + k * step)
    return buf


def have_singer():
    try:
        import pyworld  # noqa
    except ImportError:
        return False
    return shutil.which("piper") is not None


def sing_line(text, notes, dur, voice):
    """Speak with Piper, then force the pitch onto the melody and fit to dur."""
    import pyworld as pw
    import soundfile as sf
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "l.wav"
        subprocess.run(["piper", "-m", voice, "-f", str(wav),
                        "--length-scale", "1.15"], input=text.encode(),
                       check=True, capture_output=True)
        x, sr = sf.read(wav)
    x = x.astype(np.float64)
    f0, t = pw.harvest(x, sr, frame_period=5.0)
    sp = pw.cheaptrick(x, f0, t, sr)
    ap = pw.d4c(x, f0, t, sr)
    voiced = np.where(f0 > 0)[0]
    if len(voiced) == 0:
        return np.zeros(int(dur * SR))
    # stretch frames to the sung length
    target = int(dur * 1000 / 5.0)
    idx = np.clip(np.round(np.linspace(0, len(f0) - 1, target)).astype(int), 0, len(f0) - 1)
    f0, sp, ap = f0[idx], np.ascontiguousarray(sp[idx]), np.ascontiguousarray(ap[idx])
    v = np.where(f0 > 0)[0]
    lo, hi = v[0], v[-1] + 1
    seg = (hi - lo) / len(notes)
    new = np.zeros_like(f0)
    for k, m in enumerate(notes):
        a, b = lo + int(k * seg), lo + int((k + 1) * seg)
        new[a:b] = hz(m)
    vib = 1 + 0.012 * np.sin(2 * np.pi * 5.5 * np.arange(len(new)) * 0.005)
    new = np.where(f0 > 0, np.convolve(new, np.ones(6) / 6, "same") * vib, 0)
    y = pw.synthesize(new, sp, ap, sr, 5.0)
    if sr != SR:
        y = np.interp(np.linspace(0, len(y), int(len(y) * SR / sr)), np.arange(len(y)), y)
    return 0.6 * y / (np.abs(y).max() + 1e-9)


def render(rhyme, out_wav, voice=None):
    p = plan(rhyme)
    singer = voice and have_singer()
    mix = backing(p, guide_melody=not singer)
    if singer:
        for ln in p["lines"]:
            try:
                add(mix, sing_line(ln["text"], ln["notes"], ln["sing_end"] - ln["start"], voice), ln["start"])
            except Exception as e:  # never lose the video over one line
                print("    vocal failed, using melody for:", ln["text"], e)
                step = (ln["sing_end"] - ln["start"]) / len(ln["notes"])
                for k, m in enumerate(ln["notes"]):
                    add(mix, tone(hz(m), step * 1.6, "bell", 0.16), ln["start"] + k * step)
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.9
    pcm = (mix * 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    p["sung"] = bool(singer)
    return p
