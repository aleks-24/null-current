"""Read OpenCode Go's allowance windows without running a model."""

import json
import math
import os
import sys
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

WINDOWS = ("rolling", "weekly", "monthly")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def summarize(payload):
    windows = {}
    for name in WINDOWS:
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
    if blocked or tight:
        routine_slots = 0
    elif any(window["usedPercent"] >= 70 for window in windows.values()):
        routine_slots = 1
    else:
        routine_slots = 2
    return {
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "windows": windows,
        "advice": "free_or_wait" if blocked else "reserve" if tight else "available",
        "tightWindows": tight,
        "routineSlots": routine_slots,
        "retryAfter": max(blocked, default=None),
    }


def summarize_console(payload, workspace):
    if not workspace or payload["workspace"]["id"] != workspace:
        raise ValueError("unexpected Console workspace")
    meters = {}
    for name in WINDOWS:
        meter = payload["go"][name]
        if type(meter["limited"]) is not bool or type(meter["resetsAt"]) is not int:
            raise ValueError("invalid Console meter")
        meters[name] = {
            "percent": meter["percent"],
            "status": "rate-limited" if meter["limited"] else "ok",
            "resetsAt": datetime.fromtimestamp(meter["resetsAt"] / 1000, timezone.utc).isoformat(),
        }
    return summarize({"usage": meters})


def report(result):
    result.setdefault("checkedAt", datetime.now(timezone.utc).isoformat())
    result.setdefault("routineSlots", 0)
    print(json.dumps(result))
    return int(result["advice"] == "unknown")


def main():
    workspace = os.environ.get("OPENCODE_GO_WORKSPACE_ID")
    if sys.argv[1:] == ["--console-json"]:
        try:
            payload = json.load(sys.stdin)
            if isinstance(payload, dict):
                payload = payload.get("data", payload)
            return report(summarize_console(payload, workspace))
        except (ValueError, KeyError, TypeError, OSError, OverflowError):
            return report({"advice": "unknown", "reason": "Console meters unavailable for configured workspace"})

    key = os.environ.get("OPENCODE_API_KEY")
    if not key:
        return report({"advice": "unknown", "reason": "missing Go credential"})
    headers = {"Accept": "application/json", "Authorization": f"Bearer {key}"}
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
    return report(result)


if __name__ == "__main__":
    raise SystemExit(main())
