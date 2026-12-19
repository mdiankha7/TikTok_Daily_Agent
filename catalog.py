"""Photo library: local folder -> public bucket -> Claude-written description -> SQLite."""
import hashlib
import io
import json
import sqlite3

import boto3
from anthropic import Anthropic
from PIL import Image, ImageOps

import config

claude = Anthropic()
EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def db():
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS photos(
            id TEXT PRIMARY KEY, url TEXT NOT NULL, description TEXT, tags TEXT);
        CREATE TABLE IF NOT EXISTS posts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL, photo_ids TEXT NOT NULL,
            caption TEXT, publish_id TEXT, status TEXT);
        """
    )
    return con


def reply_text(msg):
    """Join the text blocks of a reply; the model may put a thinking block first."""
    return "".join(b.text for b in msg.content if b.type == "text")


def parse_json(text):
    """Return the first complete JSON object in a reply, ignoring any text before or after it."""
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start != -1:
        try:
            obj, _ = decoder.raw_decode(text, start)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
        start = text.find("{", start + 1)
    raise ValueError(f"No JSON object in Claude's reply: {text[:200]!r}")


def describe(url):
    msg = claude.messages.create(
        model=config.MODEL,
        max_tokens=300,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "url", "url": url}},
                {"type": "text", "text": (
                    "Describe this photo for a content library. Reply with ONLY JSON: "
                    '{"description": "<one sentence: outfit, setting, mood>", '
                    '"tags": ["<5 to 8 short tags: garments, colors, style, setting, season>"]}'
                )},
            ],
        }],
    )
    data = parse_json(reply_text(msg))
    return data["description"], data["tags"]


def to_jpeg(path):
    """Upright JPEG within TikTok's 1080p photo limit: short side <= 1080, long side <= 1920."""
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    w, h = img.size
    scale = min(1.0, 1080 / min(w, h), 1920 / max(w, h))
    if scale < 1.0:
        img = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def sync_new_photos():
    """Upload any new local photo as JPEG, describe it with Claude, store it."""
    config.require("S3_BUCKET", "S3_ACCESS_KEY", "S3_SECRET_KEY", "PUBLIC_BASE_URL")
    con = db()
    known = {r["id"] for r in con.execute("SELECT id FROM photos")}
    s3 = boto3.client(
        "s3",
        endpoint_url=config.S3_ENDPOINT,
        aws_access_key_id=config.S3_ACCESS_KEY,
        aws_secret_access_key=config.S3_SECRET_KEY,
        region_name="auto",
    )
    added = 0
    for path in sorted(config.PHOTO_DIR.rglob("*")):
        if path.suffix.lower() not in EXTS:
            continue
        pid = hashlib.sha1(path.read_bytes()).hexdigest()[:16]
        if pid in known:
            continue
        key = f"photos/{pid}.jpg"
        s3.put_object(Bucket=config.S3_BUCKET, Key=key,
                      Body=to_jpeg(path), ContentType="image/jpeg")
        url = f"{config.PUBLIC_BASE_URL}/{key}"
        desc, tags = describe(url)
        con.execute("INSERT INTO photos VALUES (?,?,?,?)",
                    (pid, url, desc, json.dumps(tags)))
        con.commit()
        known.add(pid)  # identical files in the folder share an id; skip the copies
        added += 1
    return added