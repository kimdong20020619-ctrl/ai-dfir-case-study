# -*- coding: utf-8 -*-
"""파서·특징·규칙 베이스라인 테스트 — 특징은 일반 행동만 보고, 시나리오 문자열 판정은 베이스라인에만 있는지."""
import shutil
import tempfile
import unittest
from pathlib import Path

from common.csvio import write_csv
from common.paths import ROOT
from detect import baseline, features
from detect.parse import parse_auth_line

AUTH_LINES = [
    "Nov  2 08:41:07 vpn01 vpnd[812]: AUTH OK user=kim.minsu src=198.51.100.23 assigned=10.10.200.14",
    "Nov  2 09:00:00 fs01 sshd[100]: Accepted password for kim.minsu from 10.10.1.20 port 50000 ssh2",
    "Nov  2 09:30:00 fs01 sshd[101]: Accepted password for kim.minsu from 10.10.1.99 port 50001 ssh2",
    "Nov  8 03:00:00 vpn01 vpnd[812]: AUTH FAIL user=lee.jiwon src=203.0.113.9",
    "Nov  8 03:00:00 vpn01 vpnd[812]: AUTH FAIL user=lee.jiwon src=203.0.113.9",
    "Nov  8 03:00:40 vpn01 vpnd[812]: AUTH OK user=lee.jiwon src=203.0.113.9 assigned=10.10.200.11",
    "Nov  8 03:10:00 fs01 sudo: lee.jiwon : TTY=pts/1 ; PWD=/home/lee.jiwon ; USER=root ; COMMAND=/usr/bin/vi /home/x/.ssh/authorized_keys",
    "Nov  8 03:20:00 fs01 sshd[300]: Accepted publickey for park.sysadm from 10.10.200.11 port 50002 ssh2",
]
FILE_COLS = ["path", "size", "ext", "entropy", "mode", "owner", "mtime"]
MAIL_COLS = ["msg_id", "date", "from", "to", "subject", "has_link", "link_domain", "recipients"]


def _file(path, ext="", mtime="2026-11-03T10:00:00", owner="root"):
    return {"path": path, "size": "100", "ext": ext, "entropy": "5.000", "mode": "0644", "owner": owner, "mtime": mtime}


class FeaturesTest(unittest.TestCase):
    def setUp(self):
        self.events = [parse_auth_line(i, l) for i, l in enumerate(AUTH_LINES, 1)]
        self.names = features.AUTH_FEATURES

    def col(self, row, name):
        return row[self.names.index(name)]

    def test_parse_vpn_ok(self):
        e = self.events[0]
        self.assertEqual((e.kind, e.user, e.src_ip, e.host, e.ts.year), ("vpn_ok", "kim.minsu", "198.51.100.23", "vpn01", 2026))

    def test_parse_ssh_publickey(self):
        e = self.events[7]
        self.assertEqual((e.kind, e.method, e.user, e.src_ip), ("ssh_ok", "publickey", "park.sysadm", "10.10.200.11"))

    def test_parse_unknown_is_other(self):
        self.assertEqual(parse_auth_line(1, "garbage line").kind, "other")

    def test_fails_same_src_counted(self):
        keys, m = features.auth_matrix(self.events)
        self.assertEqual(self.col(m[keys.index("6")], "fails_same_src_10m"), 2)

    def test_new_src_for_user(self):
        keys, m = features.auth_matrix(self.events)
        self.assertEqual(self.col(m[keys.index("2")], "is_new_src_for_user"), 1)
        self.assertEqual(self.col(m[keys.index("3")], "is_new_src_for_user"), 1)
        again = self.events + [parse_auth_line(9, AUTH_LINES[1])]
        keys, m = features.auth_matrix(again)
        self.assertEqual(self.col(m[keys.index("9")], "is_new_src_for_user"), 0)

    def test_no_scenario_specific_feature(self):
        src = (ROOT / "detect" / "features.py").read_text(encoding="utf-8")
        for word in (".ssh", "/dev/shm", "/tmp", "cron", "긴급"):
            self.assertNotIn(word, src)

    def test_baseline_rules(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            d = tmp / "data"
            d.mkdir()
            (d / "auth.log").write_text("\n".join(AUTH_LINES) + "\n", encoding="utf-8")
            (d / "web_access.log").write_text("", encoding="utf-8")
            write_csv(d / "file_inventory.csv", [
                _file("/dev/shm/.idx.tgz.b64", "b64"), _file("/etc/cron.d/check", mtime="2026-11-08T03:30:00"),
                _file("/srv/share/a.hwp", "hwp"), _file("/srv/backup/w.tar.gz", "tar.gz")], FILE_COLS)
            write_csv(d / "mail_headers.csv", [
                {"msg_id": "<1@evil.test>", "date": "2026-11-06 09:00:00", "from": "help@evil.test", "to": "a@hanbit-data.test",
                 "subject": "[긴급] 비밀번호", "has_link": "1", "link_domain": "evil.test", "recipients": "1"},
                {"msg_id": "<2@hanbit-data.test>", "date": "2026-11-06 10:00:00", "from": "b@hanbit-data.test",
                 "to": "a@hanbit-data.test", "subject": "[긴급] 회의", "has_link": "0", "link_domain": "", "recipients": "1"}],
                MAIL_COLS)
            got = baseline.flag_all(root=tmp)
            for key in ("auth:6", "auth:7", "file:/dev/shm/.idx.tgz.b64", "file:/etc/cron.d/check",
                        "file:/srv/backup/w.tar.gz", "mail:<1@evil.test>"):
                self.assertIn(key, got)
            for key in ("auth:2", "file:/srv/share/a.hwp", "mail:<2@hanbit-data.test>"):
                self.assertNotIn(key, got)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
