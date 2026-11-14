import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import Mock

from bridge.api import ApiError
from bridge.store import Store
from bridge.worker import Worker, intake, timestamp


FOUNDER = "founder@example.test"
CODE = "e" * 48
START = timestamp("2026-11-14T00:00:00Z")
REPLY = "NULL CURRENT REPLY\nHere is my recommendation.\nNULL CURRENT HANDOFF\nReview with founder."


class Workflow(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = Store(Path(self.temp.name) / "queue.sqlite")
        self.addCleanup(self.store.db.close)
        self.mailbox = Mock()
        self.paperclip = Mock()
        self.paperclip.agent = "ceo"
        self.paperclip.ceo_running.return_value = False
        self.message = {
            "id": "inbound-1",
            "direction": "inbound",
            "received_at": "2026-11-14T12:00:00Z",
            "subject": "Decision request",
            "from": f"Founder <{FOUNDER}>",
            "text": f"Null Current code: {CODE}\nWhat should we prioritize?",
        }
        self.mailbox.threads.return_value = [{"id": "thread-1"}]
        self.mailbox.messages.return_value = [self.message]
        self.paperclip.create.return_value = {"id": "issue-1"}
        self.paperclip.issue.return_value = {"assigneeAgentId": "ceo", "status": "done"}
        self.paperclip.comments.return_value = [{"authorAgentId": "ceo", "body": REPLY}]
        self.mailbox.create_draft.return_value = {"id": "draft-1"}
        self.mailbox.draft.return_value = {
            "id": "draft-1", "type": "reply", "thread_id": "thread-1",
            "reply_to_email_id": "inbound-1", "to": [FOUNDER], "text": "Here is my recommendation.",
        }
        self.mailbox.send.return_value = {"id": "outbound-1"}
        self.mailbox.delivery.return_value = "delivered"
        self.worker = self.new_worker()

    def new_worker(self, auto_reply=True):
        return Worker(self.store, self.paperclip, self.mailbox, FOUNDER, CODE, START, auto_reply)

    def item(self):
        return self.store.request("inbound-1")

    def seed(self):
        self.worker.discover()
        self.store.setting("paused", "0")

    def test_round_trip_and_restart_deduplicate(self):
        self.seed()
        self.worker.advance()
        self.worker = self.new_worker()
        self.worker.discover()
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "submitted")
        self.assertNotIn(CODE, self.item()["body"])
        self.assertEqual(self.item()["outbound_id"], "outbound-1")
        self.paperclip.create.assert_called_once()
        self.mailbox.send.assert_called_once_with("draft-1", self.item()["reference"] + "-reply")
        self.store.update("inbound-1", "test clock", retry_at=0)
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "delivered")

    def test_pause_blocks_assignment_and_send(self):
        self.worker.discover()
        self.worker.advance()
        self.paperclip.create.assert_not_called()
        self.store.setting("paused", "0")
        self.worker.advance()
        self.store.setting("paused", "1")
        self.worker.advance()
        self.mailbox.send.assert_not_called()

    def test_waits_for_active_ceo(self):
        self.seed()
        self.paperclip.ceo_running.return_value = True
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "queued")
        self.paperclip.create.assert_not_called()

    def test_dry_run_keeps_reply_in_sqlite(self):
        self.worker = self.new_worker(auto_reply=False)
        self.seed()
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "ready")
        self.mailbox.create_draft.assert_not_called()

    def test_forged_from_and_mismatched_reply_to_hold(self):
        for values in ({"text": "forged"}, {"reply_to": ["other@example.test"]}):
            item = intake(dict(self.message, **values), "thread-1", FOUNDER, CODE, START)
            self.assertEqual(item["phase"], "hold")
            self.assertEqual(item["body"], "")
        self.assertIsNone(intake(dict(self.message, **{"from": "other@example.test"}),
                                 "thread-1", FOUNDER, CODE, START))

    def test_missing_author_or_reassigned_issue_holds(self):
        self.seed()
        self.paperclip.comments.return_value = [{"authorAgentId": "other", "body": REPLY}]
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "hold")
        self.mailbox.send.assert_not_called()

    def test_reassignment_after_draft_blocks_send(self):
        self.seed()
        self.worker.advance()
        self.paperclip.issue.return_value["assigneeUserId"] = "owner"
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "hold")
        self.mailbox.send.assert_not_called()

    def test_unexpected_draft_fields_block_submission(self):
        self.seed()
        self.worker.advance()
        self.mailbox.draft.return_value["cc"] = ["other@example.test"]
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "hold")
        self.mailbox.send.assert_not_called()

    def test_ambiguous_issue_create_is_reconciled(self):
        self.seed()
        self.paperclip.create.side_effect = ApiError("Paperclip", 0)
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "creating")
        self.store.update("inbound-1", "test clock", retry_at=0)
        self.paperclip.find.return_value = [{"id": "issue-1"}]
        self.new_worker().advance()
        self.paperclip.create.assert_called_once()
        self.assertEqual(self.item()["issue_id"], "issue-1")

    def test_ambiguous_send_uses_same_key(self):
        self.seed()
        self.worker.advance()
        self.mailbox.send.side_effect = [ApiError("Resend", 0), {"id": "outbound-1"}]
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "sending")
        self.store.update("inbound-1", "test clock", retry_at=0)
        self.new_worker().advance()
        self.assertEqual(self.item()["phase"], "submitted")
        self.assertEqual(*self.mailbox.send.call_args_list)

    def test_old_send_attempt_stops_for_reconciliation(self):
        self.seed()
        self.worker.advance()
        self.store.update("inbound-1", "test clock", phase="sending", send_started=time.time() - 86400)
        self.worker.advance()
        self.assertEqual(self.item()["phase"], "hold")
        self.mailbox.send.assert_not_called()

    def test_backup_preserves_queue_and_audit(self):
        self.seed()
        self.worker.advance()
        target = Path(self.temp.name) / "snapshot.sqlite"
        self.store.snapshot(target)
        with sqlite3.connect(target) as snapshot:
            self.assertEqual(snapshot.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(snapshot.execute("SELECT issue_id FROM requests").fetchone(), ("issue-1",))
            self.assertGreater(snapshot.execute("SELECT count(*) FROM events").fetchone()[0], 2)
