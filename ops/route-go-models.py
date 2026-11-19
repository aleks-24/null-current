"""Forward fresh Go quota changes to the private Paperclip routine."""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def route(profile):
    config = json.loads((profile / "routing.json").read_text())
    snapshot = json.loads((profile / "latest.json").read_text())
    now = datetime.now(timezone.utc)
    if snapshot.get("advice") not in {"available", "reserve", "free_or_wait"}:
        return
    checked = datetime.fromisoformat(snapshot["checkedAt"])
    if not timedelta(0) <= now - checked <= timedelta(minutes=15):
        return
    limited = any(snapshot["windows"][name]["limited"] is True for name in ("rolling", "weekly", "monthly"))
    last = profile / "routing-delivery"
    mode = "limited" if limited else "available"
    if last.exists() and last.read_text() == mode and (not limited or now.timestamp() - last.stat().st_mtime < 900):
        return
    public_id = config["publicId"]
    if not public_id or not public_id.isascii() or not public_id.replace("-", "").replace("_", "").isalnum():
        raise ValueError("invalid routine identifier")
    opener = build_opener(NoRedirect)
    if limited:
        with opener.open("https://models.dev/api.json", timeout=10) as response:
            cost = json.load(response)["opencode"]["models"]["deepseek-v4.1-flash-free"]["cost"]
        if cost["input"] != 0 or cost["output"] != 0:
            return
    request = Request(
        "http://127.0.0.1:3100/api/routine-triggers/public/" + public_id + "/fire",
        data=json.dumps({"kind": "nc-go-quota", "mode": mode, "checkedAt": snapshot["checkedAt"]}).encode(),
        headers={"Authorization": "Bearer " + config["webhookSecret"], "Content-Type": "application/json"},
    )
    with opener.open(request, timeout=10):
        last.write_text(mode)


if __name__ == "__main__":
    try:
        route(Path(sys.argv[1]))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Quota event deferred ({type(error).__name__})", file=sys.stderr)
        sys.exit(1)
