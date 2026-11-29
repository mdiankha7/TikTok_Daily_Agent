"""Study reference slideshows from other creators and write style_notes.txt for the planner.

Folder layout (one folder per post, slides numbered in order):

    references/<influencer>/<post>/01.png, 02.png, ..., caption.txt (optional)

Each post is analysed once and cached in references/.cache/, so re-running only
pays for new or changed posts. The per-post analyses are then combined into
style_notes.txt, which agent.py adds to the daily planning prompt.

    .venv/bin/python study_references.py            # analyse new posts, rebuild notes
    .venv/bin/python study_references.py --rebuild  # re-analyse every post
"""
import argparse
import base64
import hashlib
import io
import json
import re

from PIL import Image, ImageOps

import config
from catalog import claude, reply_text

REF_DIR = config.BASE / "references"
CACHE_DIR = REF_DIR / ".cache"
NOTES_PATH = config.BASE / "style_notes.txt"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_SLIDES = 35       # TikTok's photo post limit
MAX_SIDE = 1568       # larger images are downscaled by the API anyway

POST_PROMPT = """You are studying one TikTok photo slideshow from a men's fashion and lifestyle creator.
The images are the slides in order: image 1 is the cover.
{caption_block}
Write a compact analysis (bullet points, no preamble) covering:
- Theme: the single idea tying the slides together.
- Cover: what the cover shows and why it would stop someone scrolling.
- Sequence: how the slides progress (e.g. full fit -> details -> setting), and how many there are.
- Visual style: framing, setting, lighting, colour palette, editing, any text on slides.
- Caption: structure and tone (length, hook, voice). Describe the pattern; do not copy the wording.
- Hashtags: how many and what kind (broad vs niche).
- Why it works: the 2-3 choices most likely responsible for its reach.
If stats are given, weigh your judgement by them."""

SYNTH_PROMPT = """Below are analyses of reference TikTok photo slideshows from other creators, grouped by creator,
with view/like counts where known. Turn them into style notes for an AI that plans slideshows for
ANOTHER creator, whose brief is:

{brief}

The planner never sees images: it only sees one-sentence descriptions and tags of the creator's own
photos (outfit, setting, mood). So every note must be actionable through photo choice, slide order,
theme, caption and hashtags.

Write plain-text notes (no preamble), under 600 words, in these sections:
THEMES THAT WORK - recurring slideshow concepts, ranked by how well they performed.
COVER - what makes a strong first slide.
SEQUENCE - slide count and ordering patterns.
CAPTIONS - structural patterns and tone. Describe formulas abstractly; never quote or closely
paraphrase a reference caption, the creator's voice must stay their own.
HASHTAGS - count and mix.
AVOID - what the weaker posts did.
Point out where creators differ, and favour patterns shared by the best-performing posts."""


def natural_key(path):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", path.name)]


def find_posts():
    posts = []
    for creator in sorted(p for p in REF_DIR.iterdir() if p.is_dir() and not p.name.startswith(".")):
        for post in sorted(p for p in creator.iterdir() if p.is_dir()):
            slides = sorted((f for f in post.iterdir() if f.suffix.lower() in IMAGE_EXTS), key=natural_key)
            if slides:
                caption = post / "caption.txt"
                posts.append({
                    "creator": creator.name, "post": post.name, "slides": slides[:MAX_SLIDES],
                    "caption": caption.read_text().strip() if caption.exists() else "",
                })
    return posts


def fingerprint(post):
    h = hashlib.sha1(post["caption"].encode())
    for s in post["slides"]:
        h.update(s.name.encode())
        h.update(s.read_bytes())
    return h.hexdigest()


def image_block(path):
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return {"type": "image", "source": {
        "type": "base64", "media_type": "image/jpeg",
        "data": base64.standard_b64encode(buf.getvalue()).decode()}}


def ask(content, max_tokens):
    msg = claude.messages.create(
        model=config.MODEL, max_tokens=max_tokens,
        messages=[{"role": "user", "content": content}])
    text = reply_text(msg).strip()
    if not text:
        raise SystemExit(f"Claude returned no text (stop_reason={msg.stop_reason}).")
    return text


def analyse(post, rebuild):
    cache = CACHE_DIR / f"{post['creator']}__{post['post']}.json"
    fp = fingerprint(post)
    if not rebuild and cache.exists():
        saved = json.loads(cache.read_text())
        if saved.get("fingerprint") == fp:
            return saved["analysis"], False
    caption_block = (f"\nCaption, hashtags and stats from the post:\n{post['caption']}\n"
                     if post["caption"] else "\nNo caption or stats were provided.\n")
    content = [image_block(s) for s in post["slides"]]
    content.append({"type": "text", "text": POST_PROMPT.format(caption_block=caption_block)})
    analysis = ask(content, 4000)
    CACHE_DIR.mkdir(exist_ok=True)
    cache.write_text(json.dumps({"fingerprint": fp, "analysis": analysis}))
    return analysis, True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild", action="store_true", help="re-analyse every post, ignoring the cache")
    args = ap.parse_args()

    if not REF_DIR.exists():
        raise SystemExit("No references/ folder. See references/README.md.")
    posts = find_posts()
    if not posts:
        raise SystemExit("No posts found. Expected references/<influencer>/<post>/01.png ...")

    sections, new = {}, 0
    for p in posts:
        analysis, fresh = analyse(p, args.rebuild)
        new += fresh
        print(f"{'analysed' if fresh else 'cached  '}  {p['creator']}/{p['post']}  ({len(p['slides'])} slides)")
        sections.setdefault(p["creator"], []).append(
            f"--- {p['post']} ({len(p['slides'])} slides)\n{p['caption'] or '(no caption/stats)'}\n\n{analysis}")

    corpus = "\n\n".join(f"===== CREATOR: {c} =====\n" + "\n\n".join(s) for c, s in sections.items())
    notes = ask(SYNTH_PROMPT.format(brief=config.BRIEF_PATH.read_text().strip()) + "\n\n" + corpus, 8000)
    NOTES_PATH.write_text(notes + "\n")
    print(f"\n{len(posts)} posts from {len(sections)} creators ({new} newly analysed).")
    print(f"Wrote {NOTES_PATH.name}; the daily planner will use it from the next run.")


if __name__ == "__main__":
    main()
