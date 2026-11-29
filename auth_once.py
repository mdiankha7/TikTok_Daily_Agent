"""Run once by hand to authorize your TikTok account and save the tokens."""
import json
import secrets
import urllib.parse

import requests

import config
import tiktok

config.require("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REDIRECT_URI")

state = secrets.token_urlsafe(16)
url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
    "client_key": config.TIKTOK_CLIENT_KEY,
    "scope": "video.upload",
    "response_type": "code",
    "redirect_uri": config.TIKTOK_REDIRECT_URI,
    "state": state,
})
print("Open this URL, log in, approve, then copy the full URL you land on:\n")
print(url, "\n")

landed = input("Paste the full redirected URL: ").strip()
qs = urllib.parse.parse_qs(urllib.parse.urlparse(landed).query)
if qs.get("state", [""])[0] != state:
    raise SystemExit("State mismatch, aborting.")
code = qs["code"][0]

r = requests.post(
    f"{tiktok.API}/v2/oauth/token/",
    data={
        "client_key": config.TIKTOK_CLIENT_KEY,
        "client_secret": config.TIKTOK_CLIENT_SECRET,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": config.TIKTOK_REDIRECT_URI,
    },
    timeout=30,
)
d = r.json()
if "access_token" not in d:
    raise SystemExit(f"Failed: {d}")
config.TOKEN_PATH.write_text(json.dumps({
    "access_token": d["access_token"], "refresh_token": d["refresh_token"]}))
print("Saved tiktok_tokens.json")