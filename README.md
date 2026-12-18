# AI DFIR 사례 연구 — 가상 공공기관 침해사고

AI 이상 탐지(IsolationForest)가 걸러 낸 결과를 사람이 검증해 사고를 재구성하고, **규칙 탐지 · AI 단독 · AI+사람**을 정답과 소스별로 비교한 분석 사례입니다.

> **작성 중** · 이 레포의 기관·인물·로그는 **전부 가상 데이터**입니다. 합성 로그 기반 방법론 검증 사례이며, 실제 포렌식 아티팩트(메모리·디스크·pcap)는 없습니다.

## 결과

(평가 후 `report/metrics.md`의 합계 표를 붙인다)

## 재현

```
python -m venv .venv && .venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m generator.build      # 합성 데이터 생성 (시드 고정)
.venv\Scripts\python -m detect.score         # AI 1차 선별 → review/verdicts.csv
.venv\Scripts\python -m evaluate.run         # 판정 후 평가 → report/metrics.md
```

테스트: `.venv\Scripts\python -m unittest discover -s tests -t .`

## 구성

| 폴더 | 역할 |
|---|---|
| `generator/` | 정상 로그 + 공격·숨긴 흔적·함정 주입, 정답 라벨 |
| `detect/` | 파서, 일반 행동 특징, IsolationForest, 규칙 베이스라인 |
| `evaluate/` | 판정 검사, 3방식 × 소스별 정밀도·재현율·F1 |
| `tools/` | 무결성 해시, Markdown→PDF — **보고서 제작 보조 도구** |
| `review/` · `report/` · `evidence/` | 사람 판정, 보고서, 해시 기록 |

보고서: [report/report.md](report/report.md) · 기준 대조표: [report/mapping.md](report/mapping.md)
