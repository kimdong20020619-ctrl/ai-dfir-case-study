# -*- coding: utf-8 -*-
"""원본 로그 SHA-256 기록·검증 — 분석 중 원본이 바뀌지 않았음을 보이는 무결성 검증 절차를 모사한다.
사용: python -m tools.evidence record "<메모>" | python -m tools.evidence verify"""
import csv
import hashlib
import sys
from datetime import datetime
from pathlib import Path

from common.csvio import read_csv
from common.paths import resolve

COLS = ["file", "sha256", "bytes", "recorded_at", "note"]
EXCLUDE = {"ground_truth.csv"}  # 정답은 증거가 아니라 채점용이라 뺀다


def _sha256(path: Path) -> str:
    """1MB씩 읽어 큰 파일도 메모리를 적게 쓴다."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _targets(data_dir: Path) -> list[Path]:
    return sorted(p for p in Path(data_dir).iterdir() if p.is_file() and p.name not in EXCLUDE)


def record(data_dir: Path, out: Path, note: str) -> None:
    """현재 해시를 out 끝에 덧붙인다(분석 전·후 기록을 모두 남기려고 덮어쓰지 않는다)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    new = not out.exists()
    now = datetime.now().isoformat(timespec="seconds")
    with out.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        if new:
            w.writeheader()
        for p in _targets(data_dir):
            w.writerow({"file": p.name, "sha256": _sha256(p), "bytes": p.stat().st_size, "recorded_at": now, "note": note})


def verify(data_dir: Path, manifest: Path) -> list[str]:
    """가장 최근 기록과 해시가 다르거나 없어진 파일 이름을 정렬해 돌려준다."""
    latest = {r["file"]: r["sha256"] for r in read_csv(manifest)}  # 뒤 행이 앞 행을 덮어 최신만 남는다
    data_dir = Path(data_dir)
    changed = [name for name, digest in latest.items()
               if not (data_dir / name).is_file() or _sha256(data_dir / name) != digest]
    return sorted(changed)


def main(argv: list[str]) -> int:
    p = resolve(None)
    manifest = p.evidence / "hashes.csv"
    if argv[:1] == ["record"] and len(argv) == 2:
        record(p.data, manifest, argv[1])
        print(f"기록함: {manifest}")
        return 0
    if argv == ["verify"]:
        changed = verify(p.data, manifest)
        for name in changed:
            print(f"변경됨: {name}")
        print("변경 없음" if not changed else f"{len(changed)}개 파일이 바뀌었습니다")
        return 1 if changed else 0
    print('사용: python -m tools.evidence record "<메모>" | verify')
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
