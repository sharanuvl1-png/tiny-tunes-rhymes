"""Title, description, tags and the made-for-kids / AI flags for YouTube Studio."""


def build(rhyme, plan):
    title = rhyme["title"]
    chars = " and ".join(rhyme.get("characters", []))
    lyrics = "\n\n".join("\n".join(s["lines"]) for s in rhyme["scenes"])
    src = ("A classic public-domain nursery rhyme, with an original tune and animation."
           if rhyme.get("source") == "public-domain" else
           "An original nursery rhyme, written for this channel.")
    m, s = divmod(int(plan["total"]), 60)
    return {
        "title": f"{title} | Sing-Along Nursery Rhyme for Kids | Tiny Tunes",
        "short_title": f"{title} #shorts #nurseryrhymes #kidssongs",
        "description": (
            f"Sing along with {chars} in \"{title}\"! {src}\n\n"
            f"Lyrics:\n{lyrics}\n\n"
            "Made with care for little ones aged 2 to 6.\n"
            "Music, characters and animation are created for Tiny Tunes with the help of AI tools.\n\n"
            "#nurseryrhymes #kidssongs #singalong"),
        "tags": ["nursery rhymes", "kids songs", "sing along", "toddler songs",
                 "preschool", "bedtime songs", title.lower()],
        "category": "Education",
        "length": f"{m}:{s:02d}",
        "made_for_kids": True,
        "altered_or_synthetic_realistic": False,
        "notes": "Cartoon style, not realistic people or events, so the realistic-AI label is normally not required. Review before upload.",
    }


def as_text(m):
    return (f"TITLE:\n{m['title']}\n\nSHORT TITLE:\n{m['short_title']}\n\n"
            f"DESCRIPTION:\n{m['description']}\n\nTAGS:\n{', '.join(m['tags'])}\n\n"
            f"Category: {m['category']}\nMade for kids: YES\n"
            f"Altered or synthetic (realistic) content: {'YES' if m['altered_or_synthetic_realistic'] else 'NO'}\n"
            f"Note: {m['notes']}\n")
