# -*- coding: utf-8 -*-
"""무결성 해시 테스트 — 원본이 1바이트만 바뀌어도 어느 파일인지 잡아내는지."""
import shutil
import tempfile
import unittest
from pathlib import Path

from common.csvio import read_csv
from tools.evidence import record, verify


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data = self.tmp / "data"
        self.data.mkdir()
        (self.data / "auth.log").write_bytes(b"line1\nline2\n")
        (self.data / "web_access.log").write_bytes(b"GET /\n")
        (self.data / "ground_truth.csv").write_bytes(b"source,record_key\n")
        self.manifest = self.tmp / "evidence" / "hashes.csv"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_verify_clean(self):
        record(self.data, self.manifest, "분석 전")
        self.assertEqual(verify(self.data, self.manifest), [])

    def test_verify_names_changed_file(self):
        record(self.data, self.manifest, "분석 전")
        (self.data / "auth.log").write_bytes(b"line1\nline3\n")
        self.assertEqual(verify(self.data, self.manifest), ["auth.log"])

    def test_record_appends(self):
        record(self.data, self.manifest, "분석 전")
        n = len(read_csv(self.manifest))
        record(self.data, self.manifest, "분석 후")
        self.assertEqual(len(read_csv(self.manifest)), 2 * n)

    def test_ground_truth_excluded(self):
        record(self.data, self.manifest, "분석 전")
        self.assertNotIn("ground_truth.csv", {r["file"] for r in read_csv(self.manifest)})


if __name__ == "__main__":
    unittest.main()
