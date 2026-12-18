# -*- coding: utf-8 -*-
"""규칙 베이스라인 — 보안 담당자가 흔히 거는 문자열·임계값 규칙. AI(행동 특징)와 비교하기 위한 기준선이다."""
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from common.paths import resolve
from detect import features
from detect.parse import load_auth, load_files, load_mail
from generator.config import DOMAIN

URGENT = re.compile(r"긴급|즉시")


def _double_ext(name: str) -> bool:
    """이름(앞 점 제외)에 확장자가 둘 이상이면 참. tar.gz 같은 정상 파일도 걸린다 — 규칙의 한계로 남긴다."""
    return len(name.lstrip(".").split(".")) >= 3


def flag_all(root: Path | None = None) -> set[str]:
    """규칙에 걸린 이벤트를 '{source}:{record_key}' 집합으로 돌려준다."""
    data = resolve(root).data
    hits: set[str] = set()

    events = load_auth(data / "auth.log")
    keys, rows = features.auth_matrix(events)
    fails_col = features.AUTH_FEATURES.index("fails_same_src_10m")
    by_line = {e.line_no: e for e in events}
    for k, row in zip(keys, rows):
        e = by_line[int(k)]
        if e.kind in ("ssh_ok", "vpn_ok") and row[fails_col] >= 2:      # 실패 2회 이상 뒤 성공
            hits.add(f"auth:{k}")
        if e.kind == "sudo" and e.command and ".ssh/" in e.command:      # 키 파일 건드리는 sudo
            hits.add(f"auth:{k}")

    for r in load_files(data / "file_inventory.csv"):
        path = r["path"]
        name = path.rsplit("/", 1)[1]
        hour = datetime.fromisoformat(r["mtime"]).hour
        if (path.startswith("/tmp/") or path.startswith("/dev/shm/")) and name.startswith("."):
            hits.add(f"file:{path}")
        if path.startswith("/etc/cron.d/") and hour <= 6:
            hits.add(f"file:{path}")
        if _double_ext(name):
            hits.add(f"file:{path}")

    mails = load_mail(data / "mail_headers.csv")
    doms = Counter(m["from"].rsplit("@", 1)[1] for m in mails)
    for m in mails:
        dom = m["from"].rsplit("@", 1)[1]
        if dom != DOMAIN and doms[dom] == 1 and m["has_link"] == "1" and URGENT.search(m["subject"]):
            hits.add(f"mail:{m['msg_id']}")
    return hits
