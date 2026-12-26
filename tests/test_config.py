"""Tests for production configuration."""
import os
import unittest

from media_studio.config import (
    AppConfig,
    BudgetConfig,
    DatabaseConfig,
    MediaConfig,
    ProviderConfig,
)


class TestDatabaseConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = DatabaseConfig()
        self.assertIn("sqlite", cfg.url)
        self.assertEqual(cfg.pool_size, 5)

    def test_from_env(self):
        os.environ["DATABASE_URL"] = "postgresql://localhost/test"
        try:
            cfg = DatabaseConfig.from_env()
            self.assertIn("postgresql", cfg.url)
        finally:
            del os.environ["DATABASE_URL"]


class TestMediaConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = MediaConfig()
        self.assertEqual(cfg.fps, 30)
        self.assertEqual(cfg.max_resolution, "1920x1080")

    def test_ffmpeg_path(self):
        os.environ["FFMPEG_PATH"] = "/usr/bin/ffmpeg"
        try:
            cfg = MediaConfig.from_env()
            self.assertEqual(cfg.ffmpeg_path, "/usr/bin/ffmpeg")
        finally:
            del os.environ["FFMPEG_PATH"]


class TestBudgetConfig(unittest.TestCase):
    def test_free_only_default(self):
        cfg = BudgetConfig()
        self.assertTrue(cfg.is_free_only)
        self.assertEqual(cfg.daily_cap_micro_usd, 0)

    def test_paid_mode(self):
        cfg = BudgetConfig(mode="PAID_APPROVED", daily_cap_micro_usd=100000)
        self.assertFalse(cfg.is_free_only)


class TestProviderConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = ProviderConfig()
        self.assertEqual(cfg.tts_provider, "edge-tts")
        self.assertEqual(cfg.image_provider, "placeholder")
        self.assertFalse(cfg.youtube_enabled)


class TestAppConfig(unittest.TestCase):
    def test_defaults(self):
        cfg = AppConfig()
        self.assertEqual(cfg.host, "127.0.0.1")
        self.assertEqual(cfg.port, 8000)
        self.assertTrue(cfg.budget.is_free_only)

    def test_validate_ok(self):
        cfg = AppConfig()
        self.assertEqual(cfg.validate(), [])

    def test_validate_youtube_free_conflict(self):
        cfg = AppConfig(providers=ProviderConfig(youtube_enabled=True))
        errors = cfg.validate()
        self.assertTrue(any("YouTube" in e for e in errors))

    def test_validate_bad_budget_mode(self):
        cfg = AppConfig(budget=BudgetConfig(mode="UNKNOWN"))
        errors = cfg.validate()
        self.assertTrue(any("budget mode" in e for e in errors))

    def test_frozen(self):
        cfg = AppConfig()
        with self.assertRaises(AttributeError):
            cfg.host = "0.0.0.0"

    def test_from_env(self):
        cfg = AppConfig.from_env()
        self.assertEqual(cfg.host, "127.0.0.1")


if __name__ == "__main__":
    unittest.main()
