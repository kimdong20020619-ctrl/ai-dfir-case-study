"""common 모듈 테스트 — 경로가 실행 위치와 무관한지, 사용자가 Excel로 저장한 CSV도 읽히는지."""
import os
import tempfile
import unittest
from pathlib import Path

from common import paths
from common.csvio import read_csv, write_csv


class CommonTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cwd = os.getcwd()

    def tearDown(self):
        os.chdir(self.cwd)

    def test_paths_independent_of_cwd(self):
        os.chdir(self.tmp)
        self.assertTrue((paths.ROOT / "common" / "paths.py").is_file())
        self.assertEqual(paths.resolve(None).data, paths.ROOT / "data")
        self.assertEqual(paths.resolve(self.tmp).review, self.tmp / "review")

    def test_reads_utf8_sig_and_cp949(self):
        p_sig = self.tmp / "sig.csv"
        p_sig.write_bytes("판정\n확정\n".encode("utf-8-sig"))
        p_cp = self.tmp / "cp.csv"
        p_cp.write_bytes("판정\n확정\n".encode("cp949"))
        self.assertEqual(read_csv(p_sig), [{"판정": "확정"}])
        self.assertEqual(read_csv(p_cp), [{"판정": "확정"}])

    def test_write_csv_no_bom(self):
        p = self.tmp / "out.csv"
        write_csv(p, [{"a": "가"}], ["a"])
        self.assertFalse(p.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(read_csv(p), [{"a": "가"}])


if __name__ == "__main__":
    unittest.main()
