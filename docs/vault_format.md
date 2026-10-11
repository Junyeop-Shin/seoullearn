# 브라우저 보관함 데이터 형식

멘티 정보와 멘토가 만든 문서는 멘토 브라우저의 IndexedDB에만 저장한다. 서버에는 저장하지 않는다. 완료보고서와 인계 요약은 이 보관함의 활동보고서를 읽어 만든다.

- DB 이름: `seoullearn-mentor-vault` (버전 1)
- 저장소: `items` (키: `id`, 색인: `alias`)
- 코드: `frontend/src/stores/vault.js` (저장·읽기·내보내기), 읽어서 쓰는 규칙은 `frontend/src/lib/reports.js`, `lib/mentee.js`, `lib/stage.js`

## 항목 (item)

| 필드 | 형식 | 설명 |
| --- | --- | --- |
| `id` | 문자열 | 항목 식별자. 자동 생성 |
| `alias` | 문자열 | 멘티를 구분하는 키. 등록할 때 적은 멘티 이름이다(비워 두면 `멘티 1`처럼 붙인다). 화면 주소(`/mentees/<alias>`)에도 쓰인다 |
| `formId` | 문자열 | 항목의 종류. 아래 '양식별로 읽는 법'의 아홉 가지다. `activity_report`, `plan_initial`, `plan_file`, `completion_report`, `handover_summary`는 `forms/<formId>.json`과 이름이 같고, `mentee_profile`, `term_summary`, `bonding_activity`, `course_outline`은 화면만 쓰는 이름이다 |
| `title` | 문자열 | 백업·복원 화면의 목록에 보이는 이름 (예: `활동보고서 3회차`, `멘티 정보`, `인계받은 내용`, `인계 요약`, `1회기 요약`) |
| `sessionNo` | 숫자 또는 null | 회차. 활동보고서에만 있다 |
| `savedAt` | ISO 8601 문자열 | 저장 시각 |
| `inputs` | 객체 | 서버의 양식 엔진에 보낸 입력 (필드 key별). 활동보고서와 종합계획서에만 있다 |
| `extra` | 객체 | 필드가 아닌 참고 입력과 화면 상태. 양식별 내용은 아래 표 |
| `draft` | 객체 | 저장한 내용 (필드 key별 값. 목록 필드는 문자열 배열). 멘티 정보도 여기에 들어간다 |

양식 파일이 있는 항목은 `draft`의 key가 양식 스키마의 필드 key와 같다. 예를 들어 활동보고서의 `attendance`, `homework`, `lecture_progress`, `progress_scale`은 인계 요약의 허용 항목 재료가 된다 (`forms/handover_summary.json`의 `allow[].from`). 지금 활동보고서 화면은 평가 척도를 받지 않으므로(플랫폼에서 직접 고른다) 새로 저장한 보고서의 `progress_scale`은 비어 있다.

## 양식별로 읽는 법

| `formId` | 쓰는 곳 | 주로 읽는 것 |
| --- | --- | --- |
| `activity_report` | 다음 회차 보고서, 완료보고서 초안, 인계 요약, 지난 회기 요약, 활동비 계산(그 달의 회차 수), 멘티 설정의 회차 목록 | `sessionNo`, `draft` 전체, `inputs`(`status`, `session_date`, `session_no`, `actual_time`, `subject`, `course`, `scope`와 아래의 읽는 글), `extra.quick`(고른 것 `{status, date, time, lectureDone, taskDone}`: 상태, 진행일, 진행시간, 인강을 들었는지, 과제를 했는지), `extra.sheet`(플랫폼 칸의 글: `content`, `progress[]`, `understanding[]`, `etc`, `requests`. 칸마다 글 하나이고, 시간확대면 `progress`와 `understanding`이 전반·후반 두 개), `extra.auto`(규칙으로 넣어 둔 학습 진도 줄 `[출결, 인강, 과제]`: 멘토가 고쳤는지 견준다). 완료보고서와 인계 요약이 읽는 글은 `draft`와 `inputs`에 함께 넣는다: `attendance`, `lecture_progress`, `homework`(학습 진도 칸의 `출결:`, `인강:`, `과제:` 줄), `progress_note`(학습 진도 칸 전체), `session_content`(학습 이해도 칸), `etc`, `requests`. 진행하지 못한 회차(임박취소, 무단결석, 인정결석)는 `inputs.status`로 가린다. 다음 회차까지 낸 과제는 `extra.sheet.understanding`의 글에서 `과제:`(와 `인강:`)로 시작하는 줄로 찾는다. 예전 화면으로 저장한 보고서는 `extra.sheet`가 없거나 칸이 `{good, lacking, improve}` 모양이고 `extra.assignedHomework`(`{lecture, task}`)가 있다: 읽을 때 글로 바꾼다 |
| `plan_initial` | 종합계획서②, 활동보고서(이번 주차 계획), 완료보고서(학습목표) | `draft`, `inputs`(`duration`, `weekday`, `start_datetime`), `extra.memo`(칸마다 적은 글 `{learning_goal, diagnosis, structure, rules}`), `extra.rows`(커리큘럼 표 `[{week, date, time, edited, content, online, course, mentoring}]`. 종합계획서①은 `content`(학습 내용)만 쓴다. `online`(온라인 강의, 몇 강인지), `mentoring`(멘토링 내용), `course`(그 주차의 강좌가 `extra.courses`의 몇 번째인지)는 종합계획서②가 쓴다. `edited`는 멘토가 그 회차의 일시를 직접 고쳤다는 표시) |
| `plan_file` | 활동보고서(이번 주차 계획), 완료보고서(학습목표 대비 성취도) | `draft.learning_goal`, `extra.rows`, `extra.courses`(수강 강좌 목록 `[{platform, lecture, instructor, done, lectures}]`. 예전 자료는 `extra.course` 하나), `extra.common`(`{subject, schedule}`: 과목, 진행 일정), `extra.alloc`(`{mode, perWeek, target}`: 강의를 주차에 나누는 방식), `extra.value`(칸마다 적은 글 `{learning_goal, diagnosis, structure, rules}`), `extra.base`(가져올 때의 종합계획서① 글, 같은 네 칸: 고치지 않은 칸은 다시 열 때 지금의 종합계획서① 글을 따른다), `inputs.subject_time`(과목 및 시간 칸). 붙여 넣은 목차 원문과 올린 이미지는 저장하지 않고 읽어 낸 강 목록(`lectures`)만 남긴다. 예전 자료의 `extra.changed`와 `extra.defaults`는 읽지 않는다 |
| `handover_summary` | 인계받은 글은 사전 연락 화면에서 다시 열기, 종합계획서①·②의 참고와 AI 재료. 내가 만든 요약은 인계 요약 화면에서 다시 열기, 멘티 설정의 '저장함' 표시 | `draft` (`attendance_pattern`, `homework_pattern`, `attitude`, `course_progress`). 두 가지가 같은 `formId`에 들어가고 `draft.text`가 있는지로 가른다 (`lib/reports.js`의 `receivedHandover`, `myHandover`). 인계받은 글(`title`은 `인계받은 내용`): 사전 연락 화면에 붙여 넣은 원문이 `draft.text`에 그대로 있고, 그 글에서 `[출석 패턴] …` 꼴로 읽어 낸 허용 항목이 네 key에 들어간다. 지우고 저장하면 `text`가 빈 글로 남는다(그래도 인계받은 쪽이다). AI에는 원문이 아니라 네 항목만 넘긴다(`handoverForDraft`). 내가 만든 요약(`title`은 `인계 요약`): 인계 요약 화면에서 만들어 고친 네 항목만 있고 `text`가 없다 |
| `completion_report` | 완료보고서 화면에서 다시 열기, 지난 회기 요약의 재료 | `draft`: 플랫폼의 네 칸 `content`(멘토링 내용), `achievement`(학습목표 대비 성취도), `emotional_care`(감성케어 상담), `requests`(멘티 요청사항 및 해결과정). 칸마다 글 하나다(예전 자료는 문자열 배열일 수 있어 읽을 때 `- ` 줄로 바꾼다). 다음 회기를 시작해도 지우지 않으므로 지난 회기의 것도 남아 있다. 이번 회기의 것인지는 `savedAt`이 가장 최근의 지난 회기 요약(`term_summary`)보다 늦은지로 가린다 (`currentCompletion`) |
| `term_summary` | 다음 회기 종합계획서①·②의 참고와 AI 재료 | `draft`: `term`(마친 회기), `rounds`(활동보고서 건수), `course`(수강 강좌), `goal`(학습목표, 문자열 배열), `last_scope`(마지막 회차 학습 범위), `next_homework`(마지막 회차에 낸 인강·과제 `{lecture, task}` 또는 null), `content`·`achievement`(이번 회기 완료보고서의 멘토링 내용과 성취도, 문자열 배열), `next_course`(다음 회기에 들을 강좌, 선택). 다음 회기를 시작할 때 만든다(`termSummary`). `title`은 `1회기 요약` 꼴이다. 감성케어 칸은 넣지 않는다 |
| `mentee_profile` | 왼쪽 메뉴, 단계 진행, 모든 화면의 자동 입력 | `draft`: `name`, `grade`, `subject`(국어·영어·수학·사회·과학·기타), `subjectEtc`(기타 과목 이름), `district`(자치구), `mode`(온라인·오프라인), `duration`(회당 학습시간 `60` 또는 `120`. 회기의 회차 수가 16 또는 8로 정해진다), `course`(학습사이트와 수강 강좌), `start_datetime`(1회차 일시 `YYYY-MM-DDTHH:MM`), `regularSchedule`(정규 일정 `[{weekday, startTime}]`. 비어 있으면 1회차 일시의 요일과 시각을 쓴다), `venue`(오프라인 장소), `goal`·`level`(종합계획서를 저장할 때 넣는 학습목표와 학생진단 글), `term`(회기), `currentRound`(지금 쓸 회차), `stage`(`PRE_CONTACT`, `PLAN`, `ACTIVITY`, `COMPLETION`), `archived`(종료한 멘티), `lastHomework`(진행 중인 멘티를 등록할 때 적은 직전 회차의 인강·과제 `{lecture, task}` 또는 null), `weekday`(지금 화면은 채우지 않는다. 값이 있는 자료는 `regularSchedule`이 비었을 때 정규 요일로 읽는다). 연락처·학교 칸은 없다. 멘티마다 하나이고 같은 `id`를 덮어쓴다. `stage`가 없거나 예전 단계 이름(`VENUE`, `PRE_PLAN`, `FIRST_SESSION`)인 자료는 저장된 문서로 단계를 짐작하거나 `PLAN`으로 읽는다 (`lib/stage.js`의 `withState`) |
| `course_outline` | (2026-10-11부터 만들지도 읽지도 않음. 예전 자료와 예시 멘티 자료 `frontend/public/demo_vault.json`에만 남아 있다) 종합계획서의 강의 목차 (내 강좌) | `title`(강좌 이름), `draft.lectures` (`[{no, title, unit, minutes}]`). `alias`는 항상 `내 강좌` |
| `bonding_activity` | 친화·성장활동 기록 화면, 완료보고서 초안의 참고 자료 | `draft`: `type`(친화활동·성장활동, 유형마다 하나), `date`, `time`, `content`(신청한 활동 내용), `goal`, `actual`(실제 활동 내용), `mentor_note`, `mentee_note`. `title`은 유형 이름이다. 완료보고서 초안에는 `actual`을 적은 기록만 넘긴다(`activitiesFromVault`). 다음 회기를 시작하면 지운다 |

읽는 코드는 `frontend/src/lib/reports.js`(`reportsFromVault`, `goalsFromVault`, `receivedHandover`, `myHandover`, `plannedWeek`, `previousHomework`, `currentCompletion`, `termSummaryFromVault`, `activitiesFromVault`)와 `frontend/src/lib/mentee.js`(`profileFromVault`, `menteesFromVault`)에 있다.

서버가 만든 `draft`의 개인정보 칸에는 서버가 준 자리표시(`[멘티명]`)가 그대로 저장된다. 화면이 보여 줄 때 멘티 정보와 멘토 설정의 값으로 채운다. 멘토 설정(이름, 연락처, 멘토링 유형, 대학교·전공)은 보관함이 아니라 localStorage(`seoullearn.settings.v1`)에 있어 내보내기 파일에 들어가지 않는다.

같은 멘티의 활동보고서는 `alias`가 같고 `formId`가 `activity_report`인 항목을 `sessionNo` 순으로 읽는다. 같은 회차가 여러 번 저장돼 있으면 `savedAt`이 가장 늦은 것을 쓴다.

## 내보내기 파일

백업·복원 화면의 [백업 파일 내려받기]가 만드는 JSON이다(파일 이름 `seoullearn-vault-<날짜>.json`). [백업 파일로 복원]은 같은 `id`를 덮어쓴다.

```json
{
  "format": "seoullearn-mentor-vault",
  "version": 1,
  "exportedAt": "2026-10-08T02:30:00.000Z",
  "items": [
    {
      "id": "mgq1x2-8f3k2a9b",
      "alias": "수학 고2 A",
      "formId": "activity_report",
      "title": "활동보고서 6회차",
      "sessionNo": 6,
      "savedAt": "2026-10-08T02:29:10.000Z",
      "inputs": { "session_no": "6", "status": "출석" },
      "extra": {},
      "draft": { "mentee_name": "[멘티명]", "attendance": "정시에 출석함." }
    }
  ]
}
```

- 가져올 때 `format`이 다르거나 `version`이 더 높으면 받지 않는다. `id`, `alias`, `formId`, `savedAt`이 글이 아닌 항목은 건너뛴다.
- 파일에는 멘티 이름과 문서 내용이 그대로 들어 있다. 멘토가 직접 안전하게 보관해야 한다.

## 회기 정리

멘티 화면의 완료보고서 단계에서 '다음 회기로 연장한다면' 칸의 [N회기 시작] 버튼(예: [2회기 시작])을 누르면 지난 회기 요약(`term_summary`)을 만든 뒤 그 멘티의 항목 중 `mentee_profile`, `completion_report`, `handover_summary`, `term_summary`만 남기고 나머지(종합계획서, 회차별 활동보고서, 친화·성장활동 기록)를 지우고, 멘티 정보의 회기를 1 올려 종합계획서 단계(`PLAN`) 1회차로 되돌린다(`lib/stage.js`의 `nextTerm`: `goal`, `level`, `start_datetime`, `lastHomework`를 비우고 `duration`은 고른 회당 학습시간으로, `course`는 적어 둔 다음 강좌로 바꾼다). 남기는 양식은 `lib/mentee.js`의 `KEEP_AFTER_TERM`이다. 멘티 설정의 [이 멘티 자료 내려받기]는 그 멘티의 항목만 같은 파일 형식으로 내려받으며, 백업·복원 화면의 [백업 파일로 복원]으로 되살린다.

## 형식을 바꿀 때

필드를 더하는 것은 `version`을 올리지 않아도 된다. 필드의 뜻을 바꾸거나 없애면 `version`을 올리고 `importAll`에 옛 버전 변환을 넣는다. 이 `version`은 파일 형식의 버전이고, 브라우저 DB(IndexedDB)의 버전은 `vault.js`의 `indexedDB.open(DB_NAME, 1)`에 따로 있다(저장소 구조를 바꿀 때만 올리고 `onupgradeneeded`를 함께 고친다).
