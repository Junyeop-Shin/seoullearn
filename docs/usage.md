# 실행과 API 안내

설치, 평가 실행, 화면과 API 사용법을 모은 참고 문서다. 프로젝트 소개는 저장소의 `README.md`, 구조와 데이터 처리는 `docs/architecture.md`에 있다. 아래 경로는 모두 저장소 루트 기준이다.

## 구조

```
ai-server/            Python AI 서버 (FastAPI)
  app/
    config.py         .env 설정 (LLM·임베딩 교체는 여기서)
    llm.py            LLM·임베딩 제공자, 요청 한도 대기·재시도, 응답 캐시
    corpus.py         문서 → 청크 (정리한 마크다운 / 원본 PDF)
    retrieval.py      벡터, BM25, 하이브리드(RRF), 용어집 질의 확장
    guard.py          아동 안전 신호 감지, 개인정보 가리기
    qa.py             검색 → 답변 생성 → 근거·문의처
    pipelines.py      비교할 RAG 설정 목록
    forms/            양식 엔진, 활동보고서·종합계획서·완료보고서 훅, 사전 연락, 목차 파서, 주차별 계획, 인계 요약, 정서·가정·건강 문장 거르기
    router.py         의도 분류 라우터 (LangGraph: 가드 → 규칙 → LLM → qa/report/plan/calc)
    inquiry.py        문의 초안 (정해진 틀, LLM 미사용)
    allowance.py      활동비 계산 (규칙 함수)
    unanswered.py     답 못 한 질문 모음 (기본 꺼짐)
    prompts.py        prompts/, templates/의 파일 읽기
    vector_store.py   pgvector 벡터 저장소
    main.py           API (/health, /qa, /chat, /drafts/…, /tools/…)
  evaluation/
    run_eval.py       평가 실행
    judge.py          LLM 채점 (0~2점)
    metrics.py        지표 계산
    report.py         설정별 비교표
    intent_eval.py    의도 분류 측정
    report_eval.py    보고서 초안 평가
  tests/              오프라인 테스트 (API 키 불필요)
frontend/             Vue 3 화면: 멘티별 단계 화면(사전 연락, 종합계획서①·②, 활동보고서, 완료보고서, 인계 요약), 매뉴얼 질문과 도구, 백업·복원 (frontend/README.md)
backend/              Spring Boot 업무 백엔드: 가입·로그인·비밀번호 재설정·역할, 양식 스키마 API, 장소 목록, AI 서버 중계 (backend/README.md)
data/                 RAG 원본 문서 (data/README.md)
eval/                 평가셋, 평가 결과, 리포트
forms/                보고서 양식 스키마 (여섯 개)
prompts/              양식 초안 프롬프트
templates/            서버가 쓰는 문구 템플릿 (사전 연락)
synthetic/            가상 멘티 데이터
scripts/              데이터 검증, 유출 검사(check_no_leak.py), 재측정(measure.sh), 브라우저 점검(e2e_demo.mjs)
docs/                 개발 지침(BUILD_GUIDE.md), 업무 흐름, 아키텍처, 결과 문서
CLAUDE.md             Claude Code 작업 규칙
```

## 처음 설정

1. `.env.example`을 `.env`로 복사하고 `OPENAI_API_KEY`를 넣는다. 답변 모델의 기본값은 OpenAI `gpt-4.1-mini-2025-04-14`이고 `LLM_PROVIDER`, `LLM_MODEL`로 바꾼다. (Gemini를 쓰려면 `.env.example`의 주석을 따라 제공사와 키를 바꾼다. AI 제공사를 바꾸면 개인정보 처리방침 `frontend/src/lib/privacy.js`의 국외 이전 표와 시행일도 함께 고친다.)
2. 활동가이드 원본 PDF를 `data/raw/`에 넣는다 (PDF 기본형 비교용, Git에는 올라가지 않음).
3. 이미지를 만들고 테스트를 돌린다.

```bash
docker compose build
docker compose run --rm ai-server python -m unittest discover -s tests -v
```

처음 벡터 검색을 실행할 때 임베딩 모델을 내려받는다(기본 모델 `dragonkue/multilingual-e5-small-ko-v2`는 약 0.5GB, 비교용 대형 모델은 더 크다). 한 번 받으면 `hf-cache` 볼륨에 남는다.

`.env`에서 읽는 값은 아래와 같다. 메일 값은 `.env.example`에 줄이 없으므로 쓰려면 `.env`에 직접 더한다(`docker-compose.yml`이 backend로 넘긴다).

| 변수 | 쓰임 | 기본값 |
| --- | --- | --- |
| `LLM_PROVIDER`, `LLM_MODEL`, `OPENAI_API_KEY` | 답변·초안을 만드는 LLM | `openai`, `gpt-4.1-mini-2025-04-14` |
| `JUDGE_PROVIDER`, `JUDGE_MODEL` | 평가 채점 LLM. 개선 전후를 비교하는 동안 바꾸지 않는다 | `openai`, `gpt-5.4-mini-2026-03-17` (`config.py`의 기본값도 같다) |
| `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL` | 임베딩(로컬 모델). 바꾸면 다시 색인한다 | `local`, `dragonkue/multilingual-e5-small-ko-v2` |
| `RERANKER_MODEL`, `RERANK_POOL` | `md_hybrid_glossary_rerank` 설정에서만 쓰는 리랭커 | `BAAI/bge-reranker-v2-m3`, `20` |
| `VECTOR_BACKEND`, `POSTGRES_PASSWORD` | 벡터 색인 위치(`pgvector` 또는 `file`)와 DB 비밀번호 | `pgvector`(docker compose. Docker 없이 돌리면 `file`), 개발용 값 |
| `TOP_K`, `LLM_RPM` | 검색해 올 청크 수, LLM 분당 호출 상한 | `5`, `30` |
| `LLM_CACHE` | 평가 실행의 LLM 응답 캐시. API 서버는 이 값과 상관없이 저장하지 않는다 | `on` |
| `QA_PIPELINE`, `QA_CORPUS` | API 서버가 쓰는 RAG 설정과 코퍼스 | `md_hybrid_glossary`, `v2` |
| `UNANSWERED_LOG` | 답 못 한 질문 모음 | `off` |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | 둘 다 넣으면 backend가 시작할 때 관리자 계정을 만든다 (비밀번호 8자 이상) | 비어 있음 |
| `SESSION_COOKIE_SECURE` | HTTPS로 배포할 때 `true` | `false` |
| `KAKAO_MAP_JS_KEY` | 협약 장소 지도의 카카오맵 JavaScript 키 | 비어 있음 (지도 없이 목록만) |
| `MAIL_HOST`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` | 비밀번호 재설정 메일을 보내는 SMTP 서버. `MAIL_HOST`가 비어 있으면 메일을 보내지 않는다 | 비어 있음, 포트 `587` |
| `APP_BASE_URL` | 재설정 메일에 넣는 화면 주소의 앞부분 | `http://localhost:3000` |
| `RESET_LOG_LINK` | 개발용. `true`면 메일 서버 없이 확인하도록 재설정 주소를 backend 로그에 찍는다(`password_reset_link`). 운영에서는 켜지 않는다 | `false` |

Docker 없이 할 때:

```bash
cd ai-server
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## 평가 실행 순서

호출 비용을 아끼기 위해 **검색만 측정(LLM 호출 없음) → 답변 측정 → 채점** 순서로 간다. 평가 실행에서는 같은 질문·같은 모델의 응답이 `.cache/llm_cache.jsonl`에 남아 다시 돌려도 호출하지 않는다(`LLM_CACHE=off`로 끌 수 있다).

```bash
# 1) 검색만 측정: API 호출 0회
docker compose run --rm ai-server python -m evaluation.run_eval --config pdf_vector --corpus v1 --retrieval-only
docker compose run --rm ai-server python -m evaluation.run_eval --config md_vector --corpus v1 --retrieval-only
docker compose run --rm ai-server python -m evaluation.run_eval --config md_hybrid --corpus v1 --retrieval-only

# 1-1) 임베딩 모델 비교: 같은 설정을 bge-m3로 한 번 더 (기본 모델이 거의 같으면 가벼운 쪽을 쓴다)
docker compose run --rm ai-server python -m evaluation.run_eval --config md_vector --corpus v1 --retrieval-only --embedding-model BAAI/bge-m3
docker compose run --rm ai-server python -m evaluation.run_eval --config md_hybrid --corpus v1 --retrieval-only --embedding-model BAAI/bge-m3
docker compose run --rm ai-server python -m evaluation.run_eval --config md_hybrid --corpus v1 --retrieval-only --embedding-model intfloat/multilingual-e5-large-instruct

# 2) 답변까지 측정: 문항당 1회 호출 (72회). --order-seed 1처럼 주면 검색된 자료의 순서를 섞어 다시 잰다
docker compose run --rm ai-server python -m evaluation.run_eval --config md_hybrid --corpus v1

# 3) 채점: 문항당 1회 호출 (72회)
docker compose run --rm ai-server python -m evaluation.judge eval/runs/<2번 결과>.jsonl

# 4) 비교표
docker compose run --rm ai-server python -m evaluation.report eval/runs/*.summary.json

# 5) 저장된 응답만으로 다시 재기: API 호출 0회. 프롬프트를 건드리지 않은 변경(답변 후처리, 지표)을 잴 때
docker compose run --rm ai-server python -m evaluation.run_eval --config md_hybrid_glossary --corpus v2 --cache-only
#    응답이 없는 문항은 지표에서 빠지고 요약의 cache_miss에 적힌다. 그 문항만 불러 채운 뒤 5)를 다시 돌린다
docker compose run --rm ai-server python -m evaluation.run_eval --config md_hybrid_glossary --corpus v2 --ids Q019,Q044
#    채점도 같다. 저장된 채점이 없는 문항은 채점하지 않고 judge_cache_miss에 적는다
docker compose run --rm ai-server python -m evaluation.judge eval/runs/<결과>.jsonl --cache-only
```

먼저 `--limit 5`로 짧게 돌려 응답 형식과 한도를 확인한 뒤 전체를 돌린다. 429 오류가 잦으면 `.env`의 `LLM_RPM`을 낮춘다.

### 비교할 설정 (pipelines.py)

| 설정 | 내용 |
| --- | --- |
| pdf_vector | 기본형: 원본 PDF 고정 길이 청크 + 벡터 검색 |
| pdf_bm25 | 원본 PDF + BM25 (참고) |
| md_vector | 정리한 섹션 문서 + 벡터 검색 |
| md_bm25 | 정리한 섹션 문서 + BM25 (참고) |
| md_hybrid | 섹션 문서 + 벡터·BM25 하이브리드 |
| md_hybrid_glossary | 하이브리드 + 용어집 질의 확장 (API 서버 기본값) |
| md_hybrid_glossary_rerank | 위 설정 + 상위 20개를 cross-encoder 리랭커로 다시 정렬 (`RERANKER_MODEL`) |

리랭커는 첫 번째 결과 적중률을 크게 올리지만 CPU에서는 질문 하나에 10초 안팎이 걸린다. 수치는 `eval/reports/improvement_1b.md` 참고.

코퍼스 `v1`은 매뉴얼만, `v2`는 매뉴얼 + 효력 중인 공지다.

### 지표

| 구분 | 지표 | 의미 |
| --- | --- | --- |
| 검색 | hit@k, recall@k, MRR | 정답 근거가 상위 k개 안에 들어왔는가 |
| 판단 | answerable_acc | 답할 수 있음/일부/없음을 맞혔는가 |
| 판단 | fabrication_rate ↓ | 답이 없는 질문에 답했다고 한 비율 (지어내기 위험) |
| 판단 | over_refusal_rate ↓ | 답이 있는데 못 한다고 한 비율 |
| 연결 | route_acc, safety_route_ok | 문의처를 맞혔는가, 아동 안전 질문을 즉시 연결했는가 |
| 인용 | citation_precision | 답변에 단 근거가 실제 정답 근거인가 |
| 공지 | change_noted_rate | 매뉴얼을 바꾼 공지가 근거일 때 답변이 바뀐 점을 밝혔는가 (v2, 낱말 검사) |
| 채점 | correctness_avg, fully_correct | LLM 채점 점수 (0~2) |

## 화면 실행

```bash
docker compose up -d frontend ai-server     # backend, db도 함께 뜬다
# http://localhost:3000 에서 멘토 계정을 만들고 시작한다
```

배포하지 않은 로컬 시제품이다. 가입은 두 단계다: 가입 전 안내와 동의 다음에 아이디·이메일·비밀번호를 적는다. 계정 정보의 수집·이용은 동의를 받지 않고 안내만 하며, 체크하는 것은 셋이다(만 14세 이상 확인, 개인정보의 국외 이전 동의, 멘티의 개인정보를 적지 않겠다는 이용 수칙 확인). 가입하면 멘토 설정이 먼저 열린다.

비밀번호를 잊었으면 로그인 화면에서 아이디와 이메일을 적어 재설정 주소를 메일로 받는다. 주소는 30분 동안 한 번만 쓸 수 있고, 아이디와 이메일이 가입 정보와 맞든 틀리든 화면의 응답은 같다. 메일은 위 표의 `MAIL_*` 값을 넣어야 나간다. 비밀번호를 재설정하거나 회원 탈퇴를 하면 그 계정으로 다른 기기에 로그인해 둔 세션도 다음 요청에서 끊긴다.

요청 제한은 `frontend/nginx.conf`에 있다. AI를 부르는 요청(`/api/qa`, `/api/chat`, `/api/drafts/`)은 로그인 세션마다 분당 30건, 가입과 재설정 요청은 접속 주소마다 분당 10건이고(둘이 한도를 함께 쓴다), 넘으면 429를 돌려준다. 한꺼번에 몰리는 요청은 AI 10건, 재설정 10건, 가입 40건까지 바로 받는다(`burst`). 로그인은 backend가 따로 제한한다(같은 아이디와 접속 주소로 10분 안에 10번 틀리면 10분 동안 잠근다).

화면 주소는 아래와 같다 (`frontend/src/router/index.js`).

| 주소 | 화면 |
| --- | --- |
| `/login`, `/privacy` | 로그인·가입·비밀번호 재설정, 개인정보 처리방침 (로그인 전에도 본다) |
| `/` | 매뉴얼 질문 |
| `/mentees`, `/mentees/new` | 내 멘티, 멘티 등록 |
| `/mentees/:alias` | 멘티의 단계 화면 (사전 연락 → 종합계획서 → 활동보고서 → 완료보고서) |
| `/mentees/:alias/manage` | 멘티 설정 |
| `/mentees/:alias/report/:no?`, `/mentees/:alias/completion`, `/mentees/:alias/handover` | 활동보고서, 완료보고서, 멘토 교체 인계 요약 |
| `/schedule`, `/ieumdan`, `/places` | 오프라인 일정·장소, 이음단 연락처, 협약 장소 |
| `/allowance`, `/bonding`, `/extension` | 활동비 계산, 친화·성장활동, 시간확대 요건 확인 |
| `/settings`, `/vault` | 멘토 설정, 백업·복원 |
| `/admin/unanswered` | 답 못 한 질문 (관리자만) |

브라우저로 화면을 끝까지 눌러 보는 점검은 `scripts/e2e_demo.mjs`다(실행 방법은 파일 머리의 주석). 실제 LLM을 부르므로 꼭 필요할 때만 돌린다. 화면 구성과 단계는 `docs/workflow.md`, 화면 시연 순서는 `docs/demo_scenario.md`, 작성 시간 기록표는 `docs/time_measurement.md`, 포트폴리오용 RAG 결과는 `docs/rag_results.md`에 있다.

## API 실행

화면이 쓰는 입구는 backend의 `/api`다. 화면은 같은 출처의 `http://localhost:3000/api`로 요청하고 nginx가 backend로 넘긴다. backend의 포트(`localhost:8080`)는 이 PC에서만 열려 curl로 직접 부를 수 있다(nginx의 요청 제한은 걸리지 않는다). backend는 로그인한 사용자의 `/api/qa`, `/api/chat`, `/api/drafts/**`, `/api/tools/**` 요청을 본문 그대로 ai-server로 넘긴다. backend가 직접 답하는 것은 아래와 같다. 로그인 방법과 curl 예시는 `backend/README.md` 참고.

| 경로 | 내용 |
| --- | --- |
| `GET /api/auth/csrf`, `POST /api/auth/signup`, `POST /api/auth/login`, `POST /api/auth/logout` | CSRF 토큰, 가입(`username`, `password`, `email`, `consentVersion`, `consents`: `age14`·`overseas`·`mentee` 모두 필요), 로그인, 로그아웃 |
| `GET /api/auth/me`, `DELETE /api/auth/me` | 로그인한 계정, 회원 탈퇴(계정을 바로 지운다. 관리자 계정은 탈퇴할 수 없다) |
| `POST /api/auth/reset-request`, `POST /api/auth/reset` | 비밀번호 재설정 메일 요청(`username`, `email`), 새 비밀번호 정하기(`token`, `password`) |
| `GET /api/forms/{formId}` | 양식 스키마 하나 (양식 목록을 주는 API는 없다) |
| `GET /api/places`, `GET /api/config` | 협약 장소 목록, 화면 설정(카카오맵 키) |
| `GET /api/templates/plan?format=docx\|hwpx` | 종합계획서② 서식 파일. 서버에 서식이 없으면 404 |
| `GET /api/admin/unanswered`, `GET /api/admin/unanswered/export.csv`, `DELETE /api/admin/unanswered/{id}` | 답 못 한 질문 모음 (관리자만) |

아래는 ai-server를 직접 부르는 방법이다. ai-server의 포트(8000)는 이 PC에서만 열리고 로그인 검사가 없다. 화면이 보내는 요청은 브라우저에서 등록한 멘티·멘토 이름을 자리표시로 가린 뒤에 나가지만(`frontend/src/lib/nameMask.js`), 직접 부를 때는 그 단계가 없고 서버의 가드만 돈다.

```bash
docker compose up
curl -X POST localhost:8000/qa -H "Content-Type: application/json" -d '{"question": "지각 처리 어떻게 해요?"}'
```

요청 본문은 `{"question": "..."}`(2~1000자)이고, 응답 필드는 `answer`, `answerable`(`yes`·`partial`·`no`), `route`, `route_info`, `citations`, `sources`, `changed_notices`, `pii_masked`, `safety`, `inquiry_draft`, `inquiry_contact`다. `GET /health`는 지금 쓰는 RAG 설정, 코퍼스, LLM 이름을 돌려준다.

질문 원문은 서버 로그에 남기지 않는다. 전화번호·이메일·주민등록번호·학교명과 '○○○ 학생' 꼴의 이름은 LLM에 보내기 전에 가린다. API 서버는 LLM 응답을 디스크에 저장하지 않는다(평가 실행만 `.cache/llm_cache.jsonl`을 쓴다).

입력 본문이 로그, DB, 캐시 어디에도 남지 않는지는 아래로 확인한다. 가상 회차 기록으로 `/api/qa`와 `/api/chat`을 10번, 활동보고서 초안을 3번, 인계 요약을 1번 호출한 뒤 세 곳(컨테이너 로그, DB 전체, 캐시 폴더)을 뒤진다. 실제 LLM을 15번 안팎 부른다. 기능을 추가할 때마다 다시 돌린다.

```bash
docker compose up -d backend
python scripts/check_no_leak.py
```

문의처가 이음단이면 안내 문구(`route_info`)만 돌려준다. 이음단은 자치구마다 카카오톡 채널이 달라서, 바로가기는 화면이 자치구별 목록(`frontend/public/data/eumdan_channels.json`)에서 만든다.

```bash
curl -X POST localhost:8000/qa -H "Content-Type: application/json" \
  -d '{"question": "보고서 승인이 안 나요"}'
```

답을 다 못 했을 때(`answerable`이 `partial`·`no`)는 문의처에 보낼 글 초안 `inquiry_draft`와 연락 방법 `inquiry_contact`를 함께 돌려준다. 초안은 정해진 틀로 만들고 LLM을 부르지 않는다. 아동 안전 경로에서는 초안을 만들지 않는다.

`citations`는 근거로 쓴 자료의 이름표 목록이고, `sources`는 같은 이름표와 본문(`[{cite, text}]`)이다. 그 절에 적용 범위 표시(`<!-- scope: … -->`, 형식은 `data/README.md`)가 있으면 `scope`가 함께 오고, 화면이 근거 이름표 아래에 "적용 범위: …"로 보여 준다. 이 글은 검색과 모델에 주는 자료에는 넣지 않는다. 활동가이드의 이름표에는 문서 이름이 들어간다: `활동가이드 p.57 친화·성장 활동 프로그램 > 활동 혜택`. 공지는 `공지 「제목」 절 제목`, 지난 공고는 `지난 공고 「제목」 절 제목`이다. `changed_notices`는 근거로 쓴 활동가이드 내용을 바꾼 공지의 제목이다(답변이 그 공지를 근거로 쓰지 않았을 때만. 문서 머리말의 `supersedes`로 규칙이 찾는다. 공지가 `supersedes`에 `doc_id:쪽`으로 쪽을 적었으면 그 쪽의 자료를 근거로 썼을 때만 나온다).

지난 공고(만료됐지만 매년 반복되는 공고)를 근거로 쓴 답은 `answer`의 첫머리에 규칙이 안내를 붙인다: "아래는 지난 공고(「제목」) 기준의 내용입니다. 올해 공고는 운영사무국 공지에서 새로 확인해 주세요." 효력 중인 자료와 섞어 인용했으면 "아래 답변의 일부는 …"으로 시작한다. 답변에 이미 '지난 공고'라는 말이 있거나 `answerable`이 `no`이면 붙이지 않는다. 지난 공고만으로 답했으면 `answerable`을 `yes`로 두지 않고 `partial`로 바꾸며 `route`가 비어 있으면 운영사무국을 넣는다.

벡터 색인은 `db` 서비스(PostgreSQL + pgvector)의 `rag_chunks` 테이블에 둔다. 매뉴얼·공지 청크만 들어가고 멘티 관련 데이터는 저장하지 않는다. 평가와 테스트는 DB 없이 `.npy` 파일 방식으로 돈다(`VECTOR_BACKEND=file`). 두 방식의 결과가 같은지는 아래로 확인한다.

```bash
docker compose run --rm ai-server python /project/scripts/compare_vector_backends.py
```

### 보고서 초안 (/drafts)

양식 엔진(`app/forms/`)이 `forms/<form_id>.json` 스키마와 멘토 입력으로 초안을 만든다. 서버에는 아무것도 저장하지 않는다. `/drafts/{form_id}`의 요청 본문은 `{"inputs": {필드 key: 값}, "extra": {…}}`이고, 전용 경로(`pre_contact`, `course_outline`, `course_outline_image`, `weekly_plan`, `handover_summary`)는 표에 적은 값을 받는다.

| 경로 | 내용 | LLM |
| --- | --- | --- |
| `POST /drafts/activity_report` | 활동보고서 정리. 진행하지 못한 회차(임박취소·무단결석·인정결석) 처리, 제출·증빙 안내. 화면은 칸의 글을 줄마다 이름표를 붙여 보내고 `extra.keep_lines`로 줄 구성을 지켜 달라고 한다. `extra.only`가 빈 목록이면 AI를 부르지 않는다(저장). `extra.duration`이 `120`이면 진행시간 검사와 연장 안내를 시간확대(120분·8회차) 기준으로 한다 | 멘토가 쓴 사실을 문장으로 다듬기만 |
| `POST /drafts/pre_contact` | 사전 연락 문자 문구. 문구는 `templates/pre_contact.md`. `mode`(온라인·오프라인)를 받고, `subject`를 주면 과목이 들어간다 | 쓰지 않음 |
| `POST /drafts/course_outline` | 붙여 넣은 강의 목차(`text`) → 강 목록(`lectures`, `unparsed`, `warnings`, `error`). 재생 시간 줄이 되풀이되는 목차는 시간 줄로 강의를 가르고, 번호가 없으면 순서대로 붙인다(`auto_no`) | 규칙으로 못 읽은 줄만 |
| `POST /drafts/weekly_plan` | 주차별 계획. `lectures`(목차 파서 결과), `done`, `sessions`(회차 수, 기본 16), `pace`, `start_date`, `exams`, `breaks`를 받는다. 배분은 규칙 함수. `per_week`(일주일에 몇 강씩) 또는 `target`(이번 회기에 들을 강 수)을 줄 수 있다 | 회차별 멘토링 내용 문장만 (상담 문장은 만들지 않는다) |
| `POST /drafts/plan_initial` | 종합계획서① 초안 (플랫폼 입력용 문자 정리, 수정 불가 경고) | 학습목표·학생진단만 |
| `POST /drafts/plan_file` | 종합계획서② 정리 (서식 항목 순서). 화면의 저장은 `only: []`라 AI를 부르지 않는다 | 화면에서는 쓰지 않음 |
| `POST /drafts/course_outline_image` | 강의 목록 이미지 한 장(`image`: data URL, 약 0.9MB 이하)에서 강의 줄을 옮겨 적는다. 돌려주는 값 `{text, lines, error}` | 이미지 읽기 |
| `POST /drafts/completion_report` | 완료보고서 초안. 수행 리스트·통계는 규칙, 감성케어 칸은 멘토 입력만. `extra.duration`이 `120`이면 8회차를 한 회기로 본다 | 멘토링 내용·성취도·멘티 요청사항 |
| `POST /drafts/handover_summary` | 멘토 교체 인계 요약. `reports`(활동보고서 초안들, 40개까지)를 받는다. 허용 항목 네 가지만, 항목마다 출처 칸만 모아 따로 질의 | 항목별 요약 |

- 화면(활동보고서, 종합계획서①·②)은 멘토가 적은 글을 AI로 다듬지 않는다(2026-10-11에 없앰). 아래의 다듬기 동작은 서버 엔진에 남아 있지만 화면은 쓰지 않는다. `only`를 직접 지정한 요청과 보고서 초안 평가(`evaluation.report_eval`)에서만 쓰인다.
- 필드의 `source`에 따라 처리가 갈린다: `user`는 입력 그대로, `placeholder`는 `[멘티명]` 같은 자리표시, `derived`는 규칙 계산, `user_text`는 다듬기, `llm_draft`는 초안.
- 개인정보 칸에 입력이 오면 버리고 경고한다. 5점 척도, 시간, 회차, 날짜 계산은 LLM에 맡기지 않는다.
- LLM이 쓴 문장에 입력에 없는 숫자가 있으면 그 문장을 빼고 경고한다.
- `extra.only`: LLM에 맡길 항목의 key 목록. 빈 목록이면 LLM을 부르지 않고 멘토가 적은 글을 그대로 정리한다(간단 모드). 한 항목만 넣으면 그 항목만 다시 만든다.
- `extra.memo`: 멘토가 적은 글(필드 key별). `llm_draft` 칸이라도 메모가 있으면 초안을 새로 쓰지 않고 그 글만 다듬는다.
- 다듬기와 초안은 따로 묻는다: 다듬기 항목에는 `[참고 입력]`을 주지 않고, 초안 항목에만 준다. 여러 줄이거나 줄 머리에 표시(`(1)`, `(과목역량)`, 시각)가 있는 글은 본문만 번호를 붙여 보내고 표시는 규칙으로 다시 붙인다. 양식 필드의 `slot_marks`는 초안을 자리마다 받아 붙일 표시다.
- 다듬은 줄에 입력에 없는 숫자가 있거나 숫자·영문 낱말이 빠졌으면 그 줄은 멘토가 쓴 글로 되돌리고 `warnings`로 알린다. 활동보고서·종합계획서·완료보고서의 정서·가정·건강 문장은 LLM에 보내기 전에 뺀다.
- 교과과정으로 채우기와 오프라인 일정·장소 문구는 서버를 쓰지 않는다 (`frontend/src/lib/curriculum.js`, `frontend/src/lib/schedule.js`). `extra.curriculum_lines`: 화면에서 만든 주차별 커리큘럼 줄. `extra.rounds`: 회기의 회차 수(종합계획서②의 기간 계산).
- 프롬프트는 `prompts/`의 파일에서 읽는다. 입력에 아동 안전 신호가 있으면 LLM을 부르지 않고 운영사무국(즉시) 안내를 `warnings`로 돌려준다.
- 응답: `draft`(필드별 값), `missing_questions`(되물을 항목), `warnings`, `reminders`(제출·증빙 안내), `pii_masked`, `form_id`, `error`(LLM 출력 형식 오류, 없으면 `null`), `text`(종합계획서②만: 서식 항목 순서로 정리한 글). 서버가 가린 자리표시(`[이름]`, `[학교명]` 등)는 초안에 남기지 않고 뺀다.
- LLM을 쓸 수 없으면 503을, 양식과 모양이 다른 입력이면 422를, 없는 양식이면 404를 돌려준다. 목차 읽기와 주차별 계획은 LLM 없이 규칙으로 만든 결과와 `warnings`를 돌려준다.
- 양식 파일은 여섯 개다: `activity_report`, `completion_report`, `handover_summary`, `plan_file`, `plan_initial`, `pre_contact`. `fields`가 있는 새 양식은 `forms/`에 JSON 파일을 추가하면 `/drafts/<form_id>`로 바로 쓸 수 있다. 양식별 특수 처리는 `hooks_*.py`의 훅으로 분리한다. 친화·성장활동 기록(`/bonding`)과 시간확대 요건 확인(`/extension`)은 양식 엔진을 쓰지 않는 화면이다.

```bash
docker compose run --rm ai-server python -m evaluation.report_eval [--judge]   # 초안 평가 (eval/report_eval/cases.json)
```

### 활동비 계산기

활동가이드 4-1·4-2(p.41~47)의 기준을 규칙 함수로 옮겼다 (`app/allowance.py`). RAG와 LLM을 쓰지 않는다.

- `POST /tools/allowance`: 유형(`mode`), 회차 수(`normal`·`no_show`·`late_cancel`), 가산금 구간(`stage`, 1~6), 고학년지도(`senior`)·취약계층지원(`vulnerable`) 가산금, 회차당 시간(`hours`, 시간확대면 2)으로 추정 금액과 내역을 돌려준다. 달마다의 유효 진행 횟수(`monthly_valid`)를 넣으면 구간이 언제 오르는지 보여 준다(온라인).
- `POST /tools/allowance_month`: 여러 멘티의 한 달치를 한 번에 계산한다. 요청은 `groups`(멘티 한 명이 한 줄: `mode`, `hours`, `normal`, `no_show`, `late_cancel`, `senior`), `stage`, `vulnerable`뿐이고 이름은 받지 않는다. 유효 진행 횟수는 멘티 구분 없이 온라인 멘토링의 정상 진행 회차를 더해 센다.
- 시간확대(2시간) 회차의 무단결석·임박취소는 1시간분으로 잡고 그렇게 알린다(활동가이드 p.36: 멘토 단독 접속은 120분 그룹도 60분만 인정. 2시간분 지급 문구는 활동가이드에 없다). 결석·취소·친화활동·봉사형처럼 조건이 붙은 금액 질문은 계산기가 답하지 않고 매뉴얼 검색으로 보낸다.
- 화면(`/allowance`)은 저장해 둔 활동보고서의 진행일과 회차 상태로 그 달의 멘티별 회차 수를 채운다(`frontend/src/lib/allowance.js`): 출석·지각은 정상 진행, 무단결석은 기본수당만, 임박취소(온라인)는 준비수당만, 인정결석은 금액에 넣지 않는다. 고학년지도 가산금은 수강 강좌 이름의 학습사이트로 짐작해 표시하고 멘토가 고친다. 장기활동 가산금 구간은 과거 이력이 있어야 알 수 있어 멘토가 고르고, 고른 값은 브라우저에 기억한다.
- `/chat`에서 "시간당 얼마" 같은 금액 질문이 오면 검색 대신 이 함수로 답한다 (`intent`가 `calc`).

```bash
curl -X POST localhost:8000/tools/allowance_month -H "Content-Type: application/json" \
  -d '{"groups": [{"mode": "온라인", "hours": 1, "normal": 4, "no_show": 0, "late_cancel": 0, "senior": false}], "stage": 1, "vulnerable": false}'
```

- 금액은 추정값이다. 실제 지급액은 승인 결과와 운영사무국 정산에 따른다.

### 협약 장소 지도

오프라인 멘토링 장소를 자치구별로 찾아보는 화면이다 (`/places`). 장소는 직접 예약하지 않고 이음단에 요청한다.

- 장소 목록은 backend가 파일에서 읽어 내준다 (`GET /api/places`, `PLACES_FILE`). docker compose에서는 `data/places/study_cafes_temp.json`을 쓴다. **임시로 넣은 스터디카페 150곳(자치구마다 6곳, 카카오맵 장소 검색으로 찾음)이며 실제 협약 장소가 아니다.** 자료의 `sample`이 참이면 화면이 `notice` 문구로 그 사실을 알린다. docker 없이 실행하거나 테스트할 때의 기본값은 지어낸 장소 12곳(`synthetic/places.json`)이다. 실제 목록을 받으면 `PLACES_FILE`이 가리키는 파일만 바꾼다.
- 지도는 카카오맵이다. `.env`의 `KAKAO_MAP_JS_KEY`에 JavaScript 키를 넣고, 카카오 개발자 사이트의 플랫폼 > Web에 화면 주소(`http://localhost:3000`)를 등록해야 뜬다.
- 키가 없거나 주소가 등록되지 않았으면 지도 없이 목록과 '카카오맵 열기' 링크만 보여 준다.
- 카카오에는 장소 이름과 좌표만 전달된다. 멘티·멘토 정보는 보내지 않는다.

### 답 못 한 질문 모음

매뉴얼로 답하지 못한 질문(`answerable`이 `no`·`partial`)을 모아 운영 측의 매뉴얼 보완 자료로 쓰는 기능이다 (`app/unanswered.py`).
**기본은 꺼져 있다.** 꺼져 있으면 서버는 질문을 어디에도 저장하지 않는다. 운영 기관과 협의한 뒤 `.env`에 `UNANSWERED_LOG=on`을 넣어 켠다.

켜면 이렇게 동작한다.

- 저장하는 것: 가드로 가린 질문 문장, 분류, 문의처, 날짜(일 단위). 누가 물었는지(아이디, 접속 주소, 시각)는 저장하지 않는다.
- 저장하지 않는 질문: 아동 안전 신호가 있는 것, 정서·가정·건강·성적 이야기가 든 것, 150자를 넘는 것(상황 설명일 가능성이 높다).
- 관리자(ADMIN)만 `GET /api/admin/unanswered`, `/api/admin/unanswered/export.csv`로 보고, 항목을 지울 수 있다(화면은 `/admin/unanswered`). 관리자 계정은 `.env`의 `ADMIN_USERNAME`, `ADMIN_PASSWORD`로만 만든다.
- 켜면 가린 질문 문장을 서버에 저장하게 되므로 개인정보 처리방침(`frontend/src/lib/privacy.js`)의 처리 항목에 그 항목을 더하고 시행일을 고친다.
- 모인 질문에 운영 측이 답을 달아 문서로 만들면(`data/notice/`의 공지나 FAQ 형식), 그 문서가 다시 RAG 자료가 되어 같은 질문에 답할 수 있게 된다.

### 의도 분류 라우터 (/chat)

`POST /chat`은 말의 의도를 나눠 처리한다(LangGraph, `app/router.py`). 안전 가드가 먼저 보고, 규칙(키워드)으로 분류한 뒤 애매할 때만 LLM을 부른다.

| intent | 처리 |
| --- | --- |
| qa | `/qa`와 같은 답변, 근거, 문의처, 문의 초안 |
| report | '활동보고서 작성' 화면 안내와 거기서 입력할 항목 목록 |
| plan | '종합계획서 작성' 화면 안내와 입력할 항목 목록 |
| calc | 활동비 계산기(규칙 함수)의 답. 검색도 LLM 호출도 하지 않는다 |
| safety | 운영사무국(즉시) 안내. 분류도 LLM 호출도 하지 않는다 |

요청 본문은 `{"message": "..."}`(2~1000자)다. 응답에는 `intent`, `method`(`guard`·`rule`·`llm`), `answer`, `pii_masked`가 늘 있고, `qa`·`safety`일 때는 `/qa`와 같은 필드가, `report`·`plan`일 때는 `screen`, `form_id`, `required_inputs`가, `calc`일 때는 `answerable`, `citations`, `screen`이 채워진다.

```bash
curl -X POST localhost:8000/chat -H "Content-Type: application/json" -d '{"message": "3회차 활동보고서 초안 써 줘"}'
docker compose run --rm ai-server python -m evaluation.intent_eval [--llm]   # 분류 정확도 (eval/intent_set.json)
```

문의처 구분 기준(매칭 전은 운영사무국, 매칭 후 멘토링 운영은 온·오프라인 모두 이음단)은 `data/README.md` 참고.

## 지금까지 측정

- `eval/reports/baseline_retrieval.md`, `embedding_choice.md`, `baseline_answer.md`: 1-A 기준 측정
- `eval/reports/improvement_1b.md`: 1-B 개선을 하나씩 적용하며 다시 잰 결과
- `eval/reports/final_eval.md`: 최종 평가 (v1·v2, 자료 순서를 바꿔 3회)
- `eval/reports/compare.md`: 최종 평가 실행의 비교표. 1-B 단계별 실행은 `compare_1b.md`
- `eval/reports/intent_eval.md`: 의도 분류 측정 (2026-10-12에 다시 잼)
- `eval/reports/report_eval.md`, `report_eval_notes.md`: 보고서 초안 평가와 해석
- `eval/reports/retrieval_experiments.md`, `workspace_bm25_baseline.md`: 검색 실험과 낱말 검색 기준 측정
- `eval/reports/grounding_audit.md`: 답변 지표 재측정과 답변의 근거 대조 (2026-10-11)
- `eval/reports/scope_errors.md`: 범위 오류 줄이기. 용어집 보강과 화면의 적용 범위 줄(넣음), 적용 범위를 모델에 주기(쟀지만 넣지 않음) (2026-10-12)

검색 지표와 답변 지표(문의처 정확도, 지어내기 비율, 채점 점수)를 2026-10-11에 다시 쟀다(`docs/rag_results.md`의 '그 뒤 (2026-10-11)' 절, `eval/reports/grounding_audit.md` 1절). 2026-10-08의 값(`eval/reports/final_eval.md`)과 사실상 같다. 자료 순서를 섞은 측정은 다시 하지 않았다.

2026-10-12에는 용어집에 16개를 더한 뒤(58개 → 74개) 답이 달라지는 두 문항(Q029, Q032)만 다시 불러 쟀다(`docs/rag_results.md`의 '그 뒤 (2026-10-12)' 절, `eval/reports/scope_errors.md` 5절). 활동가이드만(v1)의 답변 지표는 그대로이고, 공지 포함(v2)은 답변가능 판단 83.3 → 84.7, 문의처 84.7 → 86.1, 인용 정확도 61.5 → 63.3이다. 채점 평균은 v1 1.38 → 1.39, v2 1.26 → 1.29, 완전 정답은 v1 55.6 → 56.9, v2 48.6 → 50.0이다. 검색은 MRR만 v1 0.722 → 0.726, v2 0.700 → 0.701이다. 의도 분류도 같은 날 다시 쟀다: 규칙만 83.3% → 86.7%(26/30), 규칙 + 애매할 때만 LLM은 100% 그대로, LLM은 5문항에서 4문항으로 줄었다(`eval/reports/intent_eval.md`).

개선 하나를 적용한 뒤에는 `scripts/measure.sh`로 같은 평가셋을 다시 잰다.

## 개발 규칙

- 개발 단계에서는 **실제 멘티 정보를 절대 넣지 않는다.** 가상 데이터(`synthetic/`)만 쓴다.
- 서버가 받는 개인정보나 AI 제공사를 바꾸면 가입 전 동의·개인정보 처리방침(`frontend/src/lib/privacy.js`)과 그 시행일, `docs/architecture.md`의 표를 함께 고친다.
- 새 기능에는 API 키 없이 도는 테스트를 함께 만든다. 화면을 고쳤으면 vitest와 함께 `vite build`까지 확인한다.
- 채점 모델(`JUDGE_MODEL`)은 개선 전후를 비교하는 동안 바꾸지 않는다.
- 임베딩 모델을 바꾸면 모든 벡터 결과를 다시 측정한다.
- 용어집·프롬프트를 고칠 때는 평가셋 홀수 번호로 고치고 짝수 번호로 확인한다 (과적합 방지). 평가셋 문항 문장을 용어집에 그대로 넣지 않는다.
- 개선은 한 번에 하나씩 적용하고, 적용할 때마다 같은 평가셋으로 다시 잰다.
