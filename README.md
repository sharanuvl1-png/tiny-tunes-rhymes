# Tiny Tunes Rhymes

Makes complete English nursery-rhyme videos for a kids' YouTube channel:
**lyrics → music → singing → animated characters → video + Short → thumbnail + YouTube text.**
Nothing is ever uploaded automatically. You review and upload yourself.

## Make a video (from your phone)
1. GitHub → **Actions** → **Make rhyme video** → **Run workflow**.
2. Either type an **idea** ("Momo learns to brush his teeth") to write a brand-new rhyme,
   or a **rhyme** file such as `rhymes/twinkle-twinkle.yaml`.
3. To make many at once: add rhyme files to `rhymes/` (each new file is built automatically), or run **Make many rhyme videos** to rebuild all.
4. In about 10-20 minutes, download the **rhyme-video** zip from the run page:
   `video.mp4` (1080p), `short.mp4` (vertical), `thumbnail.png`, `youtube.txt`, `song.wav`.
5. Follow [UPLOAD_CHECKLIST.md](UPLOAD_CHECKLIST.md).

Writing new rhymes needs the repo secret `ANTHROPIC_API_KEY`
(Settings → Secrets and variables → Actions). Building from an existing rhyme file needs nothing.

## What's inside
| Part | File | How |
|---|---|---|
| Lyrics | `pipeline/lyrics.py` | Claude writes an original rhyme from your idea (you edit it) |
| Music | `pipeline/music.py` | Original melody + backing track synthesised in code |
| Singing | `pipeline/music.py` | Free Piper voice, re-pitched onto the melody |
| Characters | `pipeline/characters.py`, `CHARACTERS.md` | Pip the parrot and Momo the elephant, drawn in code |
| Animation | `pipeline/animate.py` | Dancing characters, moon/star/sun, karaoke lyrics |
| YouTube text | `pipeline/metadata.py` | Title, description, tags, made-for-kids flag |

Want richer art? Put your own pictures in `assets/images/<slug>/scene-1.png` … and they
replace the drawn backgrounds (with a slow zoom).

## Rules we follow
- Only **original** rhymes or **public-domain** classics. Never copy another channel's songs,
  characters, art or names.
- Every video is reviewed by a person before upload.

## Run locally
```
pip install numpy pillow pyyaml soundfile pyworld piper-tts   # + ffmpeg
python pipeline/make.py rhymes/mango-moon.yaml --fast          # quick 480p preview
```
