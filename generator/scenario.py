# -*- coding: utf-8 -*-
"""공격 5단계·숨긴 흔적·함정 주입 — 어떤 계정·시각·IP가 쓰였는지는 시드로 정해져 분석 전에는 알 수 없다."""
import random
from datetime import datetime, timedelta

from generator.config import ADMIN, DOMAIN, OFFICE_NET, START, USERS, VPN_POOL, Record
from generator.normal import SUDO_USERS, syslog_ts

NIGHT_WORKER = "choi.yuna"
NEW_HIRE = "han.seojun"
TOOL_NAMES = ("syscheckd", "netwatchd", "diskcheckd", "logauditd")
STAGE_NAMES = ("cache_idx", "thumb_db", "font_cache", "pkg_index")
PHISH_DOMAINS = ("hanbit-data-mail.test", "hanbitdata.test", "hanbit-dataa.test")


def _vpn_ip(user: str) -> str:
    """normal.py와 같은 규칙의 사용자별 고정 VPN IP — 공격자도 피해 계정으로 들어오면 이 IP를 받는다."""
    return f"{VPN_POOL}{10 + USERS.index(user)}"


def _office_ip(user: str) -> str:
    return f"{OFFICE_NET}{20 + USERS.index(user)}"


def _file(path, ext, size, entropy, mode, owner, mtime):
    return {"path": path, "size": str(size), "ext": ext, "entropy": f"{entropy:.3f}", "mode": mode,
            "owner": owner, "mtime": mtime.strftime("%Y-%m-%dT%H:%M:%S")}


def inject(records: list[Record], rng: random.Random) -> list[Record]:
    """공격·숨긴 흔적·함정 Record를 라벨과 함께 만들어 돌려준다. 입력 목록은 바꾸지 않는다."""
    seq = max(r.seq for r in records) + 1
    out: list[Record] = []

    def add(source, ts, stage, attack, text=None, row=None):
        nonlocal seq
        out.append(Record(source, ts, seq, text=text, row=row, label=(stage, attack)))
        seq += 1

    def auth(ts, host, body, stage, attack=1):
        add("auth", ts, stage, attack, text=f"{syslog_ts(ts)} {host} {body}")

    victim = rng.choice([u for u in SUDO_USERS if u != ADMIN])
    vip = _vpn_ip(victim)
    attacker = f"203.0.113.{rng.randint(1, 254)}"
    phish = rng.choice(PHISH_DOMAINS)
    tool = rng.choice(TOOL_NAMES)
    stage_file = f"/dev/shm/.{rng.choice(STAGE_NAMES)}.tgz.b64"
    fri = START + timedelta(days=4)
    night = START + timedelta(days=rng.choice((5, 6)), hours=rng.randint(0, 4), minutes=rng.randint(0, 59))

    # ① 계정 탈취용 피싱 메일 — 금요일 오전, 가짜 로그인 페이지 링크
    t = fri + timedelta(hours=rng.randint(8, 10), minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))
    add("mail", t, "1-phishing", 1, row={
        "msg_id": f"<{t:%Y%m%d%H%M%S}.9001@{phish}>", "date": t.strftime("%Y-%m-%d %H:%M:%S"),
        "from": f"helpdesk@{phish}", "to": f"{victim}@{DOMAIN}", "subject": "[긴급] 계정 비밀번호 만료 안내",
        "has_link": "1", "link_domain": phish, "recipients": "3"})

    # ② 금요일 오후 조용한 정찰 — 공격자 IP로 VPN, 피해 계정 VPN IP에서 SSH (숨긴 흔적 2건 포함)
    r = fri + timedelta(hours=rng.randint(13, 15), minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))
    auth(r, "vpn01", f"vpnd[812]: AUTH OK user={victim} src={attacker} assigned={vip}", "2-initial-access")
    t = r + timedelta(minutes=2)
    pid = rng.randint(1000, 30000)
    auth(t, "fs01", f"sshd[{pid}]: Accepted password for {victim} from {vip} port {rng.randint(40000, 65000)} ssh2", "2-initial-access")
    auth(t + timedelta(minutes=4), "fs01",
         f"sudo: {victim} : TTY=pts/2 ; PWD=/home/{victim} ; USER=root ; COMMAND=/usr/bin/find /srv/share -name *.hwp", "hidden-sudo")
    add("file", t + timedelta(minutes=5), "hidden-collect", 1,
        row=_file(f"/home/{victim}/.cache/recent_list.txt", "txt", rng.randint(30_000, 80_000), rng.uniform(4.3, 4.8),
                  "0644", victim, t + timedelta(minutes=5)))
    auth(t + timedelta(minutes=21), "fs01", f"sshd[{pid}]: pam_unix(sshd:session): session closed for user {victim}", "2-initial-access")

    # ② 주말 새벽 본 침투 — 같은 초에 실패 2번(같은 문자열) → 성공 → SSH
    auth(night, "vpn01", f"vpnd[812]: AUTH FAIL user={victim} src={attacker}", "2-initial-access")
    auth(night, "vpn01", f"vpnd[812]: AUTH FAIL user={victim} src={attacker}", "2-initial-access")
    t = night + timedelta(seconds=40)
    auth(t, "vpn01", f"vpnd[812]: AUTH OK user={victim} src={attacker} assigned={vip}", "2-initial-access")
    t += timedelta(minutes=1)
    pid = rng.randint(1000, 30000)
    auth(t, "fs01", f"sshd[{pid}]: Accepted password for {victim} from {vip} port {rng.randint(40000, 65000)} ssh2", "2-initial-access")

    # ③ sudo로 관리자 authorized_keys 편집 → 관리자 계정 키 로그인
    t += timedelta(minutes=6)
    auth(t, "fs01", f"sudo: {victim} : TTY=pts/1 ; PWD=/home/{victim} ; USER=root ; COMMAND=/usr/bin/vi /home/{ADMIN}/.ssh/authorized_keys", "3-privesc")
    t += timedelta(minutes=9)
    apid = rng.randint(1000, 30000)
    auth(t, "fs01", f"sshd[{apid}]: Accepted publickey for {ADMIN} from {vip} port {rng.randint(40000, 65000)} ssh2", "3-privesc")

    # ④ 점검 도구처럼 위장한 실행 파일 + 자동 실행 cron 파일
    t += timedelta(minutes=10)
    auth(t, "fs01", f"sudo: {ADMIN} : TTY=pts/3 ; PWD=/home/{ADMIN} ; USER=root ; COMMAND=/usr/bin/cp /home/{ADMIN}/{tool} /usr/local/bin/{tool}", "4-persistence")
    add("file", t, "4-persistence", 1, row=_file(f"/usr/local/bin/{tool}", "", rng.randint(800_000, 2_000_000),
                                                 rng.uniform(6.0, 6.4), "0755", "root", t))
    t += timedelta(minutes=2)
    add("file", t, "4-persistence", 1, row=_file(f"/etc/cron.d/{tool[:-1]}", "", rng.randint(90, 160),
                                                 rng.uniform(4.0, 4.5), "0644", "root", t))

    # ⑤ 공유 문서 압축 → 인코딩 파일을 공유 메모리에 대기 (반출 여부는 이 로그로 알 수 없다)
    t += timedelta(minutes=12)
    auth(t, "fs01", f"sudo: {ADMIN} : TTY=pts/3 ; PWD=/home/{ADMIN} ; USER=root ; COMMAND=/usr/bin/tar -czf /dev/shm/archive.tgz /srv/share", "5-staging")
    t += timedelta(minutes=6)
    add("file", t, "5-staging", 1, row=_file(stage_file, "b64", rng.randint(40_000_000, 60_000_000),
                                             rng.uniform(5.95, 6.0), "0600", ADMIN, t))
    auth(t + timedelta(minutes=3), "fs01", f"sshd[{apid}]: pam_unix(sshd:session): session closed for user {ADMIN}", "3-privesc")

    # 함정 — 이상해 보이지만 정상
    d = START + timedelta(days=rng.randint(0, 3), hours=23, minutes=rng.randint(0, 40))
    pid = rng.randint(1000, 30000)
    auth(d, "fs01", f"sshd[{pid}]: Accepted password for {NIGHT_WORKER} from {_office_ip(NIGHT_WORKER)} port {rng.randint(40000, 65000)} ssh2", "decoy-night-worker", 0)
    auth(d + timedelta(minutes=48), "fs01", f"sshd[{pid}]: pam_unix(sshd:session): session closed for user {NIGHT_WORKER}", "decoy-night-worker", 0)
    b = START + timedelta(days=6, hours=2, minutes=30)
    add("file", b, "decoy-backup", 0, row=_file("/srv/backup/weekly_share_20261108.tar.gz", "tar.gz",
                                                rng.randint(2_000_000_000, 4_000_000_000), 7.97, "0600", "root", b))
    h = START + timedelta(days=3, hours=9, minutes=rng.randint(5, 40))
    pid = rng.randint(1000, 30000)
    auth(h, "fs01", f"sshd[{pid}]: Accepted password for {NEW_HIRE} from {OFFICE_NET}90 port {rng.randint(40000, 65000)} ssh2", "decoy-new-hire", 0)
    auth(h + timedelta(minutes=35), "fs01", f"sshd[{pid}]: pam_unix(sshd:session): session closed for user {NEW_HIRE}", "decoy-new-hire", 0)
    p = START + timedelta(days=rng.randint(0, 3), hours=19, minutes=rng.randint(30, 59))
    auth(p, "fs01", f"sudo: {ADMIN} : TTY=pts/0 ; PWD=/home/{ADMIN} ; USER=root ; COMMAND=/usr/bin/apt-get upgrade -y", "decoy-patch", 0)
    return out
