"""Thin client for TikTok's Content Posting API (photo upload to inbox as a draft)."""
import json
import time

import requests

import config

API = "https://open.tiktokapis.com"


class TikTokError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def access_token():
    """Refresh every run so the short-lived access token never expires on us."""
    tok = json.loads(config.TOKEN_PATH.read_text())
    r = requests.post(
        f"{API}/v2/oauth/token/",
        data={
            "client_key": config.TIKTOK_CLIENT_KEY,
            "client_secret": config.TIKTOK_CLIENT_SECRET,
            "grant_type": "refresh_token",
            "refresh_token": tok["refresh_token"],
        },
        timeout=30,
    )
    d = r.json()
    if "access_token" not in d:
        raise TikTokError(d.get("error", "token_error"), d.get("error_description", str(d)))
    config.TOKEN_PATH.write_text(json.dumps({
        "access_token": d["access_token"],
        "refresh_token": d.get("refresh_token", tok["refresh_token"]),
    }))
    return d["access_token"]


def upload_photo_draft(token, image_urls, title, description):
    body = {
        "post_info": {"title": title, "description": description},
        "source_info": {
            "source": "PULL_FROM_URL",
            "photo_cover_index": config.COVER_INDEX,
            "photo_images": image_urls,
        },
        "post_mode": "MEDIA_UPLOAD",
        "media_type": "PHOTO",
    }
    r = requests.post(
        f"{API}/v2/post/publish/content/init/",
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": "application/json; charset=UTF-8"},
        json=body, timeout=30,
    )
    d = r.json()
    err = d.get("error", {})
    if err.get("code", "ok") != "ok":
        raise TikTokError(err.get("code"), err.get("message", ""))
    return d["data"]["publish_id"]


def wait_for_inbox(token, publish_id, tries=10):
    status = None
    for _ in range(tries):
        r = requests.post(
            f"{API}/v2/post/publish/status/fetch/",
            headers={"Authorization": f"Bearer {token}",
                     "Content-Type": "application/json; charset=UTF-8"},
            json={"publish_id": publish_id}, timeout=30,
        )
        data = r.json().get("data", {})
        status = data.get("status")
        if status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            return status
        if status == "FAILED":
            return f"FAILED ({data.get('fail_reason')})"
        time.sleep(3)
    return status or "UNKNOWN"