# -*- coding: utf-8 -*-
"""IsolationForest 1차 선별 — 소스별 이상 점수를 매기고 상위 N개만 사람 검증 목록에 올린다 (python -m detect.score).
점수는 한 번만 계산한다. 기준선(몇 %를 의심으로 볼지)은 평가 단계에서 자른다."""
import sys
from pathlib import Path

from sklearn.ensemble import IsolationForest

from common.csvio import write_csv
from common.paths import resolve
from detect import features
from detect.parse import load_auth, load_files, load_mail, load_web
from generator.config import SEED

TOP_N = {"auth": 15, "file": 10, "web": 8, "mail": 7}
DATA_FILES = ("auth.log", "web_access.log", "file_inventory.csv", "mail_headers.csv")


def score_matrix(rows: list[list[float]]) -> list[float]:
    """이상 점수(클수록 이상). sklearn은 정상일수록 큰 값을 주므로 부호를 뒤집는다."""
    model = IsolationForest(n_estimators=200, random_state=SEED)
    model.fit(rows)
    return [float(-s) for s in model.score_samples(rows)]


def _rank(keys, rows, raws) -> list[tuple[str, float, str]]:
    """점수 내림차순, 동점은 키 순서로 — 실행할 때마다 같은 순서가 나오게."""
    scores = score_matrix(rows)
    items = [(k, round(s, 6), raws[k]) for k, s in zip(keys, scores)]
    return sorted(items, key=lambda x: (-x[1], x[0]))


def score_all(root: Path | None = None) -> dict[str, list[tuple[str, float, str]]]:
    """소스별 (record_key, 이상 점수, 원본 요약) 목록."""
    data = resolve(root).data
    out = {}
    auth = load_auth(data / "auth.log")
    out["auth"] = _rank(*features.auth_matrix(auth), {str(e.line_no): e.raw for e in auth})
    files = load_files(data / "file_inventory.csv")
    out["file"] = _rank(*features.file_matrix(files),
                        {r["path"]: f"{r['path']} size={r['size']} entropy={r['entropy']} owner={r['owner']} mtime={r['mtime']}" for r in files})
    web = load_web(data / "web_access.log")
    out["web"] = _rank(*features.web_matrix(web), {str(e.line_no): e.raw for e in web})
    mail = load_mail(data / "mail_headers.csv")
    out["mail"] = _rank(*features.mail_matrix(mail),
                        {m["msg_id"]: f"{m['date']} from={m['from']} to={m['to']} subject={m['subject']} link={m['link_domain']}" for m in mail})
    return out


def main(root: Path | None = None) -> int:
    """candidates.csv(전체 점수)는 매번 새로 쓰고, verdicts.csv(사람 판정)는 없을 때만 만든다."""
    p = resolve(root)
    if not all((p.data / n).is_file() for n in DATA_FILES):
        print("데이터가 없습니다. 먼저 python -m generator.build 를 실행하세요.")
        return 2
    scores = score_all(root)
    write_csv(p.review / "candidates.csv",
              [{"source": s, "record_key": k, "score": f"{v:.6f}", "raw": raw} for s, items in scores.items() for k, v, raw in items],
              ["source", "record_key", "score", "raw"])
    verdicts = p.review / "verdicts.csv"
    if verdicts.exists():
        print(f"기존 판정 보존: {verdicts}")
    else:
        rows = [{"source": s, "record_key": k, "score": f"{v:.6f}", "raw": raw, "판정": "", "근거": ""}
                for s in TOP_N for k, v, raw in scores[s][:TOP_N[s]]]
        write_csv(verdicts, rows, ["source", "record_key", "score", "raw", "판정", "근거"])
        print(f"검증 목록 생성: {verdicts} ({len(rows)}건)")
    for s, items in scores.items():
        print(f"{s}: {len(items)}건 채점, 상위 {TOP_N[s]}건 검증 대상")
    return 0


if __name__ == "__main__":
    sys.exit(main())
