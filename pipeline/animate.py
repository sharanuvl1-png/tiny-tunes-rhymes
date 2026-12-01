"""Animated scenes: sky, hills, moon/star/sun, dancing characters, karaoke lyrics.

If you drop your own pictures in assets/images/<slug>/scene-1.png, scene-2.png ...
they are used as backgrounds with a slow zoom instead of the drawn sky.
"""
import math, random, subprocess
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from characters import draw_pip, draw_momo

FPS = 24
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def font(size):
    for f in ("assets/fonts/title.ttf", BOLD):
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mixc(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


@lru_cache(maxsize=32)
def sky(w, h, top):
    top = rgb(top)
    bottom = mixc(top, (255, 220, 200), 0.55)
    g = Image.new("RGB", (1, h))
    for y in range(h):
        g.putpixel((0, y), mixc(top, bottom, y / h))
    return g.resize((w, h))


@lru_cache(maxsize=32)
def photo(path, w, h):
    im = Image.open(path).convert("RGB")
    k = max(w / im.width, h / im.height) * 1.12
    return im.resize((int(im.width * k), int(im.height * k)))


EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
# keyword in the scene's lyrics/picture -> emoji drawn as a bouncing prop
PROPS = [("rain", "🌧️"), ("banana", "🍌"), ("strawberr", "🍓"), ("pumpkin", "🎃"), ("grape", "🍇"),
         ("sheep", "🐑"), ("lamb", "🐑"), ("wool", "🧶"), ("clock", "🕰️"), ("mouse", "🐭"),
         ("boat", "⛵"), ("duck", "🦆"), ("spider", "🕷️"), ("umbrella", "☂️"), ("rainbow", "🌈"),
         ("toothbrush", "🪥"), ("teeth", "🪥"), ("bubble", "🫧"), ("tub", "🛁"), ("towel", "🧺"),
         ("cat", "🐱"), ("fiddle", "🎻"), ("cow", "🐄"), ("dog", "🐶"), ("dish", "🍽️"), ("spoon", "🥄"),
         ("school", "🏫"), ("egg", "🥚"), ("humpty", "🥚"), ("monkey", "🐒"), ("tree", "🌳"),
         ("pail", "🪣"), ("bucket", "🪣"), ("horse", "🐴"), ("flower", "🌼"), ("butterfl", "🦋"),
         ("glue", "🩹"), ("sea", "🌊"), ("leaves", "🍃"), ("cottage", "🏡"), ("ball", "⚽")]


@lru_cache(maxsize=64)
def emoji(ch, size):
    try:
        f = ImageFont.truetype(EMOJI_FONT, 109)
    except OSError:
        return None
    im = Image.new("RGBA", (136, 128), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((68, 64), ch, font=f, embedded_color=True, anchor="mm")
    return im.resize((int(size * 136 / 128), size), Image.LANCZOS)


def emoji_props(scene):
    text = (" ".join(scene["lines"]) + " " + scene.get("picture", "")).lower()
    out = []
    for kw, ch in PROPS:
        if kw in text and ch not in out:
            out.append(ch)
    return out[:3]


def props_for(scene):
    text = (" ".join(scene["lines"]) + " " + scene.get("picture", "")).lower()
    return {"rain": "rain" in text and "sun" not in text, "moon": "moon" in text, "star": "star" in text and "moon" not in text,
            "sun": "sun" in text, "dark": sum(rgb(scene["sky"])) < 300}


def draw_face(d, x, y, r, t):
    ink = (60, 40, 20)
    d.ellipse([x - r * .35, y - r * .2, x - r * .2, y - r * .02], fill=ink)
    d.ellipse([x + r * .2, y - r * .2, x + r * .35, y - r * .02], fill=ink)
    d.arc([x - r * .35, y - r * .1, x + r * .35, y + r * .4], 20, 160, fill=ink, width=max(2, int(r * .06)))


def star_poly(x, y, r, rot):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        a = rot + i * math.pi / 5 - math.pi / 2
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    return pts


class Renderer:
    def __init__(self, rhyme, plan, w, h):
        self.r, self.p, self.w, self.h = rhyme, plan, w, h
        self.s = min(w, h) / 720
        rng = random.Random(rhyme["slug"])
        self.stars = [(rng.random() * w, rng.random() * h * 0.6, rng.random() * 6.28) for _ in range(70)]
        self.f_big = font(int(46 * self.s))
        self.f_small = font(int(30 * self.s))
        self.f_title = font(int(70 * self.s))
        self.portrait = h > w

    def scene_at(self, t):
        for ln in self.p["lines"]:
            if ln["start"] <= t < ln["end"]:
                return ln["scene"], ln
        if t < self.p["lines"][0]["start"]:
            return 0, None
        return len(self.r["scenes"]) - 1, None

    def frame(self, t):
        w, h, s = self.w, self.h, self.s
        beat = self.p["beat"]
        si, ln = self.scene_at(t)
        scene = self.r["scenes"][si]
        img_path = Path(f"assets/images/{self.r['slug']}/scene-{si + 1}.png")
        if img_path.exists():
            ph = photo(str(img_path), w, h)
            ln0 = next(l for l in self.p["lines"] if l["scene"] == si)
            k = min(1, (t - ln0["start"]) / 12)
            ox, oy = int((ph.width - w) * (0.5 - 0.3 * k)), int((ph.height - h) * 0.5)
            im = ph.crop((ox, oy, ox + w, oy + h))
            pr = {"rain": False, "moon": False, "star": False, "sun": False, "dark": False}
        else:
            im = sky(w, h, scene["sky"]).copy()
            pr = props_for(scene)
        d = ImageDraw.Draw(im, "RGBA")
        if pr["dark"]:
            for x, y, ph_ in self.stars:
                a = int(120 + 120 * math.sin(t * 2.5 + ph_))
                r = 2.5 * s
                d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 220, max(0, a)))
        cx, cy = w * 0.72, h * (0.2 if self.portrait else 0.24)
        if pr["moon"]:
            R = 85 * s
            d.ellipse([cx - R * 1.3, cy - R * 1.3, cx + R * 1.3, cy + R * 1.3], fill=(255, 240, 170, 70))
            d.ellipse([cx - R, cy - R * .92, cx + R, cy + R * .92], fill=(255, 205, 60))
            draw_face(d, cx, cy, R, t)
        if pr["star"]:
            R = (80 + 8 * math.sin(2 * math.pi * t / beat)) * s
            d.polygon(star_poly(cx, cy, R * 1.25, 0), fill=(255, 245, 170, 60))
            d.polygon(star_poly(cx, cy, R, math.sin(t) * 0.1), fill=(255, 215, 50), outline=(200, 150, 0))
            draw_face(d, cx, cy + R * .1, R * .7, t)
        if pr["sun"] and not pr["dark"]:
            R = 75 * s
            for i in range(12):
                a = i * math.pi / 6 + t * 0.3
                d.line([cx + math.cos(a) * R * 1.2, cy + math.sin(a) * R * 1.2,
                        cx + math.cos(a) * R * 1.6, cy + math.sin(a) * R * 1.6], fill=(255, 170, 40), width=int(8 * s))
            d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(255, 180, 40))
            draw_face(d, cx, cy, R, t)
        if not img_path.exists():
            base = h * (0.72 if self.portrait else 0.78)
            hill = mixc(rgb(scene["sky"]), (60, 160, 80), 0.75)
            d.ellipse([-w * 0.3, base - 60 * s, w * 0.7, base + h], fill=hill + (255,))
            d.ellipse([w * 0.3, base - 30 * s, w * 1.4, base + h], fill=mixc(hill, (0, 0, 0), 0.12) + (255,))
        if not img_path.exists():
            em = emoji_props(scene)
            spots = ([(0.62, 0.55), (0.82, 0.6), (0.72, 0.42)] if not self.portrait
                     else [(0.7, 0.5), (0.3, 0.42), (0.75, 0.36)])
            for k, ch in enumerate(em):
                size = int((150 if k == 0 else 110) * s)
                e = emoji(ch, size)
                if e is None:
                    break
                fx, fy = spots[k]
                bob = math.sin(2 * math.pi * t / (beat * 2) + k) * 10 * s
                im.paste(e, (int(w * fx - e.width / 2), int(h * fy - e.height / 2 + bob)), e)
        if pr["rain"]:
            for x, y, ph_ in self.stars:
                yy = (y + t * 400 * s + ph_ * 50) % (h * 0.8)
                d.line([x, yy, x - 4 * s, yy + 18 * s], fill=(220, 235, 255, 200), width=max(1, int(3 * s)))
        singing = ln is not None and t < ln["sing_end"]
        gy = h * (0.66 if self.portrait else 0.62)
        draw_momo(d, w * (0.42 if self.portrait else 0.3), gy, s * 1.1, t, beat, singing and ln["scene"] % 2 == 1)
        draw_pip(d, w * (0.2 if self.portrait else 0.12), gy - 10 * s, s * 0.9, t, beat, singing and ln["scene"] % 2 == 0)
        self.lyrics(d, t, ln)
        if t < self.p["lines"][0]["start"]:
            self.title(d, t)
        return im

    def title(self, d, t):
        w, h, s = self.w, self.h, self.s
        txt = self.r["title"]
        f = self.f_title
        while d.textlength(txt, font=f) > w * 0.9 and f.size > 20:
            f = font(f.size - 4)
        bounce = math.sin(t * 4) * 6 * s
        y = h * 0.3 + bounce
        d.text((w / 2, y), txt, font=f, anchor="mm", fill=(255, 255, 255),
               stroke_width=int(6 * s), stroke_fill=(230, 80, 120))

    def lyrics(self, d, t, ln):
        if ln is None:
            return
        w, h, s = self.w, self.h, self.s
        f = self.f_big
        words = ln["text"].split()
        prog = (t - ln["start"]) / max(0.1, ln["sing_end"] - ln["start"])
        lit = int(min(1, prog) * len(words) + 0.999) if prog > 0 else 0
        total = d.textlength(ln["text"], font=f)
        while total > w * 0.9 and f.size > 18:
            f = font(f.size - 2)
            total = d.textlength(ln["text"], font=f)
        y = h * (0.88 if self.portrait else 0.9)
        pad = 18 * s
        d.rounded_rectangle([w / 2 - total / 2 - pad, y - f.size * 0.8 - pad / 2,
                             w / 2 + total / 2 + pad, y + f.size * 0.8 + pad / 2],
                            radius=int(24 * s), fill=(255, 255, 255, 215))
        x = w / 2 - total / 2
        for i, wd in enumerate(words):
            col = (230, 60, 110) if i < lit else (60, 60, 90)
            d.text((x, y), wd, font=f, anchor="lm", fill=col)
            x += d.textlength(wd + " ", font=f)


def render_video(rhyme, plan, audio, out, w, h):
    rd = Renderer(rhyme, plan, w, h)
    n = int(plan["total"] * FPS)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-i", str(audio),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-shortest", str(out)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(n):
        pr.stdin.write(rd.frame(i / FPS).tobytes())
    pr.stdin.close()
    if pr.wait():
        raise SystemExit("ffmpeg failed")


def thumbnail(rhyme, plan, out, w=1280, h=720):
    rd = Renderer(rhyme, plan, w, h)
    t = plan["lines"][0]["start"] - 0.5
    im = rd.frame(t)
    im.save(out)
