import os
import tempfile
import unittest
from unittest.mock import patch
try:
    from fastapi.testclient import TestClient
    from media_studio.api import app
    HAS_API=True
except ImportError:
    HAS_API=False

@unittest.skipUnless(HAS_API,"Optional API dependencies not installed")
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=patch.dict(os.environ,{"AMS_DB":self.tmp.name+"/api.sqlite3"})
        self.p.start(); self.addCleanup(self.p.stop)
        self.client=TestClient(app)

    def test_health(self):
        self.assertFalse(self.client.get("/health").json()["release_enabled"])

    def test_mock_end_to_end(self):
        prefix="/api/v1/demo"
        r=self.client.post(prefix+"/topic-batches",json={"local_date":"2026-12-24"}).json()
        path=prefix+"/runs/"+r["id"]
        self.assertEqual(self.client.post(path+"/draft",json={"expected_version":1}).status_code,409)
        r2=self.client.post(path+"/decision",json={"expected_version":r["version"],"proposal_hash":r["proposal_hash"],"action":"approve","custom_subject":"My test subject","target_duration_ms":43000,"preferred_clip_ms":10000})
        self.assertEqual(r2.status_code,200)
        d=self.client.post(path+"/draft",json={"expected_version":r2.json()["version"]})
        self.assertEqual(d.json()["state"],"WAIT_REVIEW")
        self.assertFalse(self.client.get(path+"/release-check").json()["allowed"])

    def test_invalid_unknown_run(self):
        self.assertEqual(self.client.get("/api/v1/demo/runs/missing").status_code,404)
