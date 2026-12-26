"""Tests for topic batch engine."""
import unittest
from datetime import datetime, timezone, timedelta

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from media_studio.db import Base, new_id
from media_studio.topics import (
    TopicBatch,
    TopicSuggestion,
    TopicStatus,
    create_batch,
    submit_custom_topic,
    approve_topic,
    reject_topic,
    get_batch_topics,
    expire_stale_batches,
)


def _make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


SAMPLE_SUGGESTIONS = [
    {"title": "AI Testing in 2027", "description": "Compare tools", "editorial_score": 85},
    {"title": "Cloud Cost Optimization", "description": "Save money", "editorial_score": 72},
    {"title": "Python 3.15 Deep Dive", "description": "New features", "editorial_score": 90},
    {"title": "GPU Programming Intro", "description": "CUDA basics", "editorial_score": 65},
    {"title": "Open Source AI Models", "description": "Free options", "editorial_score": 78},
]


class TestCreateBatch(unittest.TestCase):
    def test_create(self):
        s = _make_session()
        batch = create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS)
        s.commit()
        self.assertIsNotNone(batch.id)
        self.assertEqual(batch.batch_date, "2026-12-26")
        self.assertEqual(batch.status, "PENDING")

    def test_idempotent(self):
        s = _make_session()
        b1 = create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS)
        b2 = create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS)
        self.assertEqual(b1.id, b2.id)

    def test_different_dates(self):
        s = _make_session()
        b1 = create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS)
        b2 = create_batch(s, "t1", "ch1", "2026-12-27", SAMPLE_SUGGESTIONS)
        self.assertNotEqual(b1.id, b2.id)

    def test_max_5_suggestions(self):
        s = _make_session()
        big = SAMPLE_SUGGESTIONS * 3
        batch = create_batch(s, "t1", "ch1", "2026-12-26", big)
        s.flush()
        topics = get_batch_topics(s, batch.id, "t1")
        self.assertEqual(len(topics), 5)

    def test_expiry_set(self):
        s = _make_session()
        batch = create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS, expiry_hours=24)
        self.assertIsNotNone(batch.expires_at)
        self.assertGreater(batch.expires_at, datetime.now(timezone.utc))


class TestTopicOperations(unittest.TestCase):
    def setUp(self):
        self.s = _make_session()
        self.batch = create_batch(self.s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS)
        self.s.flush()
        self.topics = get_batch_topics(self.s, self.batch.id, "t1")

    def test_topics_sorted_by_score(self):
        scores = [t.editorial_score for t in self.topics]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_approve(self):
        topic = self.topics[0]
        result = approve_topic(self.s, topic.id, "t1")
        self.assertIsNotNone(result)
        self.assertEqual(result.status, "APPROVED")

    def test_reject(self):
        topic = self.topics[0]
        result = reject_topic(self.s, topic.id, "t1")
        self.assertIsNotNone(result)
        self.assertEqual(result.status, "REJECTED")

    def test_approve_wrong_tenant(self):
        topic = self.topics[0]
        result = approve_topic(self.s, topic.id, "wrong-tenant")
        self.assertIsNone(result)

    def test_approve_nonexistent(self):
        result = approve_topic(self.s, "fake-id", "t1")
        self.assertIsNone(result)


class TestCustomTopic(unittest.TestCase):
    def test_submit(self):
        s = _make_session()
        batch = create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS)
        s.flush()
        custom = submit_custom_topic(s, batch.id, "t1", "My Custom Topic", "Owner's idea")
        s.flush()
        self.assertTrue(custom.is_custom)
        self.assertEqual(custom.status, "CUSTOM")
        self.assertEqual(custom.editorial_score, 0)

    def test_custom_in_batch_list(self):
        s = _make_session()
        batch = create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS)
        s.flush()
        submit_custom_topic(s, batch.id, "t1", "Custom")
        s.flush()
        topics = get_batch_topics(s, batch.id, "t1")
        self.assertEqual(len(topics), 6)


class TestExpiry(unittest.TestCase):
    def test_expire_stale(self):
        s = _make_session()
        batch = create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS, expiry_hours=0)
        s.flush()
        import time
        time.sleep(0.01)
        count = expire_stale_batches(s)
        self.assertEqual(count, 1)
        self.assertEqual(batch.status, "EXPIRED")

    def test_approve_expired_fails(self):
        s = _make_session()
        batch = create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS, expiry_hours=0)
        s.flush()
        import time
        time.sleep(0.01)
        topics = get_batch_topics(s, batch.id, "t1")
        result = approve_topic(s, topics[0].id, "t1")
        self.assertIsNone(result)

    def test_non_expired_not_affected(self):
        s = _make_session()
        create_batch(s, "t1", "ch1", "2026-12-26", SAMPLE_SUGGESTIONS, expiry_hours=48)
        s.flush()
        count = expire_stale_batches(s)
        self.assertEqual(count, 0)


class TestTopicStatus(unittest.TestCase):
    def test_all_statuses(self):
        self.assertEqual(len(TopicStatus), 5)

    def test_values(self):
        self.assertEqual(TopicStatus.PENDING.value, "PENDING")
        self.assertEqual(TopicStatus.CUSTOM.value, "CUSTOM")


if __name__ == "__main__":
    unittest.main()
