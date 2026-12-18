# -*- coding: utf-8 -*-
"""IsolationForest 선별 테스트 — 뚜렷한 이상치를 1위로 올리는지, 검증 목록이 40건인지, 사용자 판정을 덮어쓰지 않는지."""
import io
import random
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from common.csvio import read_csv, write_csv
from detect import score
from generator.build import build


class ScoreTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        build(root=cls.tmp)
        cls.scores = score.score_all(root=cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_obvious_outlier_first(self):
        rng = random.Random(1)
        rows = [[rng.gauss(0, 0.3), rng.gauss(0, 0.3)] for _ in range(50)] + [[10.0, 10.0]]
        s = score.score_matrix(rows)
        self.assertEqual(max(range(len(s)), key=s.__getitem__), 50)

    def test_scores_deterministic(self):
        self.assertEqual(score.score_all(root=self.tmp), self.scores)
        for items in self.scores.values():
            self.assertEqual([x[1] for x in items], sorted((x[1] for x in items), reverse=True))

    def test_verdicts_size_is_top_n(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(score.main(root=self.tmp), 0)
        rows = read_csv(self.tmp / "review" / "verdicts.csv")
        self.assertEqual(len(rows), sum(score.TOP_N.values()))
        self.assertEqual(sum(score.TOP_N.values()), 40)
        self.assertEqual(list(rows[0].keys()), ["source", "record_key", "score", "raw", "판정", "근거"])

    def test_missing_data_message(self):
        empty = Path(tempfile.mkdtemp())
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(score.main(root=empty), 2)
            self.assertIn("python -m generator.build", buf.getvalue())
        finally:
            shutil.rmtree(empty, ignore_errors=True)

    def test_existing_verdicts_preserved(self):
        p = self.tmp / "review" / "verdicts.csv"
        write_csv(p, [{"source": "auth", "record_key": "1", "판정": "확정"}], ["source", "record_key", "판정"])
        before = p.read_bytes()
        with redirect_stdout(io.StringIO()):
            score.main(root=self.tmp)
        self.assertEqual(p.read_bytes(), before)
        p.unlink()


if __name__ == "__main__":
    unittest.main()
