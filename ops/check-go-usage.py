"""Read OpenCode Go's allowance windows without running a model."""

import json
import math
import os
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def summarize(payload):
    windows = {}
    for name in ("rolling", "weekly", "monthly"):
        meter = payload["usage"][name]
        percent = meter["percent"]
        if type(percent) not in (int, float) or not math.isfinite(percent) or percent < 0:
            raise ValueError("invalid percentage")
        if meter["status"] not in ("ok", "rate-limited"):
            raise ValueError("invalid status")
        reset = datetime.fromisoformat(meter["resetsAt"].replace("Z", "+00:00"))
        if reset.tzinfo is None:
            raise ValueError("missing reset timezone")
        windows[name] = {
            "usedPercent": percent,
            "limited": meter["status"] == "rate-limited" or percent >= 100,
            "resetsAt": reset.astimezone(timezone.utc).isoformat(),
        }

    blocked = [window["resetsAt"] for window in windows.values() if window["limited"]]
    tight = [name for name, window in windows.items() if window["usedPercent"] >= 80]
    return {
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "windows": windows,
        "advice": "free_or_wait" if blocked else "reserve" if tight else "available",
        "tightWindows": tight,
        "retryAfter": max(blocked, default=None),
    }


def main():
    key = os.environ.get("OPENCODE_API_KEY")
    if not key:
        print(json.dumps({"advice": "unknown", "reason": "missing Go credential"}))
        return 1
    headers = {"Accept": "application/json", "Authorization": f"Bearer {key}"}
    workspace = os.environ.get("OPENCODE_GO_WORKSPACE_ID")
    if workspace:
        headers["x-opencode-org-id"] = workspace
    request = Request("https://opencode.ai/zen/go/v1/usage", headers=headers)
    try:
        with build_opener(NoRedirect).open(request, timeout=15) as response:
            result = summarize(json.load(response))
    except HTTPError as error:
        result = {"advice": "unknown", "reason": f"Go usage endpoint returned HTTP {error.code}"}
    except (URLError, TimeoutError, ValueError, AttributeError, KeyError, TypeError):
        result = {"advice": "unknown", "reason": "Go usage response unavailable or invalid"}
    print(json.dumps(result))
    return int(result["advice"] == "unknown")


if __name__ == "__main__":
    raise SystemExit(main())
