"""Build everything for one rhyme: song, long video, Short, thumbnail, YouTube text.

    python pipeline/make.py rhymes/mango-moon.yaml [--voice voices/en_GB-xxx.onnx] [--fast]

Output goes to out/<slug>/. Nothing is uploaded anywhere.
"""
import argparse, json, sys
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).parent))
import music, animate, metadata

ap = argparse.ArgumentParser()
ap.add_argument("rhyme")
ap.add_argument("--voice", help="Piper .onnx voice for singing")
ap.add_argument("--fast", action="store_true", help="small preview (480p, no Short)")
a = ap.parse_args()

rhyme = yaml.safe_load(Path(a.rhyme).read_text())
out = Path("out") / rhyme["slug"]
out.mkdir(parents=True, exist_ok=True)

print("1/4 music + vocals")
plan = music.render(rhyme, out / "song.wav", a.voice)
print(f"    {plan['total']:.0f}s, sung vocals: {plan['sung']}")

print("2/4 video")
if a.fast:
    animate.render_video(rhyme, plan, out / "song.wav", out / "preview.mp4", 854, 480)
else:
    animate.render_video(rhyme, plan, out / "song.wav", out / "video.mp4", 1920, 1080)
    print("3/4 short (vertical)")
    animate.render_video(rhyme, plan, out / "song.wav", out / "short.mp4", 1080, 1920)

print("4/4 thumbnail + youtube text")
animate.thumbnail(rhyme, plan, out / "thumbnail.png")
meta = metadata.build(rhyme, plan)
(out / "youtube.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
(out / "youtube.txt").write_text(metadata.as_text(meta))
print("done ->", out)
