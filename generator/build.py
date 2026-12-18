# -*- coding: utf-8 -*-
"""합성 데이터 생성 진입점 — 정상 + 주입 이벤트를 시간순으로 정렬해 data/ 5개 파일로 쓴다 (python -m generator.build)."""
import random
from pathlib import Path

from common.csvio import write_csv
from common.paths import resolve
from generator import normal, scenario
from generator.config import SEED

FILE_COLS = ["path", "size", "ext", "entropy", "mode", "owner", "mtime"]
MAIL_COLS = ["msg_id", "date", "from", "to", "subject", "has_link", "link_domain", "recipients"]


def _write_lines(path: Path, lines: list[str]) -> None:
    """로그 파일은 UTF-8, 줄바꿈 \\n — OS와 무관하게 같은 바이트가 나오게."""
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def build(root: Path | None = None) -> None:
    """시드 고정으로 data/를 만든다. 정답 줄 번호는 정렬 후 1부터 센다. 라벨은 Record에 붙어 다닌다."""
    data = resolve(root).data
    data.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    recs = normal.generate(rng)
    recs = recs + scenario.inject(recs, rng)  # 호출 순서 고정 — 바꾸면 결과가 달라진다
    recs.sort(key=lambda r: (r.ts, r.seq))

    truth = []
    for source, name in (("auth", "auth.log"), ("web", "web_access.log")):
        items = [r for r in recs if r.source == source]
        _write_lines(data / name, [r.text for r in items])
        truth += [{"source": source, "record_key": str(i), "stage": r.label[0], "attack": str(r.label[1])}
                  for i, r in enumerate(items, 1) if r.label]
    files = sorted((r for r in recs if r.source == "file"), key=lambda r: r.row["path"])
    write_csv(data / "file_inventory.csv", [r.row for r in files], FILE_COLS)
    truth += [{"source": "file", "record_key": r.row["path"], "stage": r.label[0], "attack": str(r.label[1])}
              for r in files if r.label]
    mails = [r for r in recs if r.source == "mail"]
    write_csv(data / "mail_headers.csv", [r.row for r in mails], MAIL_COLS)
    truth += [{"source": "mail", "record_key": r.row["msg_id"], "stage": r.label[0], "attack": str(r.label[1])}
              for r in mails if r.label]
    write_csv(data / "ground_truth.csv", truth, ["source", "record_key", "stage", "attack"])


if __name__ == "__main__":
    build()
    d = resolve(None).data
    for name in ("auth.log", "web_access.log", "file_inventory.csv", "mail_headers.csv"):
        print(f"{name}: {sum(1 for _ in (d / name).open(encoding='utf-8'))}줄")
    print("ground_truth.csv 는 열지 마세요 (평가 단계에서 엽니다)")
