# 서울런 멘토 업무 지원 AI 에이전트

서울런 멘토의 반복 업무(매뉴얼 문의, 활동보고서·종합계획서 작성, 완료보고서, 멘토 교체 인계)를 돕는 서비스.
개인 포트폴리오이자 서울시 제안용. 기획서: docs/BUILD_GUIDE.md 와 기획 문서. 멘티 단위 업무 흐름(단계, 화면, AI를 쓰는 곳): docs/workflow.md

## 절대 규칙
- 멘티 정보는 서버에 저장하지 않는다. DB·로그·캐시 어디에도 보고서 본문, 질문 원문을 남기지 않는다.
  로그에는 길이, 결과 유형, 오류 여부만 남긴다.
- 멘티 이름·학년, 멘토 이름·연락처·소속은 멘토 브라우저에만 저장하고 서버·LLM으로 보내지 않는다. 서버가 만드는 초안에는 [멘티명] 같은
  자리표시를 두고, 화면이 그 자리를 채운다. 멘티 연락처·학교는 어디에서도 입력받지 않는다. (2026-10-09 변경: docs/workflow.md)
  플랫폼에서 복사해 붙여 넣은 활동보고서(이름 칸이 들어 있다)는 브라우저에서 나눈다 (frontend/src/lib/reportSplit.js).
  멘토가 글에 적은 등록 이름은 보내기 직전에 브라우저가 자리표시로 바꾸고 응답에서 되돌린다 (frontend/src/lib/nameMask.js).
- 사용자 입력은 LLM에 보내기 전에 ai-server/app/guard.py를 거친다 (이름·전화번호·학교명 가리기, 아동 안전 신호 감지).
  아동 안전 신호가 있으면 LLM을 부르지 않고 운영사무국(즉시) 안내를 돌려준다.
- 개발 중에는 synthetic/ 가상 데이터만 쓴다. 실제 멘티·멘토 정보를 AI 제공사(지금은 OpenAI)로 보내지 않는다.
- AI는 초안까지만 만든다. 입력에 없는 사실(날짜, 점수, 진도, 상담 내용)을 만들지 않는다.
- 인계 요약은 허용 목록 방식이다. 출석 패턴, 과제 수행, 학습 태도, 수강 강의·진도만 넣고
  학업 수준(이해도·성적)과 정서 상담 내용은 절대 넣지 않는다 (forms/handover_summary.json).
- 활동가이드 원본 PDF(data/raw/)와 서식 원본(data/templates/)은 Git에 올리지 않는다. 저장소는 비공개.
- .env는 커밋하지 않는다.
- 서버가 받는 개인정보나 AI 제공사를 바꾸면 가입 전 동의·개인정보 처리방침(frontend/src/lib/privacy.js)과 그 시행일을 함께 고친다.
  요청 로그에는 접속 주소(IP)와 아이디를 남기지 않는다.

## 용어 (매뉴얼 공식 명칭을 그대로)
활동보고서(주간보고서 X), 완료보고서(종합보고서 X), 종합계획서①(사전, 플랫폼 입력)·종합계획서②(1회차 후 서식 파일),
서로온 화상시스템, 자치구 이음단, 멘토링 운영사무국, 서울런 학습지원센터. 용어 대응표: data/glossary.csv

## 문의처 기준
- 운영사무국: 매칭 전 단계(선발·교육, 매칭 조건 변경, 재매칭, 활동중단)와 사업 전체 운영(활동비, 공지·규정, 장학금, 시간확대 승인)
- 이음단: 매칭 이후 실제 멘토링 운영, 온·오프라인 공통(장소, 일정 변경, 활동보고서 승인·보완, 출결 확인).
  연락은 자치구별 카카오톡 채널. 주소는 frontend/public/data/eumdan_channels.json에 두고 화면이 바로가기를 만든다 (서버로 보내지 않는다).
- 학습지원센터: 멘티의 서울런 홈페이지 사용
- 운영사무국(즉시): 보호자 갈등, 아동 보호·안전 우려

## 구조
- ai-server/  Python FastAPI AI 서버 (RAG, 양식 엔진, 계획 추천). LangChain init_chat_model로 LLM 교체.
- backend/    Spring Boot 업무 백엔드 (로그인·역할, 양식 스키마 제공, AI 서버 중계)
- frontend/   Vue 3 화면
- data/       RAG 원본 문서(manual, notice), glossary.csv
- eval/       평가셋(eval_set.json), 실행 결과(runs/, Git 제외), 리포트(reports/)
- forms/      양식 스키마 JSON (양식 하나 = 파일 하나)
- prompts/    양식 초안 프롬프트 (코드에 박아 두지 않는다)
- templates/  서버가 쓰는 문구 템플릿 (사전 연락). 이름이 들어가는 오프라인 일정·장소 문구는 frontend/src/templates/
- synthetic/  가상 멘티·회차 기록·강좌 목차

## 명령
- 테스트: docker compose run --rm ai-server python -m unittest discover -s tests -v
- 화면 테스트: cd frontend && npx vitest run && npx vite build (템플릿 오류는 빌드에서만 잡힌다)
- 백엔드 테스트: cd backend && ./gradlew test
- 브라우저 점검: scripts/e2e_demo.mjs (실행 방법은 파일 머리 주석. 실제 AI를 부르므로 꼭 필요할 때만 돌린다)
- 데이터 검증: python scripts/validate_docs.py && python scripts/check_eval_set.py && python scripts/check_project_data.py
- 평가: docker compose run --rm ai-server python -m evaluation.run_eval --config <설정> --corpus v1|v2 [--retrieval-only]

## 평가 규칙
- 채점 모델(JUDGE_MODEL)은 개선 전후 비교 내내 바꾸지 않는다.
- 임베딩 모델을 바꾸면 벡터 결과를 모두 다시 잰다.
- 용어집·프롬프트는 평가셋 홀수 번호로 고치고 짝수 번호로 확인한다. 평가셋 문항 문장을 용어집에 그대로 넣지 않는다.
- 개선은 한 번에 하나씩 적용하고, 적용할 때마다 같은 평가셋으로 다시 잰다.

## 코드 규칙
- 사용자에게 보이는 문구는 한국어 존댓말.
- 새 기능에는 API 키 없이 도는 테스트를 함께 만든다 (가짜 LLM: evaluation/run_eval.py의 FakeLLM 참고).
- LLM 출력은 JSON으로 받고 파싱 실패를 오류로 기록한다. 조용히 넘기지 않는다.
- 숫자 계산(회차 배분, 활동비, 날짜 규칙)은 규칙 함수로 하고, LLM은 문장만 만든다.
- 규칙·템플릿으로 되는 것(문구, 단계 전이, 날짜, 교육과정 단원 채우기)에는 LLM을 쓰지 않는다. 화면은 멘티 한 명 = 메뉴 하나, 단계 순서대로 진행한다.
- 활동보고서와 종합계획서 화면은 멘토가 적은 글을 LLM으로 다듬지 않는다 (2026-10-11에 없앰). LLM은 비워 둔 칸의 초안을 채울 때만 쓰고, 줄 머리 표시와 줄 구성은 규칙으로 되돌린다.
  정서·가정·건강 문장은 LLM에 보내기 전에 뺀다 (활동보고서, 종합계획서 모두).
