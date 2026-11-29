"""Planner: Claude picks photos, order, captions, and judges how much reuse is too much."""
import json
from datetime import datetime, timezone

import config
from catalog import claude, db, parse_json, reply_text

SYSTEM = """You plan TikTok photo slideshows (carousels) for one creator.
Follow the creator's brief exactly. Each run you return N distinct slideshow drafts.

Rules:
- Use only photo ids from the library.
- You decide how much reuse is too much. Rotate photos so the feed does not feel
  repetitive: favor photos with low times_used or an old last_used, and avoid repeating
  the same cover photo, the same photo combination, or the same theme seen in recent_posts.
  Reuse is allowed when the library is small or a photo clearly fits the theme.
- Each slideshow needs one coherent theme and a deliberate order, strongest cover first.
- Captions: under 90 characters, natural, structured differently from recent captions.
  3 to 5 hashtags at most. No promotional or repetitive spam patterns.
- Reply with ONLY JSON:
  {"posts":[{"theme":"...","photo_ids":["..."],"caption":"...","hashtags":["#..."],
  "reason":"one sentence on your reuse judgment"}]}"""


def plan_posts(n):
    con = db()
    photos = con.execute("SELECT * FROM photos").fetchall()
    if len(photos) < 2:
        raise SystemExit("Library has fewer than 2 photos.")

    # Only drafts that reached the inbox count as used; failed uploads stay in the log only.
    rows = con.execute(
        "SELECT created_at, photo_ids, caption FROM posts "
        "WHERE status IN ('SEND_TO_USER_INBOX', 'PUBLISH_COMPLETE') ORDER BY id").fetchall()
    count, last = {}, {}
    for r in rows:
        for pid in json.loads(r["photo_ids"]):
            count[pid] = count.get(pid, 0) + 1
            last[pid] = r["created_at"][:10]

    library = [{
        "id": p["id"], "desc": p["description"], "tags": json.loads(p["tags"]),
        "times_used": count.get(p["id"], 0), "last_used": last.get(p["id"]),
    } for p in photos]
    recent = [{
        "date": r["created_at"][:10], "photo_ids": json.loads(r["photo_ids"]),
        "caption": r["caption"],
    } for r in rows[-15:]]

    system = SYSTEM + "\n\nCREATOR BRIEF:\n" + config.BRIEF_PATH.read_text()
    notes = config.BASE / "style_notes.txt"
    if notes.exists():
        system += ("\n\nSTYLE NOTES (patterns learned from reference creators; the brief wins "
                   "if they conflict, and never copy their captions):\n" + notes.read_text())

    msg = claude.messages.create(
        model=config.MODEL,
        max_tokens=4000,
        system=system,
        messages=[{"role": "user", "content": json.dumps({
            "today": datetime.now(timezone.utc).date().isoformat(),
            "n": n, "library": library, "recent_posts": recent,
        })}],
    )
    data = parse_json(reply_text(msg))

    valid = {p["id"] for p in photos}
    plans = []
    for post in data["posts"]:
        ids = []
        for i in post["photo_ids"]:
            if i in valid and i not in ids:
                ids.append(i)
        if len(ids) < 2:
            continue
        plans.append({
            "theme": post.get("theme", ""),
            "photo_ids": ids[:35],
            "caption": post["caption"].strip()[:90],
            "hashtags": post.get("hashtags", [])[:5],
            "reason": post.get("reason", ""),
        })
    return plans[:n]