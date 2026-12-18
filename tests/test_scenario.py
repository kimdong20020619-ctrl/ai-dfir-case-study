# -*- coding: utf-8 -*-
"""공격 시나리오·정답 라벨 테스트 — 정답이 실제 데이터를 정확히 가리키는지, 재현되는지, 금지 문자열이 없는지."""
import hashlib
import re
import shutil
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from common.csvio import read_csv
from common.paths import ROOT
from generator import config
from generator.build import build

DATA_FILES = ("auth.log", "web_access.log", "file_inventory.csv", "mail_headers.csv", "ground_truth.csv")
IP_RE = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
FORBIDDEN = ["robbco", "robb house", "j.morgan", "r.house", "invoice_q1", "core_dump_2025", "sysmon",
             "boot_monitor", "retros", "mfboot", "/bin/bash -i", "/bin/sh -i", "nc -e", "ncat ",
             "/dev/tcp/", "base64 -d", "curl ", "wget ", "powershell -enc"]


class ScenarioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        build(root=cls.tmp)
        cls.data = cls.tmp / "data"
        cls.auth = (cls.data / "auth.log").read_text(encoding="utf-8").splitlines()
        cls.web = (cls.data / "web_access.log").read_text(encoding="utf-8").splitlines()
        cls.files = read_csv(cls.data / "file_inventory.csv")
        cls.mail = read_csv(cls.data / "mail_headers.csv")
        cls.truth = read_csv(cls.data / "ground_truth.csv")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_truth_keys_exist_in_data(self):
        paths = {r["path"] for r in self.files}
        ids = {r["msg_id"] for r in self.mail}
        for t in self.truth:
            k = t["record_key"]
            if t["source"] == "auth":
                self.assertTrue(1 <= int(k) <= len(self.auth), t)
            elif t["source"] == "web":
                self.assertTrue(1 <= int(k) <= len(self.web), t)
            elif t["source"] == "file":
                self.assertIn(k, paths)
            else:
                self.assertEqual(t["source"], "mail")
                self.assertIn(k, ids)

    def test_stages_complete(self):
        stages = Counter(t["stage"] for t in self.truth)
        for s in ("1-phishing", "2-initial-access", "3-privesc", "4-persistence", "5-staging",
                  "hidden-sudo", "hidden-collect", "decoy-night-worker", "decoy-backup", "decoy-new-hire", "decoy-patch"):
            self.assertGreaterEqual(stages[s], 1, s)
        for t in self.truth:
            self.assertEqual(t["attack"], "0" if t["stage"].startswith("decoy") else "1", t)

    def test_duplicate_lines_both_labeled(self):
        labeled = {int(t["record_key"]) for t in self.truth if t["source"] == "auth"}
        where = defaultdict(list)
        for i, line in enumerate(self.auth, 1):
            where[line].append(i)
        dup = {self.auth[i - 1] for i in labeled if len(where[self.auth[i - 1]]) >= 2}
        self.assertTrue(dup, "같은 문자열이 두 번 나오는 공격 줄이 있어야 한다")
        for line in dup:
            self.assertTrue(set(where[line]) <= labeled, line)

    def test_deterministic_bytes(self):
        other = Path(tempfile.mkdtemp())
        try:
            build(root=other)
            for name in DATA_FILES:
                a = hashlib.sha256((self.data / name).read_bytes()).hexdigest()
                b = hashlib.sha256((other / "data" / name).read_bytes()).hexdigest()
                self.assertEqual(a, b, name)
        finally:
            shutil.rmtree(other, ignore_errors=True)

    def test_totals_in_spec(self):
        self.assertTrue(4000 <= len(self.auth) <= 6000, len(self.auth))
        self.assertTrue(15000 <= len(self.web) <= 20000, len(self.web))
        self.assertTrue(2000 <= len(self.files) <= 3000, len(self.files))
        self.assertTrue(300 <= len(self.mail) <= 500, len(self.mail))
        self.assertTrue(15 <= len(self.truth) <= 30, len(self.truth))

    def test_ip_and_domain_rules_final(self):
        allowed = ("10.10.",) + config.EXTERNAL_NETS
        for name in DATA_FILES:
            for ip in IP_RE.findall((self.data / name).read_text(encoding="utf-8")):
                self.assertTrue(ip.startswith(allowed), f"{name}: {ip}")
        for r in self.mail:
            self.assertTrue(r["from"].endswith(".test") and r["to"].endswith(".test"), r)
            self.assertTrue(r["link_domain"] == "" or r["link_domain"].endswith(".test"), r)

    def test_no_forbidden_strings(self):
        targets = [self.data / n for n in DATA_FILES] + sorted((ROOT / "generator").glob("*.py"))
        for p in targets:
            text = p.read_text(encoding="utf-8").lower()
            for word in FORBIDDEN:
                self.assertNotIn(word, text, f"{p.name}: {word}")


if __name__ == "__main__":
    unittest.main()
