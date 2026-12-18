# -*- coding: utf-8 -*-
"""정상 업무 이벤트 생성 — 공격이 묻힐 '평소 모습'(근무 시간·평소 출발지·평소 파일)을 만든다."""
import random
from datetime import datetime, timedelta

from generator.config import (ADMIN, DAYS, DOMAIN, OFFICE_NET, START, USERS, VPN_POOL, Record)

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SUDO_USERS = (ADMIN, "jung.hoon", "lim.dohyun", "kim.minsu", "lee.jiwon", "seo.yejin", "hwang.jun")
PUBKEY_USERS = (ADMIN, "jung.hoon", "lim.dohyun")
SUDO_COMMANDS = (
    "/usr/bin/systemctl status nginx", "/usr/bin/systemctl restart nginx", "/usr/bin/journalctl -u nginx",
    "/usr/bin/tail -n 100 /var/log/syslog", "/usr/bin/df -h", "/usr/bin/apt list --upgradable",
    "/usr/bin/chown -R www-data /var/www/html", "/usr/bin/ls -l /srv/share",
)


def syslog_ts(ts: datetime) -> str:
    """syslog 시각 형식(Nov  2 08:41:07). 로캘에 따라 월 이름이 바뀌지 않게 직접 만든다."""
    return f"{MONTHS[ts.month - 1]} {ts.day:>2} {ts:%H:%M:%S}"


def _profiles(rng: random.Random) -> dict[str, dict]:
    """사용자별 평소 출발지(사무실 IP·고정 VPN IP·집 IP)와 재택 비율. 평소 출발지가 있어야 '처음 보는 출발지'가 의미를 가진다."""
    prof = {}
    for i, u in enumerate(USERS):
        prof[u] = {
            "office": f"{OFFICE_NET}{20 + i}",
            "vpn": f"{VPN_POOL}{10 + i}",
            "home": f"198.51.100.{10 + i}",
            "remote": rng.uniform(0.1, 0.4),
        }
    return prof


def _work_hour(rng: random.Random) -> float:
    """업무 시각 — 10시·15시 두 봉우리, 가끔 저녁."""
    if rng.random() < 0.05:
        return rng.uniform(19, 22)
    h = rng.gauss(10, 1.3) if rng.random() < 0.5 else rng.gauss(15, 1.6)
    return min(max(h, 8.0), 19.5)


def _auth(rng: random.Random, prof: dict) -> list[tuple[datetime, str]]:
    """VPN·SSH·sudo·cron 줄을 (시각, 줄)로 만든다."""
    out: list[tuple[datetime, str]] = []
    for d in range(DAYS):
        day = START + timedelta(days=d)
        weekend = day.weekday() >= 5
        for host in ("fs01", "web01"):  # 매시 cron — 실제 서버 로그의 배경 소음
            for h in range(24):
                t = day + timedelta(hours=h, minutes=17, seconds=1)
                pid = rng.randint(1000, 30000)
                out.append((t, f"{syslog_ts(t)} {host} CRON[{pid}]: pam_unix(cron:session): session opened for user root(uid=0) by (uid=0)"))
                out.append((t + timedelta(seconds=1), f"{syslog_ts(t + timedelta(seconds=1))} {host} CRON[{pid}]: pam_unix(cron:session): session closed for user root"))
        for u in USERS:
            p = prof[u]
            if weekend:
                if u != ADMIN:
                    continue
                n, remote = rng.randint(1, 2), True
            else:
                n, remote = rng.randint(14, 22), rng.random() < p["remote"]
            src = p["vpn"] if remote else p["office"]
            hours = sorted(_work_hour(rng) if not weekend else rng.uniform(10, 17) for _ in range(n))
            if remote:
                t0 = day + timedelta(hours=hours[0]) - timedelta(minutes=rng.randint(2, 15))
                if rng.random() < 0.03:
                    tf = t0 - timedelta(seconds=rng.randint(5, 30))
                    out.append((tf, f"{syslog_ts(tf)} vpn01 vpnd[812]: AUTH FAIL user={u} src={p['home']}"))
                out.append((t0, f"{syslog_ts(t0)} vpn01 vpnd[812]: AUTH OK user={u} src={p['home']} assigned={p['vpn']}"))
            for hf in hours:
                t = day + timedelta(seconds=int(hf * 3600))
                host = "fs01" if rng.random() < 0.7 else "web01"
                s = src if rng.random() > 0.04 else f"{OFFICE_NET}{rng.randint(100, 140)}"  # 가끔 회의실 PC
                pid, port = rng.randint(1000, 30000), rng.randint(40000, 65000)
                method = "publickey" if u in PUBKEY_USERS else "password"
                if method == "password" and rng.random() < 0.05:
                    tf = t - timedelta(seconds=rng.randint(3, 20))
                    out.append((tf, f"{syslog_ts(tf)} {host} sshd[{pid}]: Failed password for {u} from {s} port {port} ssh2"))
                out.append((t, f"{syslog_ts(t)} {host} sshd[{pid}]: Accepted {method} for {u} from {s} port {port} ssh2"))
                if u in SUDO_USERS and rng.random() < (0.5 if u == ADMIN else 0.12):
                    ts = t + timedelta(seconds=rng.randint(20, 600))
                    cmd = rng.choice(SUDO_COMMANDS)
                    out.append((ts, f"{syslog_ts(ts)} {host} sudo: {u} : TTY=pts/{rng.randint(0, 5)} ; PWD=/home/{u} ; USER=root ; COMMAND={cmd}"))
                tc = t + timedelta(minutes=rng.randint(5, 90))
                out.append((tc, f"{syslog_ts(tc)} {host} sshd[{pid}]: pam_unix(sshd:session): session closed for user {u}"))
    return out


WEB_PATHS = ("/", "/index.html", "/notice/list.do", "/notice/view.do?id={n}", "/biz/apply.do", "/data/list.do?page={n}",
             "/css/main.css", "/js/app.js", "/img/logo.png", "/img/banner{n}.jpg", "/about/org.do", "/faq.do")
UAS = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
       "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15",
       "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
       "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148")


def _web(rng: random.Random) -> list[tuple[datetime, str]]:
    """기관 홈페이지 접속 로그(Apache combined). 외부 방문자가 대부분이고 직원도 섞인다."""
    visitors = [f"{rng.choice(('198.51.100.', '203.0.113.'))}{rng.randint(1, 254)}" for _ in range(400)]
    out = []
    for d in range(DAYS):
        day = START + timedelta(days=d)
        scale = 0.45 if day.weekday() >= 5 else 1.0
        for h in range(24):
            base = 34 if h < 7 or h > 21 else (215 if 9 <= h <= 17 else 108)
            for _ in range(int(base * scale * rng.uniform(0.85, 1.15))):
                t = day + timedelta(hours=h, seconds=rng.randint(0, 3599))
                ip = rng.choice(visitors) if rng.random() < 0.85 else f"{OFFICE_NET}{rng.randint(20, 60)}"
                path = rng.choice(WEB_PATHS).format(n=rng.randint(1, 300))
                r = rng.random()
                status, size = (200, rng.randint(800, 60000)) if r < 0.88 else ((304, 0) if r < 0.97 else (404, 512))
                out.append((t, f'{ip} - - [{t:%d}/{MONTHS[t.month - 1]}/{t:%Y:%H:%M:%S} +0900] "GET {path} HTTP/1.1" {status} {size} "-" "{rng.choice(UAS)}"'))
    return out


EXT_ENTROPY = {"txt": (3.5, 5.0), "log": (3.8, 5.2), "conf": (4.0, 5.0), "sh": (4.0, 5.5), "py": (4.0, 5.5),
               "hwp": (7.2, 7.9), "hwpx": (7.5, 8.0), "docx": (7.5, 8.0), "xlsx": (7.5, 8.0), "pdf": (7.4, 7.95),
               "zip": (7.8, 8.0), "tar.gz": (7.8, 8.0), "png": (7.0, 7.9), "": (4.0, 6.0)}
DEPTS = ("기획예산팀", "총무팀", "데이터사업1팀", "데이터사업2팀", "정보화팀")
DOC_WORDS = ("사업계획서", "회의록", "예산집행내역", "결과보고서", "협약서", "출장보고", "주간업무", "공문", "견적서", "검수조서")


def _file_row(rng, path, ext, owner, mode, mtime, size_rng):
    """파일 목록 한 행. 엔트로피는 확장자별 정상 범위에서 뽑는다(압축·문서는 높고 텍스트는 낮다)."""
    lo, hi = EXT_ENTROPY[ext]
    return mtime, {"path": path, "size": str(rng.randint(*size_rng)), "ext": ext, "entropy": f"{rng.uniform(lo, hi):.3f}",
                   "mode": mode, "owner": owner, "mtime": mtime.strftime("%Y-%m-%dT%H:%M:%S")}


def _mtime(rng: random.Random, recent: float) -> datetime:
    """recent 확률로 이번 주 업무 시간, 나머지는 올해 예전 날짜."""
    if rng.random() < recent:
        d = rng.choice([x for x in range(DAYS) if (START + timedelta(days=x)).weekday() < 5])
        return START + timedelta(days=d, seconds=int(_work_hour(rng) * 3600))
    return datetime(2026, 1, 1) + timedelta(seconds=rng.randint(0, 300 * 86400))


def _files(rng: random.Random) -> list[tuple[datetime, dict]]:
    """fs01 파일 목록 — 공유 문서, 홈 폴더, 설정·실행 파일."""
    rows, seen = [], set()

    def add(item):
        if item[1]["path"] not in seen:
            seen.add(item[1]["path"])
            rows.append(item)

    for dept in DEPTS:
        for _ in range(330):
            ext = rng.choice(("hwp", "hwp", "hwpx", "xlsx", "pdf", "docx", "zip"))
            name = f"{rng.choice(DOC_WORDS)}_{rng.randint(2025, 2026)}_{rng.randint(1, 999):03d}.{ext}"
            add(_file_row(rng, f"/srv/share/{dept}/{name}", ext, rng.choice(USERS), "0664", _mtime(rng, 0.15), (20_000, 8_000_000)))
    for u in USERS:
        for dot in (".bashrc", ".profile", ".bash_history"):
            add(_file_row(rng, f"/home/{u}/{dot}", "", u, "0600" if dot == ".bash_history" else "0644", _mtime(rng, 0.5), (200, 40_000)))
        for _ in range(rng.randint(10, 18)):
            ext = rng.choice(("hwp", "xlsx", "pdf", "txt", "py", "png"))
            add(_file_row(rng, f"/home/{u}/Documents/{rng.choice(DOC_WORDS)}_{rng.randint(1, 99):02d}.{ext}", ext, u, "0644", _mtime(rng, 0.2), (1_000, 3_000_000)))
    for i in range(60):
        add(_file_row(rng, f"/etc/app{i:02d}.conf", "conf", "root", "0644", _mtime(rng, 0.02), (200, 8_000)))
    for name in ("backup_share.sh", "rotate_logs.sh", "disk_report.sh", "sync_portal.py", "health_check.sh"):
        ext = name.rsplit(".", 1)[1]
        add(_file_row(rng, f"/usr/local/bin/{name}", ext, "root", "0755", _mtime(rng, 0.0), (500, 12_000)))
    for i in range(40):
        add(_file_row(rng, f"/var/log/app/app-{i:02d}.log", "log", "root", "0640", _mtime(rng, 0.6), (5_000, 900_000)))
    return rows


PARTNERS = ("gov-partner.test", "koreait-solution.test", "edu-center.test")
NEWSLETTERS = ("newsletter-sec.test", "data-weekly.test")
SUBJECTS_IN = ("주간 업무 보고", "회의 일정 안내", "예산 집행 협조 요청", "결재 요청드립니다", "자료 공유", "출장 결과 보고", "검토 부탁드립니다")
SUBJECTS_EXT = ("사업 협약 관련 문의", "견적서 송부", "회의 자료 송부", "교육 일정 안내", "납품 일정 협의")
SUBJECTS_NL = ("이번 주 보안 소식", "데이터 정책 동향", "세미나 초대")


def _mail(rng: random.Random) -> list[tuple[datetime, dict]]:
    """메일 헤더 — 내부 업무 메일, 협력사 메일, 뉴스레터."""
    out = []
    n = 0
    for d in range(DAYS):
        day = START + timedelta(days=d)
        count = rng.randint(55, 68) if day.weekday() < 5 else rng.randint(3, 8)
        for _ in range(count):
            n += 1
            t = day + timedelta(seconds=int(_work_hour(rng) * 3600))
            r = rng.random()
            to = rng.choice(USERS)
            if r < 0.6:
                frm, subj = f"{rng.choice(USERS)}@{DOMAIN}", rng.choice(SUBJECTS_IN)
                link = f"portal.{DOMAIN}" if rng.random() < 0.3 else ""
                rcpt = 20 if rng.random() < 0.05 else rng.randint(1, 5)
            elif r < 0.9:
                frm, subj = f"{rng.choice(('kim', 'lee', 'park', 'manager', 'sales'))}@{rng.choice(PARTNERS)}", rng.choice(SUBJECTS_EXT)
                link, rcpt = "", rng.randint(1, 3)
            else:
                dom = rng.choice(NEWSLETTERS)
                frm, subj, link, rcpt = f"news@{dom}", rng.choice(SUBJECTS_NL), dom, 20
            out.append((t, {"msg_id": f"<{t:%Y%m%d%H%M%S}.{n:04d}@{frm.split('@')[1]}>", "date": t.strftime("%Y-%m-%d %H:%M:%S"),
                            "from": frm, "to": f"{to}@{DOMAIN}", "subject": subj, "has_link": "1" if link else "0",
                            "link_domain": link, "recipients": str(rcpt)}))
    return out


def generate(rng: random.Random) -> list[Record]:
    """정상 이벤트 전체를 Record 목록으로 돌려준다. 같은 rng 상태면 같은 목록이 나온다."""
    prof = _profiles(rng)
    recs: list[Record] = []
    for t, line in _auth(rng, prof):
        recs.append(Record("auth", t, len(recs), text=line))
    for t, line in _web(rng):
        recs.append(Record("web", t, len(recs), text=line))
    for t, row in _files(rng):
        recs.append(Record("file", t, len(recs), row=row))
    for t, row in _mail(rng):
        recs.append(Record("mail", t, len(recs), row=row))
    return recs
