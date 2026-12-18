# -*- coding: utf-8 -*-
"""평가 — 사람 판정이 끝난 뒤에만 정답을 열어 규칙 / AI 상위 N / AI+사람을 소스별로 비교한다 (python -m evaluate.run [--force])."""
import math
import sys
from pathlib import Path

from common.csvio import read_csv
from common.paths import resolve
from detect import baseline
from detect.score import TOP_N, score_all
from evaluate.metrics import prf

ALLOWED = ("확정", "오탐", "보류", "추가 발견")
SOURCES = ("auth", "file", "web", "mail")
METHODS = ("규칙", "AI 상위 N", "AI+사람")
RATIOS = (0.005, 0.01, 0.02, 0.05)


def check_verdicts(rows: list[dict]) -> tuple[list[dict], int]:
    """판정 칸 검사. 오타는 행 번호(헤더 다음이 2행)와 함께 멈추고, 빈칸 수를 돌려준다."""
    blanks = 0
    for i, r in enumerate(rows, 2):
        v = (r.get("판정") or "").strip()
        if not v:
            blanks += 1
        elif v not in ALLOWED:
            raise ValueError(f"verdicts.csv {i}행: 알 수 없는 판정 '{v}' (확정/오탐/보류/추가 발견 중 하나)")
    return rows, blanks


def _key(r: dict) -> str:
    return f"{r['source']}:{r['record_key']}"


def _by_source(keys: set[str], source: str) -> set[str]:
    return {k for k in keys if k.startswith(source + ":")}


def compute(rows: list[dict], root: Path | None = None) -> dict:
    """세 방식 × 소스별(+합계) (P, R, F1)와 목록용 재료를 돌려준다. 정답은 여기서 처음 연다."""
    truth_rows = read_csv(resolve(root).data / "ground_truth.csv")
    truth = {_key(t) for t in truth_rows if t["attack"] == "1"}
    stage = {_key(t): t["stage"] for t in truth_rows}
    scores = score_all(root)
    ai = {f"{s}:{k}" for s in SOURCES for k, _, _ in scores[s][:TOP_N[s]]}
    human = {_key(r) for r in rows if (r.get("판정") or "").strip() in ("확정", "추가 발견")}
    preds = {"규칙": baseline.flag_all(root), "AI 상위 N": ai, "AI+사람": human}
    res: dict = {}
    for m, pred in preds.items():
        res[m] = {s: prf(_by_source(pred, s), _by_source(truth, s)) for s in SOURCES}
        res[m]["합계"] = prf(pred, truth)
    res["_"] = {"truth": truth, "stage": stage, "ai": ai, "scores": scores, "preds": preds}
    return res


def _fmt(p_r_f: tuple, has_truth: bool, has_pred: bool) -> str:
    p, r, f = p_r_f
    if not has_truth:
        return f"{p:.2f} / 해당 없음" if has_pred else "해당 없음"
    return f"{p:.2f} / {r:.2f} / {f:.2f}"


def _markdown(res: dict, rows: list[dict]) -> str:
    """report/metrics.md 본문. 시각 같은 변하는 값은 넣지 않는다(같은 입력 → 같은 파일)."""
    x = res["_"]
    truth, stage, ai, scores, preds = x["truth"], x["stage"], x["ai"], x["scores"], x["preds"]
    lines = ["# 평가 결과", "", "> 칸 = 정밀도 / 재현율 / F1. 정답이 없는 소스는 재현율을 '해당 없음'으로 표시한다.", "",
             "| 방식 | " + " | ".join(SOURCES) + " | 합계 |", "|---|" + "---|" * (len(SOURCES) + 1)]
    for m in METHODS:
        cells = [_fmt(res[m][s], bool(_by_source(truth, s)), bool(_by_source(preds[m], s))) for s in SOURCES]
        cells.append(_fmt(res[m]["합계"], bool(truth), bool(preds[m])))
        lines.append(f"| {m} | " + " | ".join(cells) + " |")
    held = sum(1 for r in rows if (r.get("판정") or "").strip() == "보류")
    lines += ["", f"- 정답(공격 흔적) {len(truth)}건 · 보류 {held}건 (보류는 확정으로 세지 않음)", "",
              "## AI 오탐 (상위 N 중 공격 아님)", ""]
    lines += [f"- `{k}`" + (f" — 함정: {stage[k]}" if k in stage else "") for k in sorted(ai - truth)] or ["- 없음"]
    lines += ["", "## AI 미탐 (공격인데 상위 N에 없음)", ""]
    lines += [f"- `{k}` — {stage[k]}" + (" (숨긴 흔적)" if stage[k].startswith("hidden") else "") for k in sorted(truth - ai)] or ["- 없음"]
    lines += ["", "## 사람이 추가로 찾은 것", ""]
    added = sorted(_key(r) for r in rows if (r.get("판정") or "").strip() == "추가 발견")
    lines += [f"- `{k}` — " + ("정답" if k in truth else "정답 아님") for k in added] or ["- 없음"]
    lines += ["", "## 기준선별 AI 성능 (점수는 그대로, 소스별 상위 비율만 바꿈)", "",
              "| 상위 비율 | 고른 건수 | 정밀도 | 재현율 |", "|---|---|---|---|"]
    for ratio in RATIOS:
        pick = {f"{s}:{k}" for s in SOURCES for k, _, _ in scores[s][:max(1, math.ceil(len(scores[s]) * ratio))]}
        p, r, _ = prf(pick, truth)
        lines.append(f"| {ratio * 100:g}% | {len(pick)} | {p:.2f} | {r:.2f} |")
    return "\n".join(lines) + "\n"


def main(force: bool = False, root: Path | None = None) -> int:
    p = resolve(root)
    vpath = p.review / "verdicts.csv"
    if not vpath.exists():
        print("review/verdicts.csv 가 없습니다. 먼저 python -m detect.score 를 실행하세요.")
        return 2
    try:
        rows, blanks = check_verdicts(read_csv(vpath))
    except ValueError as e:
        print(e)
        return 1
    if blanks and not force:
        print(f"판정이 {blanks}건 남았습니다. 모두 채운 뒤 다시 실행하세요 (빈칸 그대로 보려면 --force). 정답은 열지 않았습니다.")
        return 3
    out = p.report / "metrics.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(_markdown(compute(rows, root), rows))
    print(f"평가 결과: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(force="--force" in sys.argv[1:]))
