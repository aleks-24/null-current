import argparse
from contextlib import contextmanager
import json
import logging
import os
from pathlib import Path
import re
import signal
from threading import Event
import time
from uuid import UUID

from .api import ApiError, Client, Mailbox, Paperclip
from .store import Store
from .worker import Worker, address, timestamp


STATE = Path(os.environ.get("NC_STATE_DIR", "/state"))
LOG = logging.getLogger("null-current")


@contextmanager
def lock(name, *, nonblocking=False):
    import fcntl

    with (STATE / name).open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0))
        yield


def config(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Missing {name}")
    return value


def secret(name):
    try:
        value = (Path("/run/secrets") / name).read_text().strip()
    except OSError:
        raise ValueError(f"Cannot read secret file {name}") from None
    if not value:
        raise ValueError(f"Secret file {name} is empty")
    return value


def build_worker(store):
    founder = config("NC_FOUNDER_EMAIL").casefold()
    if address(founder) != founder or "@" not in founder:
        raise ValueError("NC_FOUNDER_EMAIL must contain one bare email address")
    code = secret("intake_code")
    if not re.fullmatch(r"[0-9a-f]{48}", code):
        raise ValueError("intake_code must be 48 lowercase hex characters")
    return Worker(
        store,
        Paperclip(
            Client("Paperclip", config("NC_PAPERCLIP_URL"), secret("paperclip_token"),
                   host=config("NC_PAPERCLIP_HOST").split(",")[0].strip()),
            str(UUID(config("NC_COMPANY_ID"))), str(UUID(config("NC_CEO_AGENT_ID"))),
        ),
        Mailbox(Client("Resend", "https://api.resend.com", secret("resend_key"), pace=.55),
                str(UUID(config("NC_RESEND_INBOX_ID")))),
        founder, code, timestamp(config("NC_START_AFTER")),
        os.environ.get("NC_AUTO_REPLY") == "1",
    )


def loop(store):
    worker = build_worker(store)
    worker.paperclip.check()
    stop = Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    failures = 0
    with lock("worker.lock", nonblocking=True):
        LOG.info("Worker started. Dispatch paused=%s", store.value("paused") == "1")
        while not stop.is_set():
            delay = 60
            try:
                if store.value("paused") != "1":
                    worker.discover()
                with lock("dispatch.lock"):
                    if not stop.is_set():
                        worker.advance()
                store.setting("last_poll", time.time())
                failures = 0
            except (ApiError, KeyError, TypeError, ValueError) as error:
                failures += 1
                LOG.warning("Poll failed (%s).", str(error) if isinstance(error, ApiError)
                            else "provider response or configuration invalid")
                delay = min(300, 60 * failures)
            stop.wait(delay)


def main():
    os.umask(0o077)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=(
        "worker", "health", "status", "pause", "resume", "hold", "close", "export", "snapshot", "check",
    ))
    parser.add_argument("value", nargs="?")
    args = parser.parse_args()
    store = Store(STATE / "queue.sqlite")
    if args.action == "worker":
        try:
            loop(store)
        except (ValueError, ApiError, BlockingIOError) as error:
            LOG.error("%s", error)
            return 1
    elif args.action == "check":
        try:
            worker = build_worker(store)
            worker.paperclip.check()
            next(worker.mailbox.threads(), None)
        except (ValueError, ApiError) as error:
            LOG.error("%s", error)
            return 1
        print("Paperclip and Resend read checks passed.")
    elif args.action == "health":
        return 0 if time.time() - float(store.value("last_poll") or "0") < 240 else 1
    elif args.action == "status":
        store.print_summary()
    elif args.action == "export":
        print(json.dumps(store.export(), indent=2))
    elif args.action == "snapshot":
        store.snapshot(STATE / "snapshot.sqlite")
    else:
        with lock("dispatch.lock"):
            if args.action in ("pause", "resume"):
                store.setting("paused", int(args.action == "pause"))
            else:
                item = store.request(args.value)
                if not item:
                    parser.error("Unknown message ID")
                if store.value("paused") != "1":
                    parser.error("Pause the bridge before changing a request")
                if item["phase"] == "delivered":
                    parser.error("A delivered request is already complete")
                phase = "manual" if args.action == "close" else "hold"
                store.update(item["id"], f"operator set {phase}", phase=phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
