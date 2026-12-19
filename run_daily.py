"""Daily entry point: sync photos, plan N slideshows with Claude, send them as TikTok drafts."""
import argparse
import json
import logging
import socket
import time
from datetime import datetime, timezone

import agent
import catalog
import config
import tiktok

STOP_CODES = {"spam_risk_too_many_pending_share", "spam_risk_too_many_posts",
              "spam_risk_user_banned_from_posting"}
NETWORK_HOSTS = ("api.anthropic.com", "open.tiktokapis.com")


def wait_for_network(log, timeout=600, interval=15):
    """After the Mac wakes, Wi-Fi can take a while to reconnect; wait until the APIs resolve."""
    deadline = time.monotonic() + timeout
    while True:
        try:
            for host in NETWORK_HOSTS:
                socket.getaddrinfo(host, 443)
            return
        except OSError:
            if time.monotonic() >= deadline:
                raise SystemExit(f"No internet connection after {timeout // 60} minutes; giving up.")
            log.info("No internet connection yet; retrying in %ds", interval)
            time.sleep(interval)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=3)
    ap.add_argument("--dry-run", action="store_true",
                    help="plan only, print the result, send nothing")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    log = logging.getLogger("run")

    wait_for_network(log)
    added = catalog.sync_new_photos()
    log.info("New photos catalogued: %d", added)

    plans = agent.plan_posts(args.count)
    log.info("Claude planned %d slideshows", len(plans))
    if args.dry_run:
        print(json.dumps(plans, indent=2))
        return

    config.require("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET")
    token = tiktok.access_token()
    con = catalog.db()
    url_of = {r["id"]: r["url"] for r in con.execute("SELECT id, url FROM photos")}

    for p in plans:
        urls = [url_of[i] for i in p["photo_ids"]]
        description = (p["caption"] + " " + " ".join(p["hashtags"])).strip()
        try:
            publish_id = tiktok.upload_photo_draft(token, urls, p["caption"], description)
        except tiktok.TikTokError as e:
            log.error("Upload failed (%s)", e)
            if e.code in STOP_CODES:
                break
            continue
        status = tiktok.wait_for_inbox(token, publish_id)
        log.info("Draft '%s' -> %s (%s)", p["theme"], status, publish_id)
        con.execute(
            "INSERT INTO posts(created_at, photo_ids, caption, publish_id, status) "
            "VALUES (?,?,?,?,?)",
            (datetime.now(timezone.utc).isoformat(), json.dumps(p["photo_ids"]),
             description, publish_id, status))
        con.commit()
        time.sleep(5)


if __name__ == "__main__":
    main()