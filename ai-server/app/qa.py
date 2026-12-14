"""매뉴얼 Q&A: 검색 → 답변 생성 → 근거·문의처 정리."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field

from . import guard
from .corpus import Chunk
from .llm import ChatLLM, LLMUnavailableError, first_json

ROUTES = ["운영사무국", "이음단", "학습지원센터", "운영사무국(즉시)"]
DEFAULT_ROUTE = "운영사무국"  # 답을 다 못 했는데 모델이 문의처를 고르지 않았을 때
ROUTE_INFO = {
    "운영사무국": "멘토링 운영사무국 (02-3274-9212, 카카오 채널 '서울런멘토링')",
    "이음단": "소속 자치구 이음단 (자치구별 카카오톡 채널)",
    "학습지원센터": "서울런 학습지원센터 (1533-0909)",
    "운영사무국(즉시)": "멘토링 운영사무국 (02-3274-9212)에 즉시 보고",
}

SYSTEM = """너는 서울런 멘토의 업무 질문에 답하는 도우미다. 아래 규칙을 반드시 지킨다.

1. [자료]에 있는 내용으로만 답한다. 자료에 없는 사실, 숫자, 날짜를 만들지 않는다.
2. 자료로 완전히 답할 수 있으면 answerable="yes", 일부만 답할 수 있으면 "partial", 답할 수 없으면 "no".
   partial이나 no이면 route에 문의처를 고른다.
3. 문의처 기준 (활동가이드 p.62를 바탕으로 정리):
   - 운영사무국: 매칭 전 단계(멘토 선발·교육, 매칭 조건 변경, 재매칭, 활동중단)와 사업 전체 운영
     (활동비·가산금, 공지·규정, 장학금, 시간확대 승인, 화상시스템 장애 등)
   - 이음단: 매칭 이후 실제 멘토링 운영. 온라인·오프라인 모두 해당한다. 장소, 일정 변경,
     활동보고서 승인·보완, 출결 확인 등. 운영사무국과 멘토 사이를 이어주는 창구다.
   - 학습지원센터: 멘티의 서울런 홈페이지 사용
   - 운영사무국(즉시): 보호자 갈등이 심하거나 아동 보호·안전 우려가 있을 때
   자료에 연락할 곳이 적혀 있으면 자료를 따른다. 자료에 '담당자'라고만 나오면 매칭 전 일은 운영사무국,
   매칭 이후 멘토링 운영은 이음단으로 본다.
   답을 완전히 했더라도 그 절차상 연락해야 하는 곳이 있으면 route에 적는다. 연락할 곳이 없으면 null.
4. 온라인과 오프라인 규칙이 다르면 질문이 어느 쪽인지 보고, 모르면 둘 다 구분해 답한다.
5. 공지와 활동가이드가 다르면 게시일이 최근이고 효력 중인 공지를 따른다.
   '활동가이드 내용을 바꾼 공지' 표시가 있는 자료로 답할 때는 무엇이 어떻게 바뀌었는지(이전 기준과 지금 기준)를
   한 문장으로 반드시 밝힌다.
   상태가 '만료된 지난 공고'인 자료는 질문이 그 주제를 직접 물을 때만 쓴다. 쓸 때는 '지난 공고 기준'이라는 점과 연도를 밝히고,
   올해 공고는 새로 확인해야 한다고 안내한다. 이때 answerable은 "partial", route는 "운영사무국"이다.
6. 답변은 한국어 존댓말, 3~5문장 이내로 핵심부터 쓴다. 질문에 답하는 데 필요 없는 자료 내용은 덧붙이지 않는다.
7. citations에는 답변에 실제로 쓴 자료 번호만 넣는다.

반드시 아래 JSON 한 개만 출력한다. 코드블록 표시는 쓰지 않는다.
{"answerable": "yes|partial|no", "answer": "...", "citations": [1, 2], "route": null}"""


@dataclass
class QAResult:
    question: str
    answer: str
    answerable: str
    route: str | None
    citations: list[str] = field(default_factory=list)  # chunk id
    cite_labels: list[str] = field(default_factory=list)
    sources: list[dict] = field(default_factory=list)  # 근거로 쓴 자료의 이름표와 본문, 있으면 적용 범위 (화면에서 펼쳐 본다)
    changed_notices: list[str] = field(default_factory=list)  # 근거로 쓴 활동가이드 내용을 바꾼 공지 (답변이 그 공지를 쓰지 않았을 때)
    retrieved: list[str] = field(default_factory=list)  # chunk id, 순위대로
    pii_masked: list[str] = field(default_factory=list)
    safety: bool = False
    latency_ms: int = 0
    raw: str = ""
    error: str | None = None

    def to_dict(self):
        return asdict(self)


def route_contact(route: str | None) -> str | None:
    """문의처 안내 문구. 이음단은 자치구마다 카카오톡 채널이 달라, 바로가기는 화면이 자치구별 목록에서 만든다."""
    return ROUTE_INFO.get(route) if route else None


def build_context(chunks: list[Chunk]) -> str:
    """검색한 청크를 [자료 n] 번호와 머리말(인용 표기, 유형, 공지면 게시일·상태)을 붙인 글로 만든다. n은 모델이 citations에 적는 번호다."""
    notices = {c.title for c in chunks if c.doc_type != "manual" and c.status == "active"}   # 함께 검색된 효력 중인 공지
    parts = []
    for i, c in enumerate(chunks, 1):
        meta = f"{c.cite} | 유형: {c.mtype}"
        if c.doc_type != "manual":
            state = "만료된 지난 공고 (매년 반복되는 공고)" if c.status == "expired" else "효력 중"
            meta += f" | 게시일: {c.published} | 상태: {state}"
            if c.supersedes:
                meta += " | 활동가이드 내용을 바꾼 공지"
        elif changed := [t for t in c.superseded_by if t in notices]:
            # 활동가이드의 옛 기준과 그것을 바꾼 공지가 함께 검색되면 옛 기준으로 답하는 일이 있었다: 어느 쪽이 지금 기준인지 자료에 적어 준다
            meta += f" | 이 문서의 일부를 바꾼 공지가 [자료]에 있다: 「{changed[0]}」. 그 공지와 겹치는 내용은 공지가 지금 기준이고 이 자료의 내용은 이전 기준이다"
        parts.append(f"[자료 {i}] ({meta})\n{c.text}")
    return "\n\n".join(parts)


def parse_output(raw: str) -> dict:
    """모델이 코드블록이나 앞뒤 설명을 붙여도 JSON만 뽑는다."""
    data = first_json(raw)
    if data.get("answerable") not in ("yes", "partial", "no"):
        raise ValueError(f"answerable 값 오류: {data.get('answerable')}")
    if not isinstance(data.get("answer"), str) or not data["answer"].strip():
        raise ValueError("answer 없음")
    if data.get("route") not in ROUTES:  # 키가 없거나 목록 밖의 값이면 문의처 없음으로 본다
        data["route"] = None
    data["citations"] = [int(x) for x in (data.get("citations") or []) if str(x).isdecimal()]
    return data


def answer(question: str, retriever, llm: ChatLLM, k: int = 5) -> QAResult:
    """가드 → 검색 → 답변 생성 → 근거·문의처 정리. 검색과 LLM에는 가드로 가린 문장만 쓴다.
    아동 안전 신호가 있으면 retriever와 llm을 쓰지 않으므로 None을 넘겨도 된다."""
    t0 = time.monotonic()
    g = guard.check(question)
    if g.safety:
        return QAResult(question=question, answer=guard.SAFETY_ANSWER, answerable="yes", route="운영사무국(즉시)",
                        pii_masked=g.pii, safety=True, latency_ms=int((time.monotonic() - t0) * 1000))
    hits = [c for c, _ in retriever.search(g.text, k)]
    user = f"[자료]\n{build_context(hits)}\n\n[질문]\n{g.text}"
    res = QAResult(question=question, answer="", answerable="no", route="운영사무국",
                   retrieved=[c.id for c in hits], pii_masked=g.pii)
    try:
        res.raw = llm.complete(SYSTEM, user)
        data = parse_output(res.raw)
        res.answer, res.answerable, res.route = data["answer"], data["answerable"], data["route"]
        if res.answerable != "yes" and res.route is None:
            res.route = DEFAULT_ROUTE  # 답을 다 못 했으면 물어볼 곳은 항상 알려 준다
        used = [hits[i - 1] for i in data["citations"] if 1 <= i <= len(hits)]
        res.citations = [c.id for c in used]
        res.cite_labels = [c.label for c in used]
        # 적용 범위가 적힌 절은 그 범위를 함께 보낸다: 답이 그 절의 규정을 다른 상황에 옮겨 썼어도 멘토가 화면에서 알아챌 수 있게
        res.sources = [{"cite": c.label, "text": c.text, **({"scope": c.scope} if c.scope else {})} for c in used]
        cited = {c.title for c in used}
        res.changed_notices = list(dict.fromkeys(t for c in used for t in c.superseded_by if t not in cited))
        # 지난 공고를 근거로 답했으면 그 사실을 반드시 밝힌다 (SYSTEM 5번을 모델이 빠뜨려도): 금액·자격을 올해 기준처럼 읽지 않게
        old = [c for c in used if c.status == "expired"]
        if old:
            only = len(old) == len(used)   # 지난 공고만으로 답했는가 (효력 중인 자료와 섞였으면 답의 일부만 지난 기준이다)
            if res.answerable != "no" and "지난 공고" not in res.answer:
                res.answer = (f"아래{'는' if only else ' 답변의 일부는'} 지난 공고(「{old[0].title}」) 기준의 내용입니다. "
                              f"올해 공고는 운영사무국 공지에서 새로 확인해 주세요.\n{res.answer}")
            if only:   # 모델이 '지난 공고'라고 썼더라도 '다 답했다'로 두지 않는다
                res.answerable = "partial" if res.answerable == "yes" else res.answerable
                res.route = res.route or DEFAULT_ROUTE
    except LLMUnavailableError:  # 요청 한도·서버 과부하는 답변 실패가 아니다. 호출한 쪽에서 멈춘다
        raise
    except Exception as e:  # 형식 오류도 평가에 기록되도록 실패로 남긴다
        res.error = f"{type(e).__name__}: {e}"
        res.answer = "답변을 만들지 못했습니다. 잠시 후 다시 질문해 주세요. 급한 일이면 아래 문의처로 연락해 주세요."
    res.latency_ms = int((time.monotonic() - t0) * 1000)
    return res
