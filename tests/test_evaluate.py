# -*- coding: utf-8 -*-
"""평가 테스트 — 지표 계산, 판정 칸 검사, 빈칸이면 정답을 열지 않는지, 사람 추가 발견이 재현율에 반영되는지."""
import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from common.csvio import read_csv, write_csv
from detect import score
from evaluate import run
from evaluate.metrics import prf
from generator.build import build

COLS = ["source", "record_key", "score", "raw", "판정", "근거"]


class EvaluateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        build(root=self.tmp)
        with redirect_stdout(io.StringIO()):
            score.main(root=self.tmp)
        self.vpath = self.tmp / "review" / "verdicts.csv"
        self.metrics = self.tmp / "report" / "metrics.md"
        self.truth = {f"{t['source']}:{t['record_key']}" for t in read_csv(self.tmp / "data" / "ground_truth.csv") if t["attack"] == "1"}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _fill(self, judge):
        rows = read_csv(self.vpath)
        for r in rows:
            r["판정"] = judge(r)
        return rows

    def _run(self, **kw):
        with redirect_stdout(io.StringIO()) as buf:
            code = run.main(root=self.tmp, **kw)
        return code, buf.getvalue()

    def test_prf_known_values(self):
        p, r, f = prf({"a", "b", "c", "d"}, {"a", "b", "e"})
        self.assertAlmostEqual(p, 0.5)
        self.assertAlmostEqual(r, 2 / 3)
        self.assertAlmostEqual(f, 4 / 7)

    def test_prf_empty_prediction(self):
        self.assertEqual(prf(set(), {"a"}), (0.0, 0.0, 0.0))

    def test_rejects_unknown_verdict(self):
        with self.assertRaises(ValueError) as cm:
            run.check_verdicts([{"판정": "확정"}, {"판정": "확정함"}])
        self.assertIn("3행", str(cm.exception))

    def test_blocks_until_all_judged(self):
        code, out = self._run()
        self.assertEqual(code, 3)
        self.assertIn("남았습니다", out)
        self.assertFalse(self.metrics.exists())

    def test_force_allows_blanks(self):
        code, _ = self._run(force=True)
        self.assertEqual(code, 0)
        self.assertTrue(self.metrics.exists())

    def test_reads_cp949_verdicts(self):
        rows = self._fill(lambda r: "오탐")
        write_csv(self.vpath, rows, COLS)
        self.vpath.write_bytes(self.vpath.read_text(encoding="utf-8").encode("cp949"))
        code, _ = self._run()
        self.assertEqual(code, 0)

    def test_added_findings_raise_recall(self):
        rows = self._fill(lambda r: "확정" if f"{r['source']}:{r['record_key']}" in self.truth else "오탐")
        listed = {f"{r['source']}:{r['record_key']}" for r in rows}
        missed = sorted(self.truth - listed)
        self.assertTrue(missed, "AI가 놓친 공격 흔적이 최소 1건은 있어야 한다(숨긴 흔적 설계)")
        src, key = missed[0].split(":", 1)
        rows.append({"source": src, "record_key": key, "score": "", "raw": "", "판정": "추가 발견", "근거": "연쇄 추적"})
        res = run.compute(rows, self.tmp)
        self.assertGreater(res["AI+사람"]["합계"][1], res["AI 상위 N"]["합계"][1])

    def test_metrics_md_deterministic(self):
        write_csv(self.vpath, self._fill(lambda r: "보류"), COLS)
        self._run()
        first = self.metrics.read_bytes()
        self._run()
        self.assertEqual(self.metrics.read_bytes(), first)
        self.assertIn("보류", first.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
