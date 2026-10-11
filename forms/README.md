# 양식 스키마

보고서 초안 기능이 쓰는 양식 정의다. 양식 하나 = JSON 파일 하나이며, 새 서식은 같은 형식의 파일을 추가하면 된다. 친화·성장활동과 시간확대는 초안을 만들지 않고 화면에서만 다루므로 양식이 없다.

읽는 곳은 셋이다. AI 서버의 양식 엔진(`ai-server/app/forms/engine.py`)이 필드를 차례로 처리하고, backend가 `GET /api/forms/{formId}`로 파일을 그대로 내주고, `scripts/check_project_data.py`가 형식을 검사한다. 화면은 칸을 플랫폼 입력 칸과 서식 파일에 맞춰 직접 짜므로 스키마로 칸을 그리지 않는다. 화면이 스키마를 읽는 곳은 붙여 넣은 활동보고서를 항목 이름(`label`)으로 나눌 때뿐이다(`frontend/src/components/ReportSource.vue`).

`fields`가 있는 양식은 넷이다(활동보고서, 종합계획서①·②, 완료보고서). 사전 연락은 확인 사항(`questions`)과 문구 틀, 인계 요약은 허용·금지 목록(`allow`, `deny`)으로 되어 있다.

| 파일 | 양식 | 단계 |
| --- | --- | --- |
| activity_report.json | 활동보고서 | MVP |
| pre_contact.json | 사전 연락 (활동가이드의 확인 사항과 연락이 안 될 때의 기준. 서버는 문자 문구만 만든다. 문구 틀은 `templates/pre_contact.md`) | MVP |
| plan_initial.json | 종합계획서① (사전 종합계획서) | MVP |
| plan_file.json | 종합계획서② (종합계획서 파일) | MVP |
| completion_report.json | 완료보고서 | 2차 |
| handover_summary.json | 인계 요약 (허용 항목 목록) | 2차 |

## 필드 속성

| 속성 | 뜻 |
| --- | --- |
| key / label | 코드용 이름 / 서식에 찍히는 항목명 |
| type | text, integer, date, datetime, date_range, time_range, enum, scale5, list |
| options | enum, scale5에서 고를 수 있는 값. 목록에 없는 값이 오면 경고한다 |
| example | 작성 예시 |
| required | 필수 기재 여부 (활동가이드 '필수기재항목' 기준) |
| source | 값을 누가 만드는가 (아래 표) |
| pii | 개인정보 여부. true면 AI에 입력받지 않음 |
| handover | 인계 요약에 넘겨도 되는지 (allow / deny) |
| checklist | 활동가이드 p.32 보고서 작성 체크리스트 번호 |
| rules | 검증 규칙 (시간 범위, 회차 범위, 지어내기 금지 등) |
| guidance | 작성 기준 메모. LLM 지시와 개발자 참고용이며 화면에는 보이지 않는다 |
| item_slots / slot_marks | AI가 초안을 쓸 때의 자리 이름과, 자리마다 줄 머리에 붙일 표시(예: `(1)`, `(과목역량)`). 표시는 AI가 아니라 규칙이 붙인다 |
| item_format / length | 목록 항목 하나의 형식과 항목 수(예: 16). `item_format`은 LLM 지시에 함께 넘긴다 |
| help | 입력 칸 아래에 보일 안내 문구 (존댓말). 지금 화면은 칸을 직접 짜서 이 값을 읽지 않는다 |
| group | 입력 칸을 묶는 소제목. 같은 값이 이어지는 칸끼리 묶인다. 지금 화면은 이 값을 읽지 않는다 |

### source 값

| 값 | 의미 | LLM의 역할 |
| --- | --- | --- |
| user | 멘토가 직접 고르거나 입력 (척도, 시간, 회차, 연장 의사) | 손대지 않음 |
| user_text | 멘토가 짧게 입력한 사실 | 문장으로 다듬기만. 내용 추가 금지. 요청의 `only`에 든 칸만 다듬고 나머지는 입력을 그대로 둔다 |
| llm_draft | 입력과 근거를 바탕으로 AI가 초안 제안 (학습목표, 커리큘럼 등) | 초안 작성. 멘토 확인 필수. `only`에 없는 칸은 멘토가 적은 글을 그대로 둔다 |
| derived | 다른 입력·보고서에서 계산 (수행리스트, 기간) | 코드로 계산 |
| placeholder | 개인정보 칸 | `[멘티명]` 같은 자리표시만 출력 |

활동보고서와 종합계획서 화면은 저장할 때 `only: []`를 보낸다. 그래서 저장으로는 LLM을 부르지 않고 멘토가 적은 글을 다듬지 않는다(2026-10-11부터). 종합계획서의 'AI로 초안 채우기' 칸의 버튼만 비워 둔 칸의 key를 `only`에 넣어 보낸다.

## 확인이 필요한 부분

- 활동보고서: 공지 첨부 서식과 활동가이드 부록의 차이 3가지 (activity_report.json의 open_questions)
- 종합계획서①: 플랫폼 칸별 글자 수 제한, 등록 오류를 내는 특수문자 범위
- 인계 요약: 취약 단원 정보 포함 여부
