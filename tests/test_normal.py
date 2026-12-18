"""정상 데이터 생성기 테스트 — 규모·재현성·예약 대역·업무 시간 패턴이 설계대로인지."""
import random
import re
import unittest
from collections import Counter, defaultdict

from generator import config, normal

IP_RE = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
ALLOWED_IP_PREFIXES = ("10.10.",) + config.EXTERNAL_NETS
SSH_OK_RE = re.compile(r"(\d\d):\d\d:\d\d \S+ sshd\[\d+\]: Accepted \w+ for (\S+) from (\S+)")


def _texts(records, source):
    return [r.text for r in records if r.source == source]


class NormalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = normal.generate(random.Random(config.SEED))

    def test_counts_in_range(self):
        c = Counter(r.source for r in self.records)
        self.assertTrue(4000 <= c["auth"] <= 5900, c["auth"])
        self.assertTrue(15000 <= c["web"] <= 19900, c["web"])
        self.assertTrue(2000 <= c["file"] <= 2950, c["file"])
        self.assertTrue(300 <= c["mail"] <= 480, c["mail"])

    def test_deterministic(self):
        self.assertEqual(normal.generate(random.Random(config.SEED)), self.records)

    def test_ip_and_domain_rules(self):
        for r in self.records:
            blob = r.text if r.text is not None else " ".join(str(v) for v in r.row.values())
            for ip in IP_RE.findall(blob):
                self.assertTrue(ip.startswith(ALLOWED_IP_PREFIXES), f"{ip} in {blob[:80]}")
            if r.source == "mail":
                for key in ("from", "to"):
                    self.assertTrue(r.row[key].endswith(".test"), r.row[key])
                if r.row["link_domain"]:
                    self.assertTrue(r.row["link_domain"].endswith(".test"), r.row["link_domain"])

    def test_office_hours_dominate(self):
        hours = [int(m.group(1)) for t in _texts(self.records, "auth") if (m := SSH_OK_RE.search(t))]
        self.assertGreater(len(hours), 500)
        office = sum(1 for h in hours if 8 <= h <= 19)
        self.assertGreaterEqual(office / len(hours), 0.80)

    def test_users_have_habitual_sources(self):
        by_user = defaultdict(Counter)
        for t in _texts(self.records, "auth"):
            if m := SSH_OK_RE.search(t):
                by_user[m.group(2)][m.group(3)] += 1
        self.assertGreaterEqual(len(by_user), 15)
        for user, srcs in by_user.items():
            top2 = sum(n for _, n in srcs.most_common(2))
            self.assertGreaterEqual(top2 / sum(srcs.values()), 0.70, user)


if __name__ == "__main__":
    unittest.main()
