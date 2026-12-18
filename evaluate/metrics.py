# -*- coding: utf-8 -*-
"""정밀도·재현율·F1 — 분모가 0이면 0.0으로 둬 예외 없이 표를 만든다."""


def prf(predicted: set[str], truth: set[str]) -> tuple[float, float, float]:
    """정밀도 = 맞힌 수/고른 수, 재현율 = 맞힌 수/정답 수, F1 = 둘의 조화평균."""
    tp = len(predicted & truth)
    p = tp / len(predicted) if predicted else 0.0
    r = tp / len(truth) if truth else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f
