import os
from pathlib import Path
from dotenv import load_dotenv

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

MODEL = "claude-sonnet-5-5"
DB_PATH = BASE / "agent.db"
TOKEN_PATH = BASE / "tiktok_tokens.json"
# Your private brief lives in brief.local.txt (git-ignored); brief.txt is the public template.
BRIEF_PATH = BASE / "brief.local.txt"
if not BRIEF_PATH.exists():
    BRIEF_PATH = BASE / "brief.txt"

TIKTOK_CLIENT_KEY = os.environ.get("TIKTOK_CLIENT_KEY", "")
TIKTOK_CLIENT_SECRET = os.environ.get("TIKTOK_CLIENT_SECRET", "")
TIKTOK_REDIRECT_URI = os.environ.get("TIKTOK_REDIRECT_URI", "")

S3_ENDPOINT = os.environ.get("S3_ENDPOINT") or None
S3_BUCKET = os.environ.get("S3_BUCKET", "")
S3_ACCESS_KEY = os.environ.get("S3_ACCESS_KEY", "")
S3_SECRET_KEY = os.environ.get("S3_SECRET_KEY", "")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
PHOTO_DIR = Path(os.environ.get("PHOTO_DIR", BASE / "photos"))

# Official TikTok example uses 1 for the cover. Check which photo shows up
# as the cover in your first draft and adjust if it is off by one.
COVER_INDEX = 1


def require(*names):
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        raise SystemExit(f"Missing in .env: {', '.join(missing)}")