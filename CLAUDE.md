# ai-dfir-case-study

## 명령
- 테스트 전체: `.venv\Scripts\python -m unittest discover -s tests -t .`
- 테스트 한 파일: `.venv\Scripts\python -m unittest tests.test_evaluate`
- 증거 무결성 확인: `.venv\Scripts\python -m tools.evidence verify`

## 블라인드 유지
- `data/ground_truth.csv`는 평가가 끝날 때까지 열거나 판정 대상과 대조하지 않는다. 실수로 봤으면 바로 알린다.
- `review/verdicts.csv`의 판정은 사용자가 한다. Claude는 로그 한 줄이 무슨 뜻인지까지만 설명한다.
- 보고서의 판단·결론 문장과 `interview/`의 답은 사용자가 쓴다.
- `evaluate.run --force`는 쓰지 않는다. 판정 빈칸이 남아도 정답을 열어 버린다.

## 코드 규칙
- 라이브러리는 scikit-learn만 쓴다. pandas·matplotlib·pytest는 넣지 않는다.
- 데이터는 합성만 쓴다. 외부 IP는 `198.51.100.0/24`·`203.0.113.0/24`, 도메인은 `.test`만. 실행 가능한 페이로드는 넣지 않는다.
- 같은 시드는 바이트까지 같은 출력을 내야 한다. 집합을 출력할 때는 `sorted`를 쓴다.
- 시나리오를 직접 겨냥한 규칙은 `detect/baseline.py`에만 둔다. `detect/features.py`에는 일반 행동 특징만 둔다.
- 테스트는 `root` 인자로 임시 폴더를 쓴다. 실제 `data/`를 덮어쓰지 않는다.
- `report/mapping.md`의 기준 번호는 원문을 확인한 것만 적는다.

설계와 근거: `docs/superpowers/specs/`, 계획: `docs/superpowers/plans/`
