"""Write a NEW original rhyme from a one-line idea, using Claude.

    ANTHROPIC_API_KEY=... python pipeline/lyrics.py "a rhyme about brushing teeth"

Saves rhymes/<slug>.yaml. Read it before building: you are the editor.
Costs a few paise per rhyme on the Anthropic API (check current pricing).
"""
import json, os, re, sys
from pathlib import Path
import urllib.request
import yaml

MODEL = os.environ.get("LYRICS_MODEL", "claude-sonnet-5-5")
CHARACTERS = Path("CHARACTERS.md").read_text()

PROMPT = f"""You write ORIGINAL English nursery rhymes for children aged 2 to 6.
Never reuse or imitate the lyrics, titles or characters of any existing song,
channel or brand. Simple words, strong rhymes, a repeated chorus line,
gentle and positive, nothing scary. Use these characters where it fits:

{CHARACTERS}

Return ONLY YAML with this exact shape (5 to 7 scenes, 2 short lines each,
each line 5 to 9 words):

slug: kebab-case-title
title: Title In Words
source: original
tempo_bpm: 90 to 120
key: one of C D E F G A
characters: [Pip, Momo]
scenes:
  - lines: ["line one", "line two"]
    sky: "#hex background colour that suits the moment"
    picture: "one-sentence picture description for this scene"
"""


def main():
    idea = " ".join(sys.argv[1:]).strip() or "a happy rhyme about the rain"
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        sys.exit("Set ANTHROPIC_API_KEY (repo secret) to write new rhymes.")
    body = json.dumps({"model": MODEL, "max_tokens": 1500, "system": PROMPT,
                       "messages": [{"role": "user", "content": f"Idea: {idea}"}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", body, {
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    text = json.load(urllib.request.urlopen(req))["content"][0]["text"]
    text = re.sub(r"^```(yaml)?|```$", "", text.strip(), flags=re.M).strip()
    rhyme = yaml.safe_load(text)
    assert rhyme["scenes"] and all(len(s["lines"]) >= 1 for s in rhyme["scenes"])
    rhyme["source"] = "original"
    rhyme["slug"] = re.sub(r"[^a-z0-9-]", "", rhyme["slug"].lower())
    out = Path("rhymes") / f"{rhyme['slug']}.yaml"
    out.write_text("# ORIGINAL rhyme generated from idea: " + idea + "\n" +
                   yaml.safe_dump(rhyme, sort_keys=False, allow_unicode=True))
    print(out)


if __name__ == "__main__":
    main()
