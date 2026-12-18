# -*- coding: utf-8 -*-
"""소스별 일반 행동 특징 — 이번 시나리오의 문자열을 직접 보지 않는다(그런 판정은 baseline.py 몫).
그래야 'AI가 행동만 보고 무엇을 잡고 무엇을 놓치는가'를 공정하게 잴 수 있다."""
import math
from collections import Counter, defaultdict, deque
from datetime import datetime, timedelta

from detect.parse import AuthEvent, WebEvent
from generator.config import DOMAIN

AUTH_FEATURES = ["hour_sin", "hour_cos", "is_offhours", "is_fail", "is_sudo", "is_new_src_for_user",
                 "is_external_src", "fails_same_src_10m", "is_publickey", "user_events_that_day"]
FILE_FEATURES = ["entropy", "log_size", "mtime_hour", "mtime_offhours", "is_root_owned", "is_hidden_name",
                 "dir_depth", "dir_rarity"]
WEB_FEATURES = ["hour", "is_external", "log_size", "is_error", "ip_requests_1h"]
MAIL_FEATURES = ["send_hour", "recipients", "subject_len", "is_external_sender", "has_link", "sender_domain_seen_count"]


def _offhours(hour: int) -> int:
    """0~6시, 22~23시를 근무 외 시간으로 본다."""
    return 1 if hour <= 6 or hour >= 22 else 0


def auth_matrix(events: list[AuthEvent]) -> tuple[list[str], list[list[float]]]:
    """auth 이벤트별 특징. 키는 줄 번호 문자열. 시각은 sin·cos로 바꿔 23시와 0시가 가깝게 한다."""
    seen = defaultdict(set)
    per_day = Counter((e.user, e.ts.date()) for e in events if e.user and e.ts)
    recent_fails = defaultdict(deque)
    keys, rows = [], []
    for e in sorted(events, key=lambda x: x.line_no):
        h = e.ts.hour + e.ts.minute / 60 if e.ts else 12.0
        is_fail = 1 if e.kind in ("ssh_fail", "vpn_fail") else 0
        new_src = 0
        fails = 0
        if e.src_ip:
            if e.user and e.src_ip not in seen[e.user]:
                new_src = 1
                seen[e.user].add(e.src_ip)
            q = recent_fails[e.src_ip]
            while q and e.ts - q[0] > timedelta(minutes=10):
                q.popleft()
            fails = len(q)
            if is_fail:
                q.append(e.ts)
        rows.append([
            math.sin(2 * math.pi * h / 24), math.cos(2 * math.pi * h / 24),
            _offhours(int(h)), is_fail, 1 if e.kind == "sudo" else 0, new_src,
            1 if e.src_ip and not e.src_ip.startswith("10.") else 0, fails,
            1 if e.method == "publickey" else 0,
            per_day[(e.user, e.ts.date())] if e.user and e.ts else 0,
        ])
        keys.append(str(e.line_no))
    return keys, rows


def file_matrix(rows: list[dict]) -> tuple[list[str], list[list[float]]]:
    """파일별 특징. dir_rarity는 같은 폴더 파일 수의 역수 — 파일이 거의 없는 폴더일수록 크다."""
    dirs = Counter(r["path"].rsplit("/", 1)[0] for r in rows)
    keys, out = [], []
    for r in rows:
        folder, name = r["path"].rsplit("/", 1)
        mt = datetime.fromisoformat(r["mtime"])
        out.append([float(r["entropy"]), math.log10(int(r["size"]) + 1), mt.hour, _offhours(mt.hour),
                    1 if r["owner"] == "root" else 0, 1 if name.startswith(".") else 0,
                    r["path"].count("/"), 1 / dirs[folder]])
        keys.append(r["path"])
    return keys, out


def web_matrix(events: list[WebEvent]) -> tuple[list[str], list[list[float]]]:
    """웹 요청별 특징. ip_requests_1h는 같은 IP의 직전 1시간 요청 수(자기 포함)."""
    windows = defaultdict(deque)
    keys, out = [], []
    for e in sorted(events, key=lambda x: (x.ts, x.line_no)):
        q = windows[e.ip]
        q.append(e.ts)
        while e.ts - q[0] > timedelta(hours=1):
            q.popleft()
        out.append([e.ts.hour, 0 if e.ip.startswith("10.") else 1, math.log10(e.size + 1),
                    1 if e.status >= 400 else 0, len(q)])
        keys.append(str(e.line_no))
    return keys, out


def mail_matrix(rows: list[dict]) -> tuple[list[str], list[list[float]]]:
    """메일별 특징. sender_domain_seen_count는 그 발신 도메인이 데이터 전체에 나온 횟수 — 드문 발신처를 드러낸다."""
    doms = Counter(r["from"].rsplit("@", 1)[1] for r in rows)
    keys, out = [], []
    for r in rows:
        dom = r["from"].rsplit("@", 1)[1]
        out.append([datetime.fromisoformat(r["date"]).hour, int(r["recipients"]), len(r["subject"]),
                    0 if dom == DOMAIN else 1, int(r["has_link"]), doms[dom]])
        keys.append(r["msg_id"])
    return keys, out
