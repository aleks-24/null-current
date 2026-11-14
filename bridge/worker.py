import hashlib
import hmac
import time
from datetime import datetime, timezone
from email.utils import getaddresses

from .api import ApiError


REPLY = "NULL CURRENT REPLY\n"
HANDOFF = "\nNULL CURRENT HANDOFF\n"
MAX_BODY = 16000


def timestamp(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timestamp must include its timezone")
    return result.astimezone(timezone.utc)


def address(value):
    addresses = getaddresses([value])
    return addresses[0][1].casefold() if len(addresses) == 1 else ""


def intake(message, thread_id, founder, code, start_after):
    if message.get("direction") != "inbound":
        return None
    received = message.get("received_at")
    if not received or timestamp(received) < start_after:
        return None
    if address(message.get("from") or "") != founder:
        return None

    subject = " ".join((message.get("subject") or "(no subject)").split())
    body = (message.get("text") or "").replace("\r\n", "\n")
    first_line, _, remainder = body.lstrip("\n").partition("\n")
    prefix = "Null Current code: "
    supplied = first_line[len(prefix):].strip() if first_line.startswith(prefix) else ""
    routing = [address(value) for value in message.get("reply_to") or []]
    authorized = hmac.compare_digest(supplied.encode(), code.encode())
    valid = (authorized and routing in ([], [founder]) and not message.get("attachments")
             and bool(remainder.strip()) and len(remainder) <= MAX_BODY)
    message_id = message["id"]
    digest = hashlib.sha256(message_id.encode()).hexdigest()
    return {
        "id": message_id,
        "thread_id": thread_id,
        "reference": f"ncemail{digest[:32]}",
        "subject": subject.replace(code, "[redacted]")[:160] if valid else "",
        "body": remainder.strip().replace(code, "[redacted]") if valid else "",
        "phase": "queued" if valid else "hold",
        "received_at": timestamp(received).isoformat(),
    }


def parse_reply(comments, agent):
    for comment in reversed(comments):
        if comment.get("authorAgentId") != agent or comment.get("deletedAt"):
            continue
        body = (comment.get("body") or "").strip().replace("\r\n", "\n")
        if body.startswith(REPLY) and HANDOFF in body:
            text, handoff = body[len(REPLY):].split(HANDOFF, 1)
            if text.strip() and len(text) <= MAX_BODY and handoff.strip():
                return text.strip(), handoff.strip()[:MAX_BODY]
    return None


class Worker:
    def __init__(self, store, paperclip, mailbox, founder, code, start_after, auto_reply):
        self.store = store
        self.paperclip = paperclip
        self.mailbox = mailbox
        self.founder = founder
        self.code = code
        self.start_after = start_after
        self.auto_reply = auto_reply
        self.scan = None
        self.next_intake = 0

    def discover(self):
        if time.monotonic() < self.next_intake:
            return
        if self.scan is None:
            self.scan = self.inbound_messages()
        try:
            for _ in range(50):
                thread_id, message = next(self.scan)
                if self.store.contains(message["id"]):
                    continue
                item = intake(message, thread_id, self.founder, self.code, self.start_after)
                if item:
                    self.store.add(item, "received" if item["phase"] == "queued" else "intake held")
        except StopIteration:
            self.scan = None
            self.next_intake = time.monotonic() + 60
        except (ApiError, KeyError, TypeError, ValueError):
            self.scan = None
            raise

    def inbound_messages(self):
        for thread in self.mailbox.threads():
            for message in self.mailbox.messages(thread["id"]):
                yield thread["id"], message

    def update(self, item, action, **values):
        self.store.update(item["id"], action, **values)

    def hold(self, item, reason):
        self.update(item, reason, phase="hold")

    def retry(self, item, error):
        attempts = item["attempts"] + 1
        if not error.transient or attempts >= 8:
            self.hold(item, str(error))
            return
        self.update(item, str(error), attempts=attempts,
                    retry_at=time.time() + min(900, 30 * 2 ** attempts))

    def assigned(self, item, issue):
        self.update(item, "Paperclip issue assigned", phase="assigned",
                    issue_id=issue["id"], assigned_at=time.time(), attempts=0, retry_at=0)

    def step(self, item):
        phase = item["phase"]
        if phase == "queued":
            if self.paperclip.ceo_running():
                return
            self.update(item, "creating Paperclip issue", phase="creating")
            try:
                self.assigned(item, self.paperclip.create(item))
            except ApiError as error:
                if error.status == 429:
                    self.update(item, "Paperclip rate limit", phase="queued")
                raise
        elif phase == "creating":
            matches = self.paperclip.find(item["reference"])
            if len(matches) == 1:
                self.assigned(item, matches[0])
            else:
                self.hold(item, "Paperclip create requires reconciliation")
        elif phase == "assigned":
            issue = self.paperclip.issue(item["issue_id"])
            if issue.get("assigneeAgentId") != self.paperclip.agent or issue.get("assigneeUserId"):
                self.hold(item, "issue reassigned")
            elif issue.get("status") in ("cancelled", "blocked") or time.time() - item["assigned_at"] > 900:
                self.hold(item, "CEO task needs review")
            elif issue.get("status") == "done":
                if self.paperclip.ceo_running():
                    return
                output = parse_reply(self.paperclip.comments(item["issue_id"]), self.paperclip.agent)
                if output is None:
                    self.hold(item, "completed issue has no valid CEO reply and handoff")
                    return
                text, handoff = (value.replace(self.code, "[redacted]") for value in output)
                self.update(item, "CEO reply ready", phase="ready", draft=text, handoff=handoff,
                            attempts=0, retry_at=0)
        elif not self.auto_reply:
            return
        elif phase == "ready":
            draft = self.mailbox.create_draft(item, self.founder)
            self.update(item, "Resend draft created", phase="drafted", draft_id=draft["id"],
                        attempts=0, retry_at=0)
        elif phase in ("drafted", "sending"):
            self.send(item)

    def send(self, item):
        draft = self.mailbox.draft(item["draft_id"])
        if draft.get("email_id"):
            if item["phase"] != "sending":
                self.hold(item, "Resend draft already sent outside bridge")
                return
            self.submitted(item, draft["email_id"])
            return
        valid = (
            draft.get("id") == item["draft_id"]
            and draft.get("type") == "reply"
            and draft.get("thread_id") == item["thread_id"]
            and draft.get("reply_to_email_id") == item["id"]
            and [address(value) for value in draft.get("to") or []] == [self.founder]
            and not any(draft.get(field) for field in ("cc", "bcc", "html", "attachments"))
            and draft.get("text") == item["draft"]
        )
        if not valid:
            self.hold(item, "stored Resend draft differs from expected text or routing")
            return
        issue = self.paperclip.issue(item["issue_id"])
        if (issue.get("status") != "done" or issue.get("assigneeAgentId") != self.paperclip.agent
                or issue.get("assigneeUserId")):
            self.hold(item, "issue changed after draft")
            return
        if item["send_started"] and time.time() - item["send_started"] >= 23 * 3600:
            self.hold(item, "send retry window closed; reconcile in Resend")
            return
        if item["phase"] == "drafted":
            self.update(item, "sending Resend draft", phase="sending", send_started=time.time())
        sent = self.mailbox.send(item["draft_id"], item["reference"] + "-reply")
        self.submitted(item, sent["id"])

    def submitted(self, item, outbound_id):
        self.update(item, "Resend accepted reply", phase="submitted", outbound_id=outbound_id,
                    attempts=0, retry_at=time.time() + 30)

    def check_deliveries(self):
        for item in self.store.deliveries(time.time()):
            try:
                status = self.mailbox.delivery(item["outbound_id"])
            except ApiError as error:
                self.retry_delivery(item, str(error))
                continue
            if status in ("delivered", "opened", "clicked"):
                self.update(item, "reply delivered", phase="delivered", delivery=status)
            elif status in ("bounced", "failed", "complained", "suppressed", "canceled"):
                self.update(item, "delivery requires review", phase="hold", delivery=status)
            else:
                self.retry_delivery(item, status)

    def retry_delivery(self, item, status):
        attempts = item["attempts"] + 1
        if attempts >= 24:
            self.update(item, "delivery status requires review", phase="hold", delivery=status)
        else:
            self.update(item, "delivery pending", delivery=status, attempts=attempts,
                        retry_at=time.time() + min(3600, 60 * 2 ** min(attempts, 6)))

    def advance(self):
        if self.store.value("paused") == "1":
            return
        item = self.store.next_request()
        if item and item["retry_at"] <= time.time():
            try:
                for _ in range(3):
                    self.step(item)
                    updated = self.store.request(item["id"])
                    if updated["phase"] == item["phase"] or updated["phase"] in ("hold", "submitted"):
                        break
                    item = updated
            except ApiError as error:
                self.retry(self.store.request(item["id"]), error)
        self.check_deliveries()
