# Runs on a free Kaggle GPU. Makes, for each rhyme in SPEC:
#   <slug>/song.wav       full sung song (ACE-Step, Apache-2.0)
#   <slug>/words.json     word timings of the singing (faster-whisper, MIT)
#   <slug>/bg-N.png       painted background per scene (SDXL base, OpenRAIL++)
# and, if asked, characters/<name>.png cut-out character art (SDXL + rembg).
# The video itself is put together back on GitHub (pipeline/ai_video.py).
import gc, json, os, subprocess, sys

SPEC = json.loads(r'''__SPEC__''')
OUT = "/kaggle/working"


def sh(*a):
    print("+", " ".join(a), flush=True)
    subprocess.run(a, check=True)


def free():
    import torch
    gc.collect()
    torch.cuda.empty_cache()


# ACE-Step pins old versions that don't exist for Kaggle's Python, so install it without
# its pins and add its libraries at versions that do.
sh(sys.executable, "-m", "pip", "install", "-q", "--no-deps", "git+https://github.com/ace-step/ACE-Step.git")
sh(sys.executable, "-m", "pip", "install", "-q", "datasets", "librosa", "loguru", "pypinyin", "pytorch_lightning",
   "soundfile", "py3langid==0.3.0", "hangul-romanize", "num2words", "spacy", "click", "peft")
for opt in ("cutlet", "fugashi[unidic-lite]"):  # Japanese helpers; not needed for English
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", opt])
sh(sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers", "transformers", "accelerate", "faster-whisper", "rembg", "onnxruntime")

import torch  # noqa: E402

print("GPU:", torch.cuda.get_device_name(0), flush=True)
BF16 = torch.cuda.get_device_capability(0)[0] >= 8  # T4 (7.5) has no real bf16

# ---------- 1. songs ----------
from acestep.pipeline_ace_step import ACEStepPipeline  # noqa: E402

ace = ACEStepPipeline(dtype="bfloat16" if BF16 else "float32", cpu_offload=True, overlapped_decode=True)
for r in SPEC["rhymes"]:
    d = os.path.join(OUT, r["slug"])
    os.makedirs(d, exist_ok=True)
    print("song:", r["slug"], flush=True)
    ace(format="wav", audio_duration=r["duration"], prompt=r["tags"], lyrics=r["lyrics"],
        infer_step=60, guidance_scale=15.0, manual_seeds=[r.get("seed", 42)],
        save_path=os.path.join(d, "song.wav"))
del ace
free()

# ---------- 2. word timings ----------
from faster_whisper import WhisperModel  # noqa: E402

import glob  # noqa: E402
import librosa  # noqa: E402

wm = WhisperModel("small.en", device="cpu", compute_type="int8")  # Kaggle's CUDA libs don't match ctranslate2
for r in SPEC["rhymes"]:
    d = os.path.join(OUT, r["slug"])
    wavs = sorted(glob.glob(os.path.join(d, "*.wav")))
    print("files:", r["slug"], os.listdir(d), flush=True)
    if not wavs:
        continue
    if wavs[0] != os.path.join(d, "song.wav"):
        os.rename(wavs[0], os.path.join(d, "song.wav"))
    try:
        audio, _ = librosa.load(os.path.join(d, "song.wav"), sr=16000, mono=True)
        segs, _ = wm.transcribe(audio, word_timestamps=True,
                                initial_prompt=r["plain_lyrics"][:800], vad_filter=False)
        words = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)} for s in segs for w in (s.words or [])]
    except Exception as e:  # karaoke falls back to even timing
        print("whisper failed:", e, flush=True)
        words = []
    json.dump(words, open(os.path.join(d, "words.json"), "w"))
    print("words:", r["slug"], len(words), flush=True)
del wm
free()

# ---------- 3. pictures ----------
from diffusers import StableDiffusionXLPipeline  # noqa: E402

pipe = StableDiffusionXLPipeline.from_pretrained(
    "stabilityai/stable-diffusion-xl-base-1.0", torch_dtype=torch.float16, variant="fp16", use_safetensors=True).to("cuda")
try:
    pipe.vae.enable_slicing()
except Exception:
    pass
NEG = ("text, letters, watermark, signature, logo, photo, realistic, scary, dark horror, "
       "deformed, extra limbs, blurry, lowres, ugly, people, crowd")
STYLE = SPEC["style"]
for r in SPEC["rhymes"]:
    d = os.path.join(OUT, r["slug"])
    for i, bg in enumerate(r["backgrounds"]):
        g = torch.Generator("cuda").manual_seed(1000 + i)
        im = pipe(f"{bg}, {STYLE}, wide empty scenery, background art", negative_prompt=NEG,
                  width=1344, height=768, num_inference_steps=30, guidance_scale=6.5, generator=g).images[0]
        im.save(os.path.join(d, f"bg-{i + 1}.png"))
        print("bg:", r["slug"], i + 1, flush=True)

if SPEC.get("characters"):
    from rembg import remove  # noqa: E402
    cd = os.path.join(OUT, "characters")
    os.makedirs(cd, exist_ok=True)
    for c in SPEC["characters"]:
        for k in range(3):  # three candidates to choose from
            g = torch.Generator("cuda").manual_seed(7 + k)
            im = pipe(f"{c['prompt']}, {STYLE}, single character, full body, centered, plain white background",
                      negative_prompt=NEG + ", background scenery, multiple characters",
                      width=1024, height=1024, num_inference_steps=35, guidance_scale=7.0, generator=g).images[0]
            remove(im).save(os.path.join(cd, f"{c['name']}-{k + 1}.png"))
            print("character:", c["name"], k + 1, flush=True)
print("ALL DONE", flush=True)
