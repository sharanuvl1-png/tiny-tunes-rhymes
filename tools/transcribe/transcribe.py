"""Transcribe each wav/flac in this folder with word timestamps (used to time lyric captions)."""
import glob, json, os
import soundfile as sf
from faster_whisper import WhisperModel

m = WhisperModel("small.en", device="cpu", compute_type="int8")
out, text = {}, []
here = os.path.dirname(os.path.abspath(__file__))
for f in sorted(glob.glob(os.path.join(here, "*.wav")) + glob.glob(os.path.join(here, "*.flac"))):
    audio, sr = sf.read(f, dtype="float32")
    segs, _ = m.transcribe(audio, word_timestamps=True, beam_size=5)
    segs = list(segs)
    out[os.path.basename(f)] = [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)}
                                for s in segs for w in s.words]
    text.append(f"## {os.path.basename(f)}\n" + "\n".join(f"[{int(s.start)//60:02d}:{int(s.start)%60:02d}] {s.text.strip()}" for s in segs))
json.dump(out, open("timings.json", "w"), indent=1)
open("transcript.md", "w").write("\n\n".join(text))
