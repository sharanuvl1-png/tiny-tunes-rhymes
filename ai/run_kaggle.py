"""Send rhymes to a free Kaggle GPU, wait, and download the results into ai_out/.

    KAGGLE_USERNAME=.. KAGGLE_KEY=.. python ai/run_kaggle.py rhymes/a.yaml rhymes/b.yaml [--characters]
"""
import json, os, re, subprocess, sys, time
from pathlib import Path
import yaml

STYLE = ("children's picture book illustration, cute 3D cartoon render, bright cheerful colours, "
         "soft lighting, rounded shapes, high quality, kids animation style")
TAGS = ("children's song, nursery rhyme, cheerful, happy, clear female vocal, english, "
        "ukulele, glockenspiel, piano, hand claps, bouncy, simple catchy melody, {bpm} bpm")
CHARACTERS = [
    {"name": "pip", "prompt": "a small cute bright-green parrot with a yellow chest, a red feather tuft on its head, "
                               "big round friendly eyes, tiny orange beak, smiling"},
    {"name": "momo", "prompt": "a cute baby elephant, soft grey-blue skin, big pink ears, short curly trunk, "
                                "wearing a little blue cap, big friendly eyes, smiling"},
]


def song_lyrics(r):
    seen, out = {}, []
    for sc in r["scenes"]:
        key = tuple(sc["lines"])
        seen[key] = seen.get(key, 0) + 1
    for sc in r["scenes"]:
        tag = "[chorus]" if seen[tuple(sc["lines"])] > 1 else "[verse]"
        out.append(tag + "\n" + "\n".join(sc["lines"]))
    return "\n\n".join(out)


def background(sc):
    if sc.get("background"):
        return sc["background"]
    p = sc.get("picture", "")
    p = re.sub(r"\b(Pip|Momo)( the [a-z -]+?(parrot|elephant))?\b", "", p)
    p = re.sub(r"\s+,|,\s*,", ",", p).strip(" ,")
    return p


def spec_for(files, chars):
    rhymes = []
    for f in files:
        r = yaml.safe_load(Path(f).read_text())
        n = sum(len(s["lines"]) for s in r["scenes"])
        rhymes.append({
            "slug": r["slug"], "tags": TAGS.format(bpm=r.get("tempo_bpm", 105)),
            "lyrics": song_lyrics(r), "plain_lyrics": " ".join(l for s in r["scenes"] for l in s["lines"]),
            "duration": min(170, round(8 + n * 4.2)), "seed": 42,
            "backgrounds": [background(s) for s in r["scenes"]],
        })
    return {"style": STYLE, "rhymes": rhymes, "characters": CHARACTERS if chars else []}


def kaggle(*a, check=True):
    p = subprocess.run(["kaggle", *a], capture_output=True, text=True)
    print(p.stdout.strip(), p.stderr.strip())
    if check and p.returncode:
        sys.exit(f"kaggle {a[0]} {a[1]} failed")
    return p.stdout


def show_log():
    for f in Path("ai_out").glob("*.log"):
        try:
            rows = json.loads(f.read_text())
            text = "".join(r.get("data", "") for r in rows)
        except Exception:
            text = f.read_text()
        print("----- Kaggle log (last 80 lines) -----")
        print("\n".join(text.splitlines()[-80:]))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    chars = "--characters" in sys.argv or not Path("assets/characters/pip.png").exists()
    spec = spec_for(args, chars)
    user = os.environ["KAGGLE_USERNAME"]
    slug = "tiny-tunes-" + time.strftime("%Y%m%d-%H%M%S")
    kd = Path("ai_kernel"); kd.mkdir(exist_ok=True)
    code = Path("ai/kaggle_kernel.py").read_text().replace("__SPEC__", json.dumps(spec))
    (kd / "kernel.py").write_text(code)
    (kd / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{user}/{slug}", "title": slug, "code_file": "kernel.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "machine_shape": "NvidiaTeslaT4", "dataset_sources": [], "competition_sources": [], "kernel_sources": []}))
    out = kaggle("kernels", "push", "-p", str(kd), "--accelerator", "NvidiaTeslaT4")
    if "error" in out.lower() or "verif" in out.lower():
        sys.exit("Kaggle refused the job: " + out)
    m = re.search(r"kaggle\.com/code/([^/\s]+)/([^/\s]+)", out)
    if m:  # use the real owner/slug Kaggle reports (the username secret may differ)
        user, slug = m.group(1), m.group(2)
    t0 = time.time()
    while True:
        time.sleep(60)
        st = kaggle("kernels", "status", f"{user}/{slug}", check=False)
        m = re.search(r'status "?([A-Za-z_.]+)', st)
        s = (m.group(1) if m else "").lower()
        print(f"[{int(time.time() - t0) // 60} min] {s}", flush=True)
        if "complete" in s:
            break
        if "error" in s or "cancel" in s:
            kaggle("kernels", "output", f"{user}/{slug}", "-p", "ai_out", check=False)
            show_log()
            sys.exit("Kaggle run failed; see the log above")
        if s and not any(k in s for k in ("running", "complete")) and time.time() - t0 > 20 * 60:
            sys.exit(f"Kaggle never started the job (status '{s}'). Is the Kaggle phone number verified?")
        if time.time() - t0 > 5.5 * 3600:
            sys.exit("Kaggle run took too long")
    kaggle("kernels", "output", f"{user}/{slug}", "-p", "ai_out")
    show_log()


if __name__ == "__main__":
    main()
