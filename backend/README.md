# backend

Spring Boot 업무 백엔드. 화면(Vue)은 이 서비스의 `/api`로만 요청한다.

- Java 21, Spring Boot 4.1, Gradle
- DB: PostgreSQL (`db` 서비스). backend가 쓰는 테이블은 `app_user`(회원)와 `unanswered_question`(답 못 한 질문 모음) 둘이다

## 하는 일

| 기능 | 경로 | 설명 |
| --- | --- | --- |
| 로그인·역할 | `/api/auth/*`, `/api/admin/*` | 멘토(MENTOR), 관리자(ADMIN). 아이디·비밀번호 해시·역할·전자우편과 가입 전 동의 기록만 저장한다. 전자우편은 비밀번호 재설정 주소를 보내는 데만 쓴다. 회원 탈퇴는 계정을 바로 지운다 |
| 양식 스키마 | `GET /api/forms/{formId}` | 저장소의 `forms/*.json`을 그대로 제공한다. 양식 목록을 주는 API는 없다 |
| AI 서버 중계 | `POST /api/qa`, `POST /api/chat`, `/api/drafts/**`, `/api/tools/**` | 로그인한 사용자의 요청을 ai-server로 넘기고 응답을 그대로 돌려준다 |
| 협약 장소 | `GET /api/places`, `GET /api/config` | 장소 목록 파일을 그대로 내주고, 카카오맵 JavaScript 키(공개 키)를 화면에 알려 준다 |
| 서식 파일 | `GET /api/templates/plan?format=docx\|hwpx` | 종합활동계획서의 빈 서식 파일을 내준다. 내용은 화면이 브라우저 안에서 채운다. 서식 폴더에 파일이 없으면 404 |
| 답 못 한 질문 모음 | `GET /api/admin/unanswered`, `GET /api/admin/unanswered/export.csv`, `DELETE /api/admin/unanswered/{id}` | 관리자만. ai-server가 모은 가린 질문 문장을 보고, CSV로 내보내고, 지운다 |

## 저장하지 않는 것

- 실명, 학교, 전화번호. `app_user`에는 `id, username, password_hash, role, email`과 가입 전 동의 기록(`consent_version`: 동의한 문서의 시행일, `consented_at`: 동의한 일시)만 있다.
- 질문, 답변, 보고서 내용. 중계하는 본문은 해석하지도 저장하지도 않는다.
- 예외는 답 못 한 질문 모음이다. ai-server가 가린 질문 문장·분류·문의처·날짜만 `unanswered_question`에 넣는다. 질문한 사람을 알 수 있는 열은 없다.
- 로그에는 `/api` 요청마다 메서드, 경로, 상태 코드, 처리 시간만 남는다(`api-access`). 본문, 쿼리 문자열, 사용자 아이디, 접속 주소는 남기지 않는다. 비밀번호 재설정 로그에도 아이디와 전자우편은 남기지 않는다.

## 로그인 방식

세션 쿠키 로그인이다. 상태를 바꾸는 요청(POST 등)에는 CSRF 토큰이 필요하다.

1. `GET /api/auth/csrf`를 호출하면 `XSRF-TOKEN` 쿠키가 온다.
2. 이후 POST 요청마다 그 값을 `X-XSRF-TOKEN` 헤더에 넣는다. (화면은 `frontend/src/api/client.js`가 넣는다.)

| 경로 | 설명 |
| --- | --- |
| `POST /api/auth/signup` | 멘토 가입. `{"username", "password", "email", "consentVersion", "consents"}`. 아이디는 영문 소문자·숫자·밑줄 4~20자, 비밀번호는 8~72자(72바이트까지라 한글은 24자), 전자우편은 100자까지. `consentVersion`은 화면이 보여 준 문서의 시행일(`YYYY-MM-DD`)이다. `consents`에 `age14`(만 14세 이상 확인), `overseas`(국외 이전 동의), `mentee`(멘티 정보를 적지 않겠다는 이용 수칙 확인)가 모두 없으면 400. 계정 정보의 수집·이용은 동의를 받지 않는다(화면이 알리기만 한다) |
| `POST /api/auth/reset-request` | 비밀번호 찾기. `{"username", "email"}`. 아이디와 가입할 때 적은 전자우편이 맞으면 30분 동안 한 번 쓸 수 있는 재설정 주소(`<APP_BASE_URL>/login?reset=<값>`)를 메일로 보낸다. 맞든 틀리든 응답은 같다(204). 다시 청하면 앞서 보낸 주소는 못 쓴다. 재설정 값은 서버 메모리에만 있어 서버를 다시 띄우면 사라진다. 메일 서버 없이 확인하려면 `RESET_LOG_LINK=true`로 띄워 로그의 `password_reset_link`를 연다(개발용) |
| `POST /api/auth/reset` | 새 비밀번호 정하기. `{"token", "password"}`. 주소가 만료됐거나 이미 썼으면 400. 비밀번호가 바뀌면 그 계정으로 로그인해 둔 세션은 모두 다음 요청에서 끊긴다 |
| `DELETE /api/auth/me` | 회원 탈퇴(동의 철회). 계정을 바로 지우고 로그아웃한다. 다른 기기에 남은 세션은 그 기기의 다음 요청에서 끊긴다(`AccountSessionFilter`: 로그인할 때 세션에 적어 둔 계정 번호가 DB에 없거나 비밀번호 해시가 달라졌으면 세션을 끝낸다). 관리자 계정은 안 된다 |
| `POST /api/auth/login` | 로그인 |
| `GET /api/auth/me` | 로그인한 사용자와 역할 |
| `POST /api/auth/logout` | 로그아웃 |

로그인을 10분 안에 10번 틀리면(같은 아이디 + 같은 접속 주소) 10분 동안 잠기고 429를 돌려준다. 잠긴 동안에는 비밀번호가 맞아도 로그인되지 않는다. 한 접속 주소에서 아이디를 바꿔 가며 20번 틀려도 그 주소가 10분 잠긴다. 실패 기록은 서버 메모리에만 있고 DB와 로그에는 남지 않는다.

관리자 계정은 가입으로 만들 수 없다. `.env`에 `ADMIN_USERNAME`, `ADMIN_PASSWORD`를 넣으면 시작할 때 만들어진다.

오류 응답은 ai-server와 같은 `{"detail": "..."}` 모양이다.

## 실행

```bash
docker compose up -d backend        # db, ai-server도 함께 뜬다. http://localhost:8080
```

curl로 확인하는 예:

```bash
J=cookies.txt
curl -s -c $J -b $J localhost:8080/api/auth/csrf -o /dev/null
T=$(grep XSRF-TOKEN $J | awk '{print $7}')
curl -s -c $J -b $J -X POST localhost:8080/api/auth/signup -H 'Content-Type: application/json' -H "X-XSRF-TOKEN: $T" \
  -d '{"username":"mentor_test1","password":"test-pass-1234","email":"mentor_test1@example.com","consentVersion":"2026-10-11","consents":["age14","overseas","mentee"]}'
curl -s -c $J -b $J -X POST localhost:8080/api/auth/login -H 'Content-Type: application/json' -H "X-XSRF-TOKEN: $T" \
  -d '{"username":"mentor_test1","password":"test-pass-1234"}'
T=$(grep XSRF-TOKEN $J | awk '{print $7}')
curl -s -c $J -b $J -X POST localhost:8080/api/qa -H 'Content-Type: application/json' -H "X-XSRF-TOKEN: $T" \
  -d '{"question":"지각 처리 어떻게 해요?"}'
```

## 테스트

25개다. DB는 메모리 H2, AI 서버는 테스트 안에서 띄우는 가짜 서버를 쓴다. 외부 서비스와 API 키가 필요 없다.

```bash
cd backend && ./gradlew test
```

## 설정 (환경 변수)

| 변수 | 기본값 | 설명 |
| --- | --- | --- |
| `DATABASE_URL`, `DATABASE_USERNAME`, `DATABASE_PASSWORD` | 로컬 PostgreSQL | DB 접속 |
| `AI_SERVER_URL` | `http://localhost:8000` | ai-server 주소 |
| `FORMS_DIR` | `../forms` | 양식 스키마 폴더 |
| `PLACES_FILE` | `../synthetic/places.json` | 협약 장소 목록 파일. docker compose는 `data/places/study_cafes_temp.json`(임시 목록)을 쓴다 |
| `TEMPLATES_DIR` | `../data/templates/2026` | 종합활동계획서 서식 파일(docx, hwpx)을 두는 폴더. 저장소에 올리지 않는 자료다 |
| `KAKAO_MAP_JS_KEY` | 없음 | 카카오맵 JavaScript 키. 비어 있으면 화면이 지도 없이 장소 목록만 보여 준다 |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | 없음 | 둘 다 있으면 관리자 계정 생성. 비밀번호는 8자 이상 |
| `MAIL_HOST`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD` | 호스트 없음, 포트 587 | 비밀번호 재설정 메일을 보내는 SMTP 서버. `MAIL_HOST`가 비어 있으면 메일을 보내지 않는다. 연결·응답 시간 제한은 5초 |
| `MAIL_FROM` | 없음 | 메일의 보내는 사람 |
| `APP_BASE_URL` | `http://localhost:3000` | 재설정 주소의 앞부분(화면 주소) |
| `RESET_LOG_LINK` | `false` | `true`면 재설정 주소를 로그에 찍는다. 개발용이며 운영에서는 켜지 않는다 |
| `SESSION_COOKIE_SECURE` | `false` | HTTPS로 배포할 때 `true` |

## 배포 전에 할 일

- `SESSION_COOKIE_SECURE=true`, DB 비밀번호 교체
- 메일 서버(`MAIL_*`)와 `APP_BASE_URL`을 넣는다. 없으면 비밀번호 찾기 메일이 가지 않는다.
- 로그인 실패 제한은 접속 주소(`remoteAddr`)를 기준으로 센다. docker compose에서는 frontend(nginx)가 넘겨주는 접속 주소를 쓰도록 `SERVER_FORWARD_HEADERS_STRATEGY=native`로 띄운다. 앞에 프록시나 로드밸런서를 더 두면 모든 사용자가 같은 주소로 보이므로 그 구성에 맞춰 다시 맞춰야 한다.
- 가입과 재설정 요청, AI를 부르는 요청의 횟수 제한은 backend가 아니라 frontend의 nginx(`frontend/nginx.conf`)가 건다: 가입과 재설정 요청은 접속 주소마다 분당 10건, `/api/qa`·`/api/chat`·`/api/drafts/`는 로그인 세션마다 분당 30건. backend에 직접 닿는 요청에는 이 제한이 없다.
- 세션, 로그인 실패 기록, 비밀번호 재설정 값은 서버 메모리에 있다. 서버를 다시 띄우면 로그인이 풀리고, 서버를 여러 대로 늘리려면 세션 저장소가 필요하다.
