"""Tests for notification service."""
import unittest

from media_studio.notifications import (
    Notification,
    NotificationPriority,
    NotificationService,
    NotificationType,
)


class TestNotificationService(unittest.TestCase):
    def setUp(self):
        self.svc = NotificationService()

    def test_send(self):
        n = self.svc.send(NotificationType.APPROVAL_NEEDED.value, "Approve topic")
        self.assertEqual(n.type, "APPROVAL_NEEDED")
        self.assertEqual(self.svc.count, 1)

    def test_unread(self):
        self.svc.send(NotificationType.STAGE_COMPLETED.value, "Script done")
        self.svc.send(NotificationType.STAGE_COMPLETED.value, "Media done")
        self.assertEqual(len(self.svc.unread()), 2)

    def test_mark_read(self):
        n = self.svc.send(NotificationType.STAGE_COMPLETED.value, "Done")
        self.svc.mark_read(n.id)
        self.assertEqual(len(self.svc.unread()), 0)

    def test_mark_missing_raises(self):
        with self.assertRaises(KeyError):
            self.svc.mark_read("NOTIF-999999")

    def test_for_run(self):
        self.svc.send(NotificationType.STAGE_COMPLETED.value, "A", run_id="r1")
        self.svc.send(NotificationType.STAGE_COMPLETED.value, "B", run_id="r2")
        self.assertEqual(len(self.svc.for_run("r1")), 1)

    def test_urgent(self):
        self.svc.send(NotificationType.BLOCKER.value, "RAM OOM",
                      priority=NotificationPriority.URGENT.value)
        self.svc.send(NotificationType.STAGE_COMPLETED.value, "Done",
                      priority=NotificationPriority.LOW.value)
        self.assertEqual(len(self.svc.urgent()), 1)

    def test_summary(self):
        self.svc.send(NotificationType.APPROVAL_NEEDED.value, "Approve",
                      priority=NotificationPriority.HIGH.value)
        self.svc.send(NotificationType.STAGE_COMPLETED.value, "Done")
        s = self.svc.summary()
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["unread"], 2)
        self.assertEqual(s["urgent"], 1)

    def test_stallion_notifications(self):
        self.svc.send(NotificationType.APPROVAL_NEEDED.value,
                      "Approve THE LAST STALLION topic",
                      run_id="stallion-1", priority=NotificationPriority.HIGH.value)
        self.svc.send(NotificationType.STAGE_COMPLETED.value,
                      "Research complete", run_id="stallion-1")
        self.svc.send(NotificationType.STAGE_COMPLETED.value,
                      "Script approved", run_id="stallion-1")
        self.svc.send(NotificationType.BLOCKER.value,
                      "FLUX.1 OOM — 32GB RAM needed",
                      run_id="stallion-1", priority=NotificationPriority.URGENT.value)
        trail = self.svc.for_run("stallion-1")
        self.assertEqual(len(trail), 4)
        self.assertEqual(len(self.svc.urgent()), 2)


if __name__ == "__main__":
    unittest.main()
