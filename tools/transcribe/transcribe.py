"""Print word-level timestamps for each wav in this folder (used to time lyric captions)."""
import glob, json, os
from faster_whisper import WhisperModel

m = WhisperModel("small.en", device="cpu", compute_type="int8")
out = {}
for f in sorted(glob.glob(os.path.join(os.path.dirname(__file__), "*.wav"))):
    segs, _ = m.transcribe(f, word_timestamps=True, vad_filter=False, beam_size=5,
                           initial_prompt="Twinkle, twinkle, little star, how I wonder what you are.")
    words = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)} for s in segs for w in s.words]
    out[os.path.basename(f)] = words
    print(os.path.basename(f), " ".join(f"{x['w']}@{x['s']}" for x in words))
json.dump(out, open("timings.json", "w"), indent=1)
