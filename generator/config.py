# -*- coding: utf-8 -*-
"""합성 데이터 공통 설정 — 시드·기간·계정·망 대역을 한곳에 둬 생성 결과를 재현 가능하게 한다."""
from dataclasses import dataclass
from datetime import datetime

SEED = 20261218
START = datetime(2026, 11, 2)  # 월요일. 마지막 이틀(토·일)에 공격이 들어간다
DAYS = 7
ORG = "한빛데이터진흥원"
DOMAIN = "hanbit-data.test"
HOSTS = ("vpn01", "fs01", "web01")

USERS = [
    "kim.minsu", "lee.jiwon", "park.sysadm", "choi.yuna", "jung.hoon",
    "kang.seoyeon", "cho.hyunwoo", "yoon.jiho", "jang.minji", "lim.dohyun",
    "han.sora", "oh.jaewon", "seo.yejin", "shin.taeyang", "kwon.nari",
    "hwang.jun", "ahn.subin", "song.minho", "yoo.hana", "jeon.woojin",
]
ADMIN = "park.sysadm"

# 내부망은 실제 기관처럼 사설 대역, 외부는 RFC 5737 문서용 대역만 쓴다
OFFICE_NET = "10.10.1."
VPN_POOL = "10.10.200."
EXTERNAL_NETS = ("198.51.100.", "203.0.113.")


@dataclass
class Record:
    """생성된 이벤트 1건. 로그는 text, CSV는 row를 쓴다. label은 정답 표시라 문자열 역검색 없이 라벨을 붙일 수 있다."""
    source: str                      # auth | web | file | mail
    ts: datetime
    seq: int                         # 생성 순번 — 같은 시각일 때 정렬 순서를 고정
    text: str | None = None
    row: dict | None = None
    label: tuple[str, int] | None = None  # (stage, attack)
