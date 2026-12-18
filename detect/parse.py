# -*- coding: utf-8 -*-
"""로그 4종 파서 — 줄 번호를 그대로 들고 다녀 탐지 결과가 원본 몇 번째 줄인지 바로 찾을 수 있게 한다."""
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from common.csvio import read_csv

YEAR = 2026  # syslog 줄에는 연도가 없다
MONTHS = {m: i for i, m in enumerate(("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1)}
PREFIX = re.compile(r"^(\w{3}) +(\d+) (\d\d):(\d\d):(\d\d) (\S+) (.*)$")
VPN = re.compile(r"vpnd\[\d+\]: AUTH (OK|FAIL) user=(\S+) src=(\S+)")
SSH = re.compile(r"sshd\[\d+\]: (Accepted|Failed) (\w+) for (\S+) from (\S+)")
SUDO = re.compile(r"sudo: (\S+) : .*COMMAND=(.*)$")
SESSION = re.compile(r"session (?:opened|closed) for user ([^\s(]+)")
WEB = re.compile(r'^(\S+) \S+ \S+ \[(\d\d)/(\w{3})/(\d{4}):(\d\d):(\d\d):(\d\d) [^\]]+\] "(\S+) (\S+)[^"]*" (\d{3}) (\d+)')


@dataclass
class AuthEvent:
    line_no: int
    ts: datetime | None
    host: str
    kind: str            # vpn_ok | vpn_fail | ssh_ok | ssh_fail | sudo | other
    user: str | None
    src_ip: str | None
    method: str | None   # password | publickey | None
    command: str | None
    raw: str


@dataclass
class WebEvent:
    line_no: int
    ts: datetime
    ip: str
    method: str
    path: str
    status: int
    size: int
    raw: str


def parse_auth_line(line_no: int, line: str) -> AuthEvent:
    """auth.log 한 줄을 해석한다. 형식이 맞지 않으면 kind='other'로 두고 버리지 않는다(줄 번호 보존)."""
    m = PREFIX.match(line)
    if not m or m.group(1) not in MONTHS:
        return AuthEvent(line_no, None, "", "other", None, None, None, None, line)
    mon, day, hh, mm, ss, host, body = m.groups()
    ts = datetime(YEAR, MONTHS[mon], int(day), int(hh), int(mm), int(ss))
    if v := VPN.search(body):
        return AuthEvent(line_no, ts, host, "vpn_ok" if v.group(1) == "OK" else "vpn_fail", v.group(2), v.group(3), "password", None, line)
    if s := SSH.search(body):
        kind = "ssh_ok" if s.group(1) == "Accepted" else "ssh_fail"
        return AuthEvent(line_no, ts, host, kind, s.group(3), s.group(4), s.group(2), None, line)
    if s := SUDO.search(body):
        return AuthEvent(line_no, ts, host, "sudo", s.group(1), None, None, s.group(2), line)
    s = SESSION.search(body)
    return AuthEvent(line_no, ts, host, "other", s.group(1) if s else None, None, None, None, line)


def load_auth(path: Path) -> list[AuthEvent]:
    with Path(path).open(encoding="utf-8") as f:
        return [parse_auth_line(i, line.rstrip("\n")) for i, line in enumerate(f, 1)]


def load_web(path: Path) -> list[WebEvent]:
    """Apache combined 형식. 맞지 않는 줄은 건너뛴다(줄 번호는 원본 기준 유지)."""
    out = []
    with Path(path).open(encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            m = WEB.match(line)
            if not m or m.group(3) not in MONTHS:
                continue
            ip, d, mon, y, hh, mm, ss, method, p, status, size = m.groups()
            ts = datetime(int(y), MONTHS[mon], int(d), int(hh), int(mm), int(ss))
            out.append(WebEvent(i, ts, ip, method, p, int(status), int(size), line.rstrip("\n")))
    return out


def load_files(path: Path) -> list[dict]:
    return read_csv(path)


def load_mail(path: Path) -> list[dict]:
    return read_csv(path)
