"""CSV 읽기·쓰기 — 사용자가 Excel로 저장한 파일(BOM 포함 UTF-8 또는 CP949)도 읽기 위해 따로 둔다."""
import csv
import io
from pathlib import Path


def read_csv(path: Path) -> list[dict[str, str]]:
    """utf-8-sig를 먼저 시도한다(일반 utf-8은 BOM을 글자로 남김). 실패하면 Excel 기본값인 cp949로 읽는다."""
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "cp949"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise UnicodeDecodeError("read_csv", raw, 0, 1, f"{path}: utf-8/cp949 모두 실패")
    return list(csv.DictReader(io.StringIO(text, newline="")))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    """UTF-8(BOM 없음), 줄바꿈 \\n으로 쓴다 — 같은 입력이면 바이트까지 같은 파일이 나오게."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fieldnames})
