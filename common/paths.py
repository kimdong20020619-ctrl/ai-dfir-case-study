"""레포 안 폴더 경로를 한곳에서 정한다 — 어느 폴더에서 실행해도 같은 파일을 읽고 쓰게 하려고."""
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Paths:
    """한 실행에서 쓰는 폴더 묶음. 테스트는 root를 임시 폴더로 바꿔 실제 data/를 건드리지 않는다."""
    root: Path
    data: Path
    review: Path
    report: Path
    evidence: Path


def resolve(root: Path | None = None) -> Paths:
    """root가 없으면 이 레포를 기준으로 폴더 경로를 만든다."""
    base = Path(root) if root is not None else ROOT
    return Paths(base, base / "data", base / "review", base / "report", base / "evidence")
