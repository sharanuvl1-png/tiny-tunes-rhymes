"""Put together the AI version: painted backgrounds, sung song, cut-out characters.

    python pipeline/ai_video.py rhymes/x.yaml ai_out/   -> out/<slug>/video.mp4, short.mp4, thumbnail.png, youtube.txt

Needs from the Kaggle step: ai_out/<slug>/song.wav, words.json, bg-N.png and the
character art in assets/characters/{pip,momo}.png.
"""
import difflib, json, math, random, re, subprocess, sys
from functools import lru_cache
from pathlib import Path
import numpy as np
import soundfile as sf
import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import metadata  # noqa: E402

FPS = 24


def font(size):
    for f in ("assets/fonts/title.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(f).exists():
            ft = ImageFont.truetype(f, size)
            try:
                ft.set_variation_by_name("Bold")
            except Exception:
                pass
            return ft
    return ImageFont.load_default()


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def ease(x):
    x = min(1, max(0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def ease_back(x):
    x = min(1, max(0, x)); c = 1.7
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


# ---------------- timing ----------------
def align(rhyme, words, total):
    """Give every lyric word a start time using the transcribed singing."""
    lines = [l for s in rhyme["scenes"] for l in s["lines"]]
    scene_of = [i for i, s in enumerate(rhyme["scenes"]) for _ in s["lines"]]
    lw = [(li, w) for li, l in enumerate(lines) for w in l.split()]
    a = [norm(w) for _, w in lw]
    b = [norm(x["w"]) for x in words]
    t = [None] * len(lw)
    for blk in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            t[blk.a + k] = (words[blk.b + k]["s"], words[blk.b + k]["e"])
    known = [i for i, x in enumerate(t) if x]
    if not known:  # no transcript: spread evenly after a short intro
        step = (total - 6) / max(1, len(lw))
        t = [(4 + i * step, 4 + (i + 0.8) * step) for i in range(len(lw))]
    else:
        for i in range(len(t)):
            if t[i] is None:
                prev = max([k for k in known if k < i], default=None)
                nxt = min([k for k in known if k > i], default=None)
                if prev is not None and nxt is not None:
                    f = (i - prev) / (nxt - prev)
                    s = t[prev][1] + f * (t[nxt][0] - t[prev][1])
                elif prev is not None:
                    s = t[prev][1] + 0.4 * (i - prev)
                else:
                    s = max(0.5, t[nxt][0] - 0.4 * (nxt - i))
                t[i] = (s, s + 0.35)
    out = []
    for li, l in enumerate(lines):
        idx = [i for i, (x, _) in enumerate(lw) if x == li]
        ws = [(lw[i][1], t[i][0], t[i][1]) for i in idx]
        out.append({"text": l, "scene": scene_of[li], "words": ws, "start": ws[0][1], "end": ws[-1][2]})
    for i, ln in enumerate(out):  # show each line until the next one starts
        ln["show_until"] = out[i + 1]["start"] - 0.05 if i + 1 < len(out) else ln["end"] + 2
        ln["show_from"] = ln["start"] - 0.4
    return out


def beats_of(y, sr, bpm):
    try:
        import librosa
        _, bt = librosa.beat.beat_track(y=y, sr=sr, units="time")
        if len(bt) > 8:
            return np.asarray(bt)
    except Exception as e:
        print("beat tracking failed:", e)
    return np.arange(0, len(y) / sr, 60 / bpm)


# ---------------- assets ----------------
def sprite(path, height):
    im = Image.open(path).convert("RGBA")
    im = im.crop(im.getbbox())
    k = height / im.height
    return im.resize((max(1, int(im.width * k)), int(height)), Image.LANCZOS)


def cover(im, w, h):
    k = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * k + 0.5), int(im.height * k + 0.5)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


class Scene:
    def __init__(self, rhyme, src, w, h):
        self.r, self.w, self.h = rhyme, w, h
        self.portrait = h > w
        self.s = min(w, h) / 1080
        d = Path(src) / rhyme["slug"]
        y, sr = sf.read(d / "song.wav", always_2d=True)
        mono = y.mean(1)
        self.total = len(mono) / sr
        self.beats = beats_of(mono.astype(np.float32), sr, rhyme.get("tempo_bpm", 100))
        hop = sr // FPS
        rms = np.sqrt(np.convolve(mono ** 2, np.ones(hop) / hop, "same")[::hop])
        self.rms = rms / (np.percentile(rms, 95) + 1e-9)
        words = json.loads((d / "words.json").read_text()) if (d / "words.json").exists() else []
        self.lines = align(rhyme, words, self.total)
        self.bgs = []
        for i in range(len(rhyme["scenes"])):
            p = d / f"bg-{i + 1}.png"
            im = Image.open(p).convert("RGB") if p.exists() else Image.new("RGB", (1344, 768), (150, 200, 240))
            self.bgs.append(cover(im, w, h))
        self.starts = [0.0] + [min(l["show_from"] for l in self.lines if l["scene"] == i) - 0.3
                               for i in range(1, len(rhyme["scenes"]))]
        ch = Path("assets/characters")
        hm, hp = (0.42, 0.3) if not self.portrait else (0.28, 0.2)
        self.momo = sprite(ch / "momo.png", h * hm)
        self.pip = sprite(ch / "pip.png", h * hp)
        self.f_lyric = font(int(62 * self.s))
        self.f_title = font(int(110 * self.s))
        self.f_note = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(60 * self.s))
        rng = random.Random(rhyme["slug"])
        self.sparks = [(rng.random(), rng.random(), rng.random()) for _ in range(40)]

    # ---- helpers
    def scene_at(self, t):
        si = 0
        for i, st in enumerate(self.starts):
            if t >= st:
                si = i
        return si

    def beat_phase(self, t):
        i = np.searchsorted(self.beats, t) - 1
        if i < 0 or i + 1 >= len(self.beats):
            per = 60 / self.r.get("tempo_bpm", 100)
            return (t % per) / per, per
        a, b = self.beats[i], self.beats[i + 1]
        return (t - a) / (b - a), b - a

    def line_at(self, t):
        for i, ln in enumerate(self.lines):
            if ln["show_from"] <= t < ln["show_until"]:
                return i, ln
        return None, None

    def vocal(self, t):
        i = min(len(self.rms) - 1, int(t * FPS))
        return float(min(1.5, self.rms[i]))

    # ---- drawing
    def place(self, im, spr, x, y, sx, sy, rot, flip, alpha=1.0):
        s = spr.transpose(Image.FLIP_LEFT_RIGHT) if flip else spr
        s = s.resize((max(1, int(s.width * sx)), max(1, int(s.height * sy))), Image.BILINEAR)
        if rot:
            s = s.rotate(rot, expand=True, resample=Image.BICUBIC)
        # soft shadow
        sh = Image.new("RGBA", (int(s.width * 0.8), int(s.width * 0.16)), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([0, 0, sh.width, sh.height], fill=(0, 0, 0, 70))
        im.paste(sh, (int(x - sh.width / 2), int(self.ground - sh.height / 2)), sh)
        im.paste(s, (int(x - s.width / 2), int(y - s.height)), s)

    def frame(self, t):
        w, h, s = self.w, self.h, self.s
        si = self.scene_at(t)
        li, ln = self.line_at(t)
        ph, per = self.beat_phase(t)
        bounce = abs(math.sin(math.pi * ph))
        # --- background with cross-fade
        im = self.bgs[si].copy()
        if si > 0 and t - self.starts[si] < 0.6:
            im = Image.blend(self.bgs[si - 1], im, ease((t - self.starts[si]) / 0.6))
        d = ImageDraw.Draw(im, "RGBA")
        self.ground = h * (0.93 if not self.portrait else 0.8)
        # --- characters
        singing = ln is not None and ln["start"] - 0.1 <= t <= ln["end"] + 0.2
        who = "momo" if li is not None and li % 2 == 1 else "pip"
        voc = self.vocal(t) if singing else 0
        moves = ["groove", "jump", "walk", "spin", "groove", "wave"]
        mv = moves[li % len(moves)] if li is not None else "groove"
        lp = 0 if ln is None else (t - ln["show_from"]) / max(0.5, ln["show_until"] - ln["show_from"])
        intro = ease_back(min(1, t / 1.2))
        # Momo
        mx = w * (0.7 if not self.portrait else 0.66) + (1 - intro) * w * 0.5
        my = self.ground
        rot, flip = 0, False
        sq = 1 + 0.05 * math.cos(2 * math.pi * ph)
        if mv == "groove" or who != "momo":
            rot = math.sin(2 * math.pi * t / (per * 2)) * 6
            mx += math.sin(2 * math.pi * t / (per * 2)) * 30 * s
        if mv == "jump":
            my -= bounce * 90 * s
        if mv == "walk":
            mx += math.sin(2 * math.pi * lp) * w * 0.1
            flip = math.cos(2 * math.pi * lp) > 0
            my -= bounce * 20 * s
        if mv == "spin":
            flip = int(t / (per * 2)) % 2 == 1
        if who == "momo" and singing:
            sq += 0.05 * voc
            rot += math.sin(t * 9) * 3 * voc
        self.place(im, self.momo, mx, my, 1 / sq ** 0.5, sq, rot, flip)
        # Pip: flies loops on some lines, hops otherwise
        if mv in ("walk", "spin", "wave"):
            lpp = 2 * math.pi * t / (per * 8)
            px = w * 0.3 + math.sin(lpp) * w * 0.15
            py = h * 0.55 + math.sin(2 * lpp) * h * 0.08
            pflip, prot = math.cos(lpp) < 0, -math.cos(lpp) * 12
        else:
            px = w * (0.27 if not self.portrait else 0.3) - (1 - intro) * w * 0.5
            py = self.ground - bounce * 70 * s
            pflip, prot = True, math.sin(2 * math.pi * ph) * 8
        psq = 1 + 0.07 * math.cos(2 * math.pi * ph) + (0.06 * voc if who == "pip" and singing else 0)
        self.place(im, self.pip, px, py, 1 / psq ** 0.5, psq, prot, pflip)
        # --- music notes from the singer
        if singing:
            sx, sy = (mx, my - self.momo.height * 0.85) if who == "momo" else (px, py - self.pip.height * 0.9)
            for k in range(6):
                q = (t * 0.6 + k / 6) % 1
                col = [(255, 90, 140), (80, 160, 255), (255, 190, 40), (90, 200, 110), (180, 100, 230), (255, 120, 60)][k]
                d.text((sx + math.sin(q * 7 + k) * 50 * s + (k - 2.5) * 25 * s, sy - q * 260 * s),
                       "♪♫"[k % 2], font=self.f_note, fill=col + (int(255 * (1 - q)),), anchor="mm",
                       stroke_width=int(3 * s), stroke_fill=(255, 255, 255, int(200 * (1 - q))))
        # --- sparkles on the beat
        if ph < 0.3:
            for x, y, z in self.sparks[:14]:
                r = (14 + 10 * z) * s * (1 - ph / 0.3)
                cx, cy = x * w, y * h * 0.6
                d.polygon([(cx, cy - r), (cx + r * .3, cy - r * .3), (cx + r, cy), (cx + r * .3, cy + r * .3),
                           (cx, cy + r), (cx - r * .3, cy + r * .3), (cx - r, cy), (cx - r * .3, cy - r * .3)],
                          fill=(255, 250, 200, int(230 * (1 - ph / 0.3))))
        # --- camera: zoom in on the singer, then out (alternating scenes)
        nxt = self.starts[si + 1] if si + 1 < len(self.starts) else self.total
        k = ease((t - self.starts[si]) / max(1, nxt - self.starts[si]))
        z = 1 + 0.22 * (k if si % 2 == 0 else 1 - k) + 0.02 * max(0, math.cos(2 * math.pi * ph)) ** 6
        fx, fy = (mx, my - self.momo.height * 0.6) if who == "momo" else (px, py - self.pip.height * 0.5)
        cw, chh = w / z, h / z
        ox = min(max(0, fx - cw / 2), w - cw)
        oy = min(max(0, fy - chh * 0.5), h - chh)
        im = im.resize((w, h), Image.BILINEAR, box=(ox, oy, ox + cw, oy + chh))
        d = ImageDraw.Draw(im, "RGBA")
        # --- title during the intro
        first = self.lines[0]["show_from"]
        if t < first:
            a = min(1, t / 0.6, (first - t) / 0.5)
            y = h * 0.28 + math.sin(t * 3) * 10 * s
            f = self.f_title
            while d.textlength(self.r["title"], font=f) > w * 0.9:
                f = font(f.size - 4)
            d.text((w / 2, y), self.r["title"], font=f, anchor="mm", fill=(255, 255, 255, int(255 * a)),
                   stroke_width=int(10 * s), stroke_fill=(240, 80, 130, int(255 * a)))
        # --- karaoke lyrics
        if ln is not None:
            self.lyrics(d, t, ln)
        return im

    def lyrics(self, d, t, ln):
        w, h, s = self.w, self.h, self.s
        f = self.f_lyric
        total = d.textlength(ln["text"], font=f)
        while total > w * 0.9:
            f = font(f.size - 2)
            total = d.textlength(ln["text"], font=f)
        a = min(1, (t - ln["show_from"]) / 0.25, (ln["show_until"] - t) / 0.2)
        a = max(0, a)
        y = h * (0.1 if not self.portrait else 0.12)
        pad = 26 * s
        d.rounded_rectangle([w / 2 - total / 2 - pad, y - f.size * 0.75 - pad / 2,
                             w / 2 + total / 2 + pad, y + f.size * 0.75 + pad / 2],
                            radius=int(40 * s), fill=(255, 255, 255, int(225 * a)))
        x = w / 2 - total / 2
        for wd, st, en in ln["words"]:
            on = t >= st
            cur = st <= t < max(en, st + 0.25)
            yy = y - (math.sin(math.pi * min(1, (t - st) / 0.3)) * 14 * s if cur else 0)
            col = (235, 50, 110) if on else (70, 70, 110)
            d.text((x, yy), wd, font=f, anchor="lm", fill=col + (int(255 * a),),
                   stroke_width=int(3 * s) if cur else 0, stroke_fill=(255, 215, 80, int(255 * a)))
            x += d.textlength(wd + " ", font=f)


def render(rhyme, src, out, w, h):
    sc = Scene(rhyme, src, w, h)
    n = int(sc.total * FPS)
    audio = Path(src) / rhyme["slug"] / "song.wav"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", str(FPS), "-i", "-", "-i", str(audio), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        p.stdin.write(sc.frame(i / FPS).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg failed")
    return sc


def thumbnail(rhyme, src, out):
    sc = Scene(rhyme, src, 1280, 720)
    t = max(0.1, sc.lines[0]["show_from"] - 0.6)
    im = sc.frame(t)
    im.save(out)


def main():
    rhyme = yaml.safe_load(Path(sys.argv[1]).read_text())
    src = sys.argv[2] if len(sys.argv) > 2 else "ai_out"
    fast = "--fast" in sys.argv
    out = Path("out") / rhyme["slug"]
    out.mkdir(parents=True, exist_ok=True)
    if fast:
        sc = render(rhyme, src, out / "preview.mp4", 854, 480)
    else:
        sc = render(rhyme, src, out / "video.mp4", 1920, 1080)
        render(rhyme, src, out / "short.mp4", 1080, 1920)
    thumbnail(rhyme, src, out / "thumbnail.png")
    meta = metadata.build(rhyme, {"total": sc.total})
    (out / "youtube.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    (out / "youtube.txt").write_text(metadata.as_text(meta))
    print("done ->", out)


if __name__ == "__main__":
    main()
