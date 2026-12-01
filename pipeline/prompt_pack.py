"""Write a Google Flow + Gemini prompt pack (Markdown) for every rhyme into prompt-packs/."""
import glob
from pathlib import Path
import yaml

PIP = ("3D cartoon render, cute small bright-green parrot with a yellow chest, red feather tuft on its head, "
       "big round friendly eyes, tiny orange beak, smiling, full body, plain white background, soft studio lighting, kids animation style")
MOMO = ("3D cartoon render, cute baby elephant, soft grey-blue skin, big pink ears, short curly trunk, wearing a "
        "little blue cap, big friendly eyes, smiling, full body, plain white background, soft studio lighting, kids animation style")
STYLE = "3D animated kids cartoon, bright cheerful colours, soft lighting, smooth gentle bouncy motion, 16:9"
CAM = ["camera slowly zooms in", "camera gently pans sideways", "camera tilts up", "camera orbits slowly around them",
       "camera zooms out to show the whole scene", "close-up, then pull back"]


def pack(r):
    n = sum(len(s["lines"]) for s in r["scenes"])
    secs = max(45, round(8 + n * 4.5))
    lyrics = "\n".join("> " + " ".join(s["lines"]) for s in r["scenes"])
    who = "Pip and Momo"
    out = [f"# {r['title']}: Google Flow + Gemini prompt pack", "",
           f"Source: {'public-domain classic' if r.get('source') == 'public-domain' else 'original, written for this channel'}. About {secs} seconds.", "",
           "## 1. Music (Gemini → Create music)",
           f"> Cheerful children's nursery rhyme song, clear happy female singer, English, ukulele, glockenspiel, soft drums and hand claps, bouncy, simple catchy melody, {r.get('tempo_bpm', 105)} bpm, about {secs} seconds. Sing these exact lyrics:",
           ">", lyrics, "",
           "## 2. Characters (Flow → make once, then reuse with \"Add to prompt\")",
           f"**Pip:** `{PIP}`", "", f"**Momo:** `{MOMO}`", "",
           "## 3. Scenes (add Pip + Momo, generate image, then animate ~8 s each)"]
    for i, s in enumerate(r["scenes"]):
        pic = s.get("picture", s.get("background", ""))
        out.append(f"{i + 1}. *Sung here:* \"{' '.join(s['lines'])}\"  ")
        out.append(f"   `{pic}, with {who} acting it out happily, {CAM[i % len(CAM)]}, {STYLE}`")
    out += ["", "## 4. Edit",
            "- Clips in order, song underneath; trim each clip to its line.",
            "- Lyrics as big rounded captions. Export 1080p. Also cut a vertical Short.",
            "- Upload: Made for kids = Yes. Answer the AI/synthetic question honestly.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    Path("prompt-packs").mkdir(exist_ok=True)
    idx = ["# Prompt packs", ""]
    for f in sorted(glob.glob("rhymes/*.yaml")):
        r = yaml.safe_load(Path(f).read_text())
        Path(f"prompt-packs/{r['slug']}.md").write_text(pack(r))
        idx.append(f"- [{r['title']}]({r['slug']}.md)")
    Path("prompt-packs/README.md").write_text("\n".join(idx) + "\n")
    print(len(idx) - 2, "packs")
