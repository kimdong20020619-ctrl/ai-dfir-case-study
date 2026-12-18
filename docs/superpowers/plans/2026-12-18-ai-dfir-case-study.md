# AI DFIR 사례 연구 구현 계획 (v2)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 합성 공공기관 로그에 공격 1건·숨긴 흔적·함정을 시드 무작위로 심고, 규칙 베이스라인 / IsolationForest / 사람 검증(연쇄 추적 포함)을 정답과 소스별로 비교한 뒤 국내 형식 보고서 PDF까지 재현 가능한 레포를 만든다.

**Architecture:** `generator`(시드 고정 합성 데이터 + 정답 라벨) → `detect`(파싱·일반 특징·IsolationForest·규칙 베이스라인, 검증 목록 출력) → `evaluate`(판정 검사 후 세 방식 × 소스별 지표) → `tools`(무결성 해시, Markdown→PDF — 보조 도구, 면접 범위 아님). 단계 사이는 `data/`·`review/`·`report/` 파일로만 연결한다.

**Tech Stack:** Python 3.13 · 표준 라이브러리 · scikit-learn(venv, numpy·scipy 포함) · unittest · Microsoft Edge 헤드리스(PDF)

**Spec:** `docs/superpowers/specs/2026-12-18-ai-dfir-case-study-design.md` (v2)

## Global Constraints

- 새 라이브러리는 **scikit-learn만**. `requirements.txt`에는 `pip freeze`로 scikit-learn·numpy·scipy·joblib·threadpoolctl 버전을 모두 고정. pandas·matplotlib·pytest 금지 → 테스트는 `unittest`.
- 합성 데이터만. 내부망 `10.10.0.0/16`, 외부 IP는 `198.51.100.0/24`·`203.0.113.0/24`만, 도메인은 `.test`만.
- 공격 흔적은 **로그 문자열로만**. 실행 가능한 페이로드·리버스 셸·공격 명령 문자열 금지.
- TryHackMe 고유명 금지 목록(대소문자 무시): `robbco`, `robb house`, `j.morgan`, `r.house`, `invoice_q1`, `core_dump_2025`, `sysmon`, `boot_monitor`, `retros`, `mfboot`.
- 시드 `SEED = 20261218`. 같은 시드 → 바이트 단위로 같은 출력. 집합(set)을 출력할 때는 항상 `sorted`.
- **피해 계정·공격 시각·공격자 IP·파일명 접미사는 시드로 무작위 선택**한다. 이 계획에는 형식만 적고 구체 값은 적지 않는다(사용자 블라인드).
- 특징은 **일반 행동 특징만**. 시나리오 문자열을 직접 잡는 판정(예: `.ssh/` 포함, 이중 확장자, 유사 도메인)은 `detect/baseline.py`에만 둔다.
- 파일 인코딩: 쓰기 UTF-8(BOM 없음), 개행 `\n`. 사용자가 고치는 CSV는 `("utf-8-sig", "cp949")` 순서로 읽는다.
- 경로는 `common.paths`의 레포 루트 기준. 데이터를 읽고 쓰는 공개 함수는 모두 `root: Path | None = None` 인자를 받아 테스트가 임시 폴더를 쓸 수 있게 한다(실제 `data/`를 덮어쓰는 테스트 금지).
- 모든 함수에 "무엇을·왜" docstring(한국어 한두 줄).
- `data/ground_truth.csv`는 `.gitignore`에 넣는다(평가 끝나고 사용자가 해제).
- **커밋·푸시·GitHub 레포 생성은 사용자**. Claude는 `git add`까지, Task마다 한국어 Summary 한 줄.
- 보고서의 **판단·결론 문장은 사용자가 쓴다**.

## Review Focus

1. 사용자가 `review/verdicts.csv`를 Excel로 저장해 CP949가 됨 → 그대로 읽힌다. (Task 1 `test_reads_utf8_sig_and_cp949`, Task 8 `test_reads_cp949_verdicts`)
2. 판정 칸 빈칸·오타 → 오타는 행 번호와 함께 오류, 빈칸이 남으면 정답을 열지 않고 멈춘다(`--force`만 통과). (Task 8 `test_rejects_unknown_verdict`, `test_blocks_until_all_judged`)
3. 데이터 생성 전에 탐지 실행 → "먼저 `python -m generator.build`" 안내, 종료 코드 2. (Task 6 `test_missing_data_message`)
4. 레포 루트가 아닌 폴더에서 실행 → 같은 위치에 읽고 쓴다. (Task 1 `test_paths_independent_of_cwd`)
5. 같은 초에 똑같은 로그 줄이 두 번(예: 실패 2회) → 정답 라벨이 두 줄 모두 가리킨다. (Task 3 `test_duplicate_lines_both_labeled`)

---

## 파일 구조

```
ai-dfir-case-study/
  README.md · requirements.txt · .gitignore (.venv/, __pycache__/, report/*.html, data/ground_truth.csv)
  common/paths.py           ROOT·DATA·REVIEW·REPORT·EVIDENCE, resolve(root) 헬퍼
  common/csvio.py           read_csv(인코딩 폴백)·write_csv
  generator/config.py       시드·기간·계정·서버·IP 대역
  generator/normal.py       정상 이벤트 (Record 목록)
  generator/scenario.py     공격 5단계·숨긴 흔적 2·함정 4 주입 (Record에 라벨을 직접 태깅)
  generator/build.py        정렬·기록 (python -m generator.build)
  detect/parse.py           로그 4종 파서
  detect/features.py        소스별 일반 행동 특징
  detect/baseline.py        규칙 베이스라인(문자열·임계값 규칙)
  detect/score.py           IsolationForest → 소스별 상위 N, 검증 목록 (python -m detect.score)
  evaluate/metrics.py       P·R·F1
  evaluate/run.py           판정 검사 → 3방식 × 소스별 지표·기준선 표 → report/metrics.md (python -m evaluate.run)
  tools/evidence.py         SHA-256 기록·검증 (python -m tools.evidence record|verify)
  tools/md2pdf.py           Markdown → PDF (보조 도구)
  evidence/hashes.csv
  report/report.md · report/mapping.md · interview/README.md
  tests/test_*.py
```

---

### Task 1: 골격 · 가상환경 · 공통 모듈

**Files:** Create `requirements.txt`, `.gitignore`, `README.md`(제목·한 줄 요약·"작성 중"·"전부 가상 데이터"), `common/__init__.py`, `common/paths.py`, `common/csvio.py`, 패키지 `__init__.py`(generator·detect·evaluate·tools·tests) · Test `tests/test_common.py`

**Interfaces:**
- Produces: `ROOT: Path`; `resolve(root: Path | None) -> Paths` (`Paths` dataclass: `root, data, review, report, evidence`); `read_csv(path: Path) -> list[dict[str, str]]`; `write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None`

- [ ] **Step 1: 사용자 — 레포 준비.** GitHub Desktop `File → Add local repository` → `Documents\GitHub\ai-dfir-case-study` → "create a repository". Claude는 기다린다.
- [ ] **Step 2: venv·설치.** `python -m venv .venv` → `.venv\Scripts\python -m pip install scikit-learn` → `.venv\Scripts\python -m pip freeze > requirements.txt`. 확인: `.venv\Scripts\python -c "import sklearn; print(sklearn.__version__)"`.
- [ ] **Step 3: 실패하는 테스트**

```python
def test_paths_independent_of_cwd(self):
    # 임시 폴더로 chdir 한 뒤에도 ROOT 가 이 레포를 가리킨다
    os.chdir(tmp); self.assertTrue((paths.ROOT / "common" / "paths.py").is_file())
    self.assertEqual(paths.resolve(None).data, paths.ROOT / "data")

def test_reads_utf8_sig_and_cp949(self):
    self.assertEqual(read_csv(p_sig), [{"판정": "확정"}])    # utf-8-sig 저장본
    self.assertEqual(read_csv(p_cp949), [{"판정": "확정"}])  # cp949 저장본

def test_write_csv_no_bom(self):
    write_csv(p, [{"a": "가"}], ["a"]); self.assertFalse(p.read_bytes().startswith(b"\xef\xbb\xbf"))
```

- [ ] **Step 4: 실패 확인.** `.venv\Scripts\python -m unittest tests.test_common -v` → ImportError.
- [ ] **Step 5: 구현.** `ROOT = Path(__file__).resolve().parents[1]`. `read_csv`는 `utf-8-sig`(BOM 자동 제거) → 실패 시 `cp949`.
- [ ] **Step 6: 통과 확인.** 3개 OK.
- [ ] **Step 7: 사용자 확인.** 왜 `utf-8-sig`를 먼저 시도하는지 한 문장으로(답: 일반 utf-8은 BOM을 글자로 남긴다).
- [ ] **Step 8: 스테이징.** `git add .` 후 `git status`에 `.venv` 없음 확인. Summary: `프로젝트 골격·가상환경·CSV 공통 모듈`

### Task 2: 정상 데이터 생성기

**Files:** Create `generator/config.py`, `generator/normal.py` · Test `tests/test_normal.py`

**Interfaces:**
- Produces:
  - `config.SEED = 20261218`, `START = datetime(2026, 11, 2)`, `DAYS = 7`, `ORG = "한빛데이터진흥원"`, `DOMAIN = "hanbit-data.test"`, `HOSTS = ("vpn01", "fs01", "web01")`, `USERS: list[str]`(20개, 예 `kim.minsu`), `ADMIN = "park.sysadm"`, `OFFICE_NET = "10.10.1."`, `VPN_POOL = "10.10.200."`, `EXTERNAL_NETS = ("198.51.100.", "203.0.113.")`
  - `Record` dataclass(`source: str`, `ts: datetime`, `seq: int`, `text: str | None`, `row: dict | None`, `label: tuple[str, int] | None`) — `seq`는 생성 순번(정렬 안정성), `label`은 (stage, attack) 또는 None
  - `normal.generate(rng: random.Random) -> list[Record]`
- 줄 형식: VPN `Nov  2 08:41:07 vpn01 vpnd[812]: AUTH OK user=kim.minsu src=198.51.100.23 assigned=10.10.200.14` / `AUTH FAIL user=…`; SSH `… fs01 sshd[4321]: Accepted password for kim.minsu from 10.10.1.41 port 52344 ssh2` / `Failed password …` / `Accepted publickey …`; sudo `… fs01 sudo: kim.minsu : TTY=pts/0 ; PWD=/home/kim.minsu ; USER=root ; COMMAND=/usr/bin/systemctl status nginx`. web은 Apache combined. files 열 `path,size,ext,entropy,mode,owner,mtime`. mail 열 `msg_id,date,from,to,subject,has_link,link_domain,recipients`.

- [ ] **Step 1: 실패하는 테스트**

```python
def test_counts_in_range(self):   # 정상만: auth 4000~5900, web 15000~19900, files 2000~2950, mail 300~480 (주입 여유분을 뺀 범위)
def test_deterministic(self):     # 같은 시드 두 번 → 같은 목록
def test_ip_and_domain_rules(self):  # 모든 IPv4가 10.10./198.51.100./203.0.113. 로 시작, 메일 주소·링크 도메인은 .test
def test_office_hours_dominate(self):  # 정상 SSH 성공의 80% 이상이 08~19시
def test_users_have_habitual_sources(self):  # 사용자마다 평소 출발지 1~2개가 성공 로그인의 70% 이상
```

- [ ] **Step 2: 실패 확인.** `.venv\Scripts\python -m unittest tests.test_normal -v` → ImportError.
- [ ] **Step 3: 구현.** 근무일 두 봉우리(10시·15시), 주말 적게. 재택 직원은 VPN 로그인 → VPN 대역에서 SSH. 파일 엔트로피는 확장자별 범위(txt 3.5~5.0, docx·xlsx·zip·tar.gz 7.5~8.0, sh·py 4.0~5.5). 정상 sudo는 서비스 점검·패치 위주.
- [ ] **Step 4: 통과 확인.** 5개 OK.
- [ ] **Step 5: 사용자 확인.** 생성된 VPN·SSH·sudo 줄 하나씩 무슨 뜻인지 말해 본다.
- [ ] **Step 6: 스테이징.** `git add generator tests/test_normal.py`. Summary: `정상 업무 로그 합성 생성기`

### Task 3: 공격 · 숨긴 흔적 · 함정 · 정답 · data 기록

**Files:** Create `generator/scenario.py`, `generator/build.py` · Test `tests/test_scenario.py`

**Interfaces:**
- Consumes: `normal.generate`, `Record`, `config.*`, `common.csvio.write_csv`, `common.paths.resolve`
- Produces:
  - `scenario.inject(records: list[Record], rng: random.Random) -> list[Record]` — 공격·숨긴 흔적·함정 Record를 `label`을 붙여 반환(입력 목록은 바꾸지 않음)
  - `build.build(root: Path | None = None) -> None` — `rng = random.Random(SEED)`로 normal → scenario 순서 호출(순서 고정), `(ts, seq)`로 정렬, `data/auth.log`·`web_access.log`·`file_inventory.csv`·`mail_headers.csv`·`ground_truth.csv`(열 `source,record_key,stage,attack`; 로그는 **정렬 후 1부터 센 줄 번호**, file은 path, mail은 msg_id) 기록. 라벨은 Record에 붙어 다니므로 문자열 역검색을 하지 않는다. `python -m generator.build`는 `build()` 호출.
- 무작위로 고르는 것: 피해 계정(USERS 중 1명, ADMIN 제외), 공격 날짜(마지막 이틀 중), 1차 접속 시각(00~05시), 공격자 IP(`203.0.113.` 대역), 위장 파일 이름(`/usr/local/bin/` + 점검 도구처럼 보이는 이름 후보 4개 중 1개), 대기 파일 이름(`/dev/shm/.` + 캐시처럼 보이는 이름 후보 4개 중 1개 + `.tgz.b64`), 피싱 도메인(조직 도메인과 비슷한 `.test` 후보 3개 중 1개).
- stage 값: `1-phishing`, `2-initial-access`, `3-privesc`, `4-persistence`, `5-staging`, `hidden-sudo`, `hidden-collect`, `decoy-night-worker`, `decoy-backup`, `decoy-new-hire`, `decoy-patch`. 공격·숨긴 흔적은 attack=1, decoy는 0.
- 5단계 내용(형식만): ① 외부 발신 피싱 메일(링크 있음, 제목에 "긴급") ② VPN `AUTH FAIL` 2회(같은 초 가능) → 피해 계정 `AUTH OK`(공격자 IP) → VPN 대역에서 `fs01` SSH 성공 ③ 피해 계정 sudo로 ADMIN의 `authorized_keys` 편집 → ADMIN `Accepted publickey`(같은 VPN 대역) ④ 위장 실행 파일 + `/etc/cron.d/` 새 파일(새벽 수정, root) ⑤ 대기 파일(40~60MB). 숨긴 흔적: 근무 시간·피해 계정의 평소 VPN 대역에서 `COMMAND=/usr/bin/find /srv/share -name *.hwp` sudo 1건, `/home/<피해 계정>/.cache/` 아래 평범한 크기·엔트로피의 목록 파일 1건. 함정 4개: 23시 야근 로그인(평소 출발지), 새벽 주간 백업 tar.gz(대용량·고엔트로피·root), 신규 입사자 첫 로그인(처음 보는 사무실 IP), 정상 패치 sudo.

- [ ] **Step 1: 실패하는 테스트** (모두 `build(root=tmp)`로 임시 폴더에 생성)

```python
def test_truth_keys_exist_in_data(self)      # 모든 record_key가 해당 파일에 존재
def test_stages_complete(self)               # 1~5 각 1개 이상, hidden 2종, decoy 4종
def test_duplicate_lines_both_labeled(self)  # 같은 문자열 줄이 두 개면 정답에도 줄 번호 두 개
def test_deterministic_bytes(self)           # build 두 번 → data/* SHA-256 동일
def test_totals_in_spec(self)                # auth 4000~6000, web 15000~20000, files 2000~3000, mail 300~500, truth 15~30
def test_ip_and_domain_rules_final(self)     # 최종 data/ 전체에 Task 2와 같은 규칙
def test_no_forbidden_strings(self):
    forbidden = ["robbco", "robb house", "j.morgan", "r.house", "invoice_q1", "core_dump_2025", "sysmon",
                 "boot_monitor", "retros", "mfboot", "/bin/bash -i", "/bin/sh -i", "nc -e", "ncat ",
                 "/dev/tcp/", "base64 -d", "curl ", "wget ", "powershell -enc"]
    # data/ 와 generator/ 의 모든 파일을 소문자로 바꿔 검사
```

- [ ] **Step 2: 실패 확인.** `.venv\Scripts\python -m unittest tests.test_scenario -v` → ImportError.
- [ ] **Step 3: 구현.** 정렬 키 `(ts, seq)`. 주입 Record의 seq는 정상 최대 seq 뒤로 이어 붙인다.
- [ ] **Step 4: 통과 확인.** 7개 OK. 이어서 `.venv\Scripts\python -m generator.build` → 실제 `data/`에 5개 생성.
- [ ] **Step 5: 사용자 확인.** `ground_truth.csv`는 **열지 않는다.** `Select-String -Path data\auth.log -Pattern " 0[0-5]:"`로 새벽 줄만 훑어본다.
- [ ] **Step 6: 스테이징.** `git add generator tests/test_scenario.py data` → `git status`에 `ground_truth.csv`가 **없는지** 확인. Summary: `공격 시나리오·숨긴 흔적·함정·정답 라벨 생성`

### Task 4: 무결성 해시

**Files:** Create `tools/evidence.py` · Test `tests/test_evidence.py`

**Interfaces:**
- Produces: `record(data_dir: Path, out: Path, note: str) -> None`(정답 파일을 뺀 data 파일 전부, 열 `file,sha256,bytes,recorded_at,note`, 추가 기록), `verify(data_dir: Path, manifest: Path) -> list[str]`(가장 최근 기록과 다른 파일 이름, `sorted`), CLI `python -m tools.evidence record "<메모>"` / `verify`(바뀐 게 있으면 이름 출력, 종료 코드 1)

- [ ] **Step 1: 실패하는 테스트:** `test_verify_clean`(직후 `[]`), `test_verify_names_changed_file`(auth.log 1바이트 수정 → `["auth.log"]`), `test_record_appends`(두 번 → 행 2배), `test_ground_truth_excluded`(기록에 ground_truth.csv 없음)
- [ ] **Step 2: 실패 확인.** `.venv\Scripts\python -m unittest tests.test_evidence -v` → ImportError.
- [ ] **Step 3: 구현.** `hashlib.sha256` 1MB 단위, `recorded_at` 초 단위 ISO 8601.
- [ ] **Step 4: 통과 확인.** 4개 OK. 이어서 `.venv\Scripts\python -m tools.evidence record "분석 전 원본"`.
- [ ] **Step 5: 스테이징.** `git add tools/evidence.py tests/test_evidence.py evidence`. Summary: `원본 로그 무결성 해시 기록·검증`

### Task 5: 파서 · 일반 행동 특징 · 규칙 베이스라인

**Files:** Create `detect/parse.py`, `detect/features.py`, `detect/baseline.py` · Test `tests/test_features.py`

**Interfaces:**
- Produces:
  - `parse.parse_auth_line(line_no: int, line: str) -> AuthEvent` (`line_no, ts(연도 2026), host, kind: 'vpn_ok'|'vpn_fail'|'ssh_ok'|'ssh_fail'|'sudo'|'other', user, src_ip, method: 'password'|'publickey'|None, command, raw`); `load_auth(path) -> list[AuthEvent]`; `load_web(path) -> list[WebEvent]`(`line_no, ts, ip, method, path, status, size, raw`); `load_files(path)`; `load_mail(path)` → `list[dict]`
  - `features.auth_matrix(events) -> tuple[list[str], list[list[float]]]` — (record_key, 행렬). 특징: `hour_sin`, `hour_cos`, `is_offhours`(0~6·22~23시), `is_fail`, `is_sudo`, `is_new_src_for_user`, `is_external_src`, `fails_same_src_10m`, `is_publickey`, `user_events_that_day`
  - `features.file_matrix(rows)`: `entropy`, `log_size`, `mtime_hour`, `mtime_offhours`, `is_root_owned`, `is_hidden_name`, `dir_depth`, `dir_rarity`(그 디렉터리의 파일 수 역수)
  - `features.web_matrix(events)`: `hour`, `is_external`, `log_size`, `is_error`, `ip_requests_1h`
  - `features.mail_matrix(rows)`: `send_hour`, `recipients`, `subject_len`, `is_external_sender`, `has_link`, `sender_domain_seen_count`(그 발신 도메인이 데이터 전체에서 나온 횟수)
  - `baseline.flag_all(root: Path | None = None) -> set[str]` — 키 `"{source}:{record_key}"`. 규칙: 같은 출발지 실패 2회+ 후 성공 / sudo 명령에 `.ssh/` 포함 / `/tmp/`·`/dev/shm/` 아래 숨김 파일 / `/etc/cron.d/` 새벽 수정 / 이중 확장자 / 처음 보는 외부 발신 도메인 + 링크 + 제목에 `긴급|즉시`

- [ ] **Step 1: 실패하는 테스트**

```python
def test_parse_vpn_ok(self):  # "... vpn01 vpnd[812]: AUTH OK user=kim.minsu src=198.51.100.23 assigned=10.10.200.14" → kind 'vpn_ok', user, src_ip "198.51.100.23"
def test_parse_ssh_publickey(self)
def test_fails_same_src_counted(self)   # 같은 IP 실패 2회 후 성공 → 성공 행 fails_same_src_10m == 2
def test_new_src_for_user(self)         # 첫 IP 1, 두 번째 0
def test_no_scenario_specific_feature(self):  # features 모듈 소스에 ".ssh", "/dev/shm", "긴급" 문자열이 없다
def test_baseline_rules(self)           # 규칙별 양성 예시 1개씩 → 해당 키가 집합에 있음
```

- [ ] **Step 2: 실패 확인.** `.venv\Scripts\python -m unittest tests.test_features -v` → ImportError.
- [ ] **Step 3: 구현.** 정규식 파싱, 맞지 않는 줄은 `kind='other'`. 시각은 순환 특징(sin·cos)으로 23시와 0시가 가깝게.
- [ ] **Step 4: 통과 확인.** 6개 OK.
- [ ] **Step 5: 사용자 확인.** 특징 3개와 규칙 3개를 골라 "둘이 뭐가 다른지(행동 vs 문자열)" 말해 본다.
- [ ] **Step 6: 스테이징.** `git add detect tests/test_features.py`. Summary: `파서·일반 행동 특징·규칙 베이스라인`

### Task 6: IsolationForest 선별 · 검증 목록

**Files:** Create `detect/score.py` · Test `tests/test_score.py`

**Interfaces:**
- Produces:
  - `score_all(root: Path | None = None) -> dict[str, list[tuple[str, float, str]]]` — 소스별 (record_key, 이상 점수, raw 요약) 내림차순. IsolationForest(`n_estimators=200`, `random_state=SEED`)를 소스별로 `fit` 후 `-score_samples`. 점수는 한 번만 계산(기준선은 평가에서 자른다).
  - `TOP_N = {"auth": 15, "file": 10, "web": 8, "mail": 7}`
  - CLI `python -m detect.score` → `review/candidates.csv`(전체 점수, 열 `source,record_key,score,raw`) 덮어쓰기, `review/verdicts.csv`는 **없을 때만** 소스별 상위 N으로 생성(열 `source,record_key,score,raw,판정,근거`). 있으면 "기존 판정 보존" 출력.
  - `main(root=None) -> int`. `data/` 없으면 `데이터가 없습니다. 먼저 python -m generator.build 를 실행하세요.` 종료 코드 2.

- [ ] **Step 1: 실패하는 테스트**

```python
def test_obvious_outlier_first(self):   # 정상 50개 [0,0] 근처 + [10,10] 하나 → 1위
def test_scores_deterministic(self)
def test_verdicts_size_is_top_n(self)   # 생성된 verdicts 행 수 == sum(TOP_N.values()) == 40
def test_missing_data_message(self)     # 빈 root → 2, 출력에 "python -m generator.build"
def test_existing_verdicts_preserved(self)
```

- [ ] **Step 2: 실패 확인.** `.venv\Scripts\python -m unittest tests.test_score -v` → ImportError.
- [ ] **Step 3: 구현.** 동점은 record_key 순으로 정렬해 결정적으로.
- [ ] **Step 4: 통과 확인.** 5개 OK. `.venv\Scripts\python -m detect.score` → 소스별 건수 출력.
- [ ] **Step 5: 사용자 확인.** 상위 5개를 보고 판정 없이 "AI가 왜 골랐을지" 추측만 메모.
- [ ] **Step 6: 스테이징.** `git add detect/score.py tests/test_score.py review`. Summary: `IsolationForest 선별·검증 목록(40건)`

### Task 7: 사용자 검증 (코드 없음 — 면접 방어선 ①)

- [ ] `review/verdicts.csv` 40행을 원본 로그와 대조해 `확정/오탐/보류` + 근거 한 줄.
- [ ] 확정한 흔적의 IP·계정·시각으로 원본을 더 찾아(`Select-String`), AI가 놓친 흔적을 `판정=추가 발견` 행으로 덧붙인다(`source,record_key,raw,근거` 채움, score 비움).
- [ ] 막히면 Claude에게 "이 줄이 무슨 뜻이야"만 묻는다. 판정은 사용자.

### Task 8: 평가

**Files:** Create `evaluate/metrics.py`, `evaluate/run.py` · Test `tests/test_evaluate.py`

**Interfaces:**
- Consumes: `read_csv`, `score_all`, `baseline.flag_all`, `TOP_N`, `resolve`
- Produces:
  - `metrics.prf(predicted: set[str], truth: set[str]) -> tuple[float, float, float]`(분모 0이면 0.0)
  - `run.check_verdicts(rows) -> tuple[list[dict], int]` — 허용 `확정|오탐|보류|추가 발견`. 그 외 `ValueError("verdicts.csv 3행: 알 수 없는 판정 '확정함' (확정/오탐/보류/추가 발견 중 하나)")`(헤더 다음 = 2행)
  - `run.main(force: bool = False, root: Path | None = None) -> int` — 빈칸 있으면 정답을 열지 않고 `판정이 N건 남았습니다…` 종료 코드 3. 통과 시 `report/metrics.md`: ① 표 [방식(규칙 / AI 상위 N / AI+사람) × 소스(auth·file·web·mail·합계)] P·R·F1 ② 보류 건수 ③ 오탐 목록(AI 상위 N 중 attack≠1, 함정이면 stage 이름) ④ 미탐 목록(attack=1인데 AI 상위 N에 없음 — 숨긴 흔적 표시) ⑤ 사람이 추가로 찾은 것 ⑥ 기준선 표: 소스별 상위 비율 `0.5%, 1%, 2%, 5%`로 잘랐을 때 AI P·R(점수 재계산 없이 `score_all` 결과를 자름). "AI+사람" = 확정 + 추가 발견. 정답의 attack=0은 truth에 넣지 않는다. 모든 목록은 `sorted`.

- [ ] **Step 1: 실패하는 테스트**

```python
def test_prf_known_values(self):  # prf({"a","b","c","d"}, {"a","b","e"}) == (0.5, 2/3, 4/7) 근사
def test_prf_empty_prediction(self)       # (0.0, 0.0, 0.0)
def test_rejects_unknown_verdict(self)    # '확정함' → ValueError, "3행"
def test_blocks_until_all_judged(self)    # 빈칸 1 → 3, metrics.md 없음
def test_force_allows_blanks(self)
def test_reads_cp949_verdicts(self)
def test_added_findings_raise_recall(self)  # 추가 발견 1건이 정답이면 AI+사람 재현율 > AI 단독
def test_metrics_md_deterministic(self)     # 두 번 실행 → 같은 내용
```

- [ ] **Step 2: 실패 확인.** `.venv\Scripts\python -m unittest tests.test_evaluate -v` → ImportError.
- [ ] **Step 3: 구현.** 테스트는 `build(root=tmp)` → `score.main(root=tmp)` → 임시 verdicts 작성 → `run.main(root=tmp)`.
- [ ] **Step 4: 통과 확인.** 8개 OK. 전체 `.venv\Scripts\python -m unittest discover -s tests -v` 모두 OK.
- [ ] **Step 5: 사용자 실행.** `python -m tools.evidence verify`(변경 없음) → `python -m evaluate.run` → `report/metrics.md` 확인 → `.gitignore`에서 `data/ground_truth.csv` 줄 삭제.
- [ ] **Step 6: 스테이징.** `git add evaluate tests/test_evaluate.py report/metrics.md data/ground_truth.csv .gitignore`. Summary: `평가 — 규칙·AI·AI+사람 소스별 지표`

### Task 9: 보고서 틀 · 기준 대조표 · PDF · README

**Files:** Create `tools/md2pdf.py`, `report/report.md`, `report/mapping.md`, `interview/README.md` · Modify `README.md` · Test `tests/test_md2pdf.py`

**Interfaces:**
- Produces: `md2pdf.to_html(md_text: str) -> str`, `md2pdf.find_browser() -> Path | None`(`ProgramFiles(x86)`·`ProgramFiles` 아래 Edge → Chrome), CLI `python -m tools.md2pdf report/report.md` → `report/report.pdf`(브라우저 없으면 종료 코드 4)

- [ ] **Step 1: 실패하는 테스트:** `test_table_converted`(`<table>`), `test_heading_and_bold`(`<h1>제목</h1>`, `<strong>굵게</strong>`), `test_html_escaped`(`&lt;script&gt;`), `test_page_css`(출력에 `@page` A4 여백 규칙)
- [ ] **Step 2: 실패 확인.** `.venv\Scripts\python -m unittest tests.test_md2pdf -v` → ImportError.
- [ ] **Step 3: 구현.** `~/.claude/scripts/thm_review_pdf.py` 방식(`--headless=new --no-pdf-header-footer --print-to-pdf`)을 참고해 이 레포 안에 새로 쓴다. 글꼴 `"Malgun Gothic"`, A4.
- [ ] **Step 4: 통과 확인.** 4개 OK.
- [ ] **Step 5: 원문 확인 → `report/mapping.md`.** KISA "ISMS-P 인증기준 안내서" 최신판, 국정원 AI 보안 가이드북(또는 공개된 최신 생성형 AI 보안 가이드라인)을 **원문으로** 읽고 표 `대책 | 기준(항목 번호·이름) | 출처 URL·쪽`. 침해 대책(피싱 링크 차단·메일 필터, VPN 다중인증·이상 접속 차단, sudo 최소 권한·authorized_keys 변경 감사, cron·실행 파일 무결성 감시, 접속기록 점검) → ISMS-P. AI 도구 운영 대책(탐지 결과·중간 산출물 기록, 사람 검증 절차, 설명 가능한 특징 사용) → 국정원 가이드. 못 찾으면 "원문 미확인".
- [ ] **Step 6: `report/report.md` 틀.** 설계 5-4 목차, 표지 고지("합성 로그 기반 방법론 검증 사례 · 실제 포렌식 아티팩트 없음 · 전부 가상 데이터"), 타임라인 표(`시각 | 증거(파일:줄) | 단계 | ATT&CK | 판정 근거`), `metrics.md` 붙일 자리, "반출 여부: 로그로 확인 불가(한계)" 절, 판단 문장 자리는 `> (작성: 사용자)`. 부록: 재현 명령, 해시 전후 표.
- [ ] **Step 7: `interview/README.md`.** 1분 설명문 자리 + 질문 10개: 규칙이면 되는데 왜 IsolationForest인가 / contamination·기준선을 어떻게 정했나 / 오탐이 생긴 이유 / 숨긴 흔적을 AI가 왜 놓쳤고 사람은 어떻게 찾았나 / 왜 정답을 마지막에 열었나 / 본인이 만든 데이터인데 지표가 의미 있나(한계와 블라인드 장치) / 내부망·VPN 구조를 왜 이렇게 잡았나 / 무결성 검증을 어떻게 했고 실제 CoC와 무엇이 다른가 / ISMS-P 어느 항목과 연결되나 / 실제 기관에 적용하려면 무엇이 더 필요한가.
- [ ] **Step 8: README.** 한 줄 요약, 결과 표 자리, 재현 명령 3줄, 고지 문구, "`tools/`는 보고서 제작 보조 도구" 한 줄, 보고서 링크.
- [ ] **Step 9: 확인.** `python -m tools.md2pdf report/report.md` → PDF가 열린다.
- [ ] **Step 10: 스테이징.** `git add tools/md2pdf.py tests/test_md2pdf.py report interview README.md`. Summary: `보고서 틀·기준 대조표·PDF 변환·면접 준비 틀`

### Task 10: 사용자 작성 (코드 없음 — 면접 방어선 ②)

- [ ] `report/report.md`의 `(작성: 사용자)` 자리: 원인, 영향, AI 평가 결론(규칙 대비 무엇이 나았고 못했나), 대책 우선순위. Claude는 맞춤법·근거 누락만 짚는다.
- [ ] `python -m tools.evidence record "분석 후"` → 부록 해시 표.
- [ ] `interview/README.md` 1분 설명문과 답 10개.
- [ ] PDF 생성 → README 결과 표 → 사용자가 커밋·푸시하고 공개 전환.

**일정(5주, 하루 30분)**: 1주 Task 1~3 · 2주 Task 4~6 · 3주 Task 7(검증) · 4주 Task 8~9 · 5주 Task 10.
