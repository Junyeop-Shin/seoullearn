"""보고서에 그대로 옮기면 안 되는 내용을 문장 단위로 걸러낸다.

- 정서·가정 이야기: 활동보고서 학습 내용에 넣지 않는다 (멘토가 필요하면 감성케어 칸에 직접 쓴다).
- 건강 정보(질병명 등): '질병으로 인한 결석' 수준으로만 남긴다.
낱말 규칙이라 놓치는 표현이 있을 수 있다. LLM 지시문에도 같은 규칙을 넣어 한 번 더 막는다.
filter_text는 한 덩어리로 적은 메모에, drop_lines는 줄 구성을 지켜야 하는 글에 쓴다 (종합계획서, 완료보고서의 재료, 줄을 나눠 적은 활동보고서 칸).
"""
from __future__ import annotations

import re

_EMOTION = re.compile(
    r"다퉈|다퉜|다툼|싸워|싸웠|혼났|혼나|울었|울먹|우울|불안해|속상|자존감|외롭|따돌|왕따|"
    # 가족 이야기는 다툼·갈등이 이어질 때만 본다 ('부모님과 상의해 일정을 변경'은 건의사항에 흔한 말이다)
    r"(?:부모님|엄마|아빠|어머니|아버지)(?:이랑|랑|과|와)[^.,\n]{0,15}(?:다투|다퉜|싸우|싸웠|갈등|문제(?!집|\s*풀)|사이|힘들|안\s*좋|혼나|혼났)|"
    # 갈등은 사람 말이 앞에 올 때만 본다: '현대소설 갈등의 전개', '사회 갈등과 통합'은 단원 이름이다. '불화수소'도 뺀다
    r"(?<![가-힣])(?:형|누나|언니|오빠|동생|친구|가족|식구)[^.,\n]{0,6}갈등|불화(?!수소|물|칼슘)|"
    r"가정사|집안\s*사정|이혼|별거\s*(?:중|하)|형편|고민\s*상담|얘기\s*들어|이야기\s*들어|하소연")
# shortcut: 낱말만 봐서 건강 낱말이 든 단원·지문 제목('알레르기 반응', '코로나 이후의 경제')도 걸린다, 그런 신고가 쌓이면 앞뒤 말을 보게 바꾼다
_HEALTH = re.compile(
    r"독감|감기|장염|코로나|확진|골절|수술|입원|응급실|병원\s*진료|진료\s*받|통원|복통|두통|발열(?!\s*반응)|고열|몸살|알레르기|천식|"
    # 낱말 중간에서 맞는 것은 뺀다: '제안과 근거', '교내과학탐구대회'
    r"빈혈|우울증|불면|(?<![가-힣])(?:치과|정형외과|내과|이비인후과|피부과|안과)|한의원|약\s*복용|처방")
_ABSENCE = re.compile(r"결석|불참|못\s*(?:옴|왔|함|했|들어)|쉬었|쉼|취소|조퇴")
# 문장 끝: 문장부호 뒤의 공백, 줄 바꿈, 공백 없이 붙여 쓴 메모체의 마침표('~함.~됨.')
_SPLIT = re.compile(r"(?<=[.!?。])\s+|\n+|(?<=[다요음함됨임])\.\s*")


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SPLIT.split(text or "") if p and p.strip()]
    out: list[str] = []
    # 걸러낼 말이 든 문장만 쉼표에서 나눠 그 조각만 빠지게 한다. 숫자 사이의 쉼표('4, 5강')에서는 나누지 않는다
    for p in parts:  # 마침표 없이 쉼표로 이어 쓴 메모도 나눈다
        out.extend(x.strip() for x in re.split(r"(?<!\d),\s*|,(?!\s*\d)", p) if x.strip()) if _EMOTION.search(p) or _HEALTH.search(p) else out.append(p)
    return out


def filter_text(text: str) -> tuple[str, list[str]]:
    """(걸러낸 문장, 걸러낸 종류 목록). 종류: '정서', '건강'."""
    kinds: list[str] = []
    kept: list[str] = []
    for s in split_sentences(text):
        if _HEALTH.search(s):
            kinds.append("건강")
            # 결석을 말한 문장만 사유를 줄여 남긴다. 출석한 회차의 '감기 기운이 있었지만 집중함'을 결석으로 바꾸면 없던 사실이 된다
            if _ABSENCE.search(s) and "질병으로 인한 결석" not in kept:
                kept.append("질병으로 인한 결석")
        elif _EMOTION.search(s):
            kinds.append("정서")
        else:
            kept.append(s)
    return ". ".join(k.rstrip(".") for k in kept), sorted(set(kinds))


# 줄 머리의 표시 (engine._HEAD와 같은 것을 잡는다)
_HEAD = re.compile(r"^(\s*(?:\(\d\)|[①-⑳]|\([^)\n]{1,15}\)|\d{1,2}:\d{2}~\d{1,2}:\d{2})\s*)(.*)$")


def drop_lines(text: str) -> tuple[str, list[str]]:
    """줄 구성을 지키면서 정서·가정·건강 문장을 뺀다 (종합계획서처럼 항목별로 줄을 나눠 쓴 글에 쓴다).

    줄 머리의 표시((1), (과목역량), 17:00~17:10)는 남기고, 내용이 다 빠진 줄은 줄째 뺀다. 건강 내용도 바꿔 쓰지 않고 뺀다.
    걸러낼 것이 없는 줄은 글자 하나 바꾸지 않는다. (걸러낸 글, 걸러낸 종류 목록)"""
    kinds: set[str] = set()
    lines: list[str] = []
    for line in (text or "").split("\n"):
        m = _HEAD.match(line)
        head, body = (m.group(1), m.group(2)) if m else ("", line)
        sentences = split_sentences(body)
        kept = []
        for s in sentences:
            if _HEALTH.search(s):
                kinds.add("건강")
            elif _EMOTION.search(s):
                kinds.add("정서")
            else:
                kept.append(s)
        if len(kept) == len(sentences):
            lines.append(line)
        elif kept:
            lines.append(head + ". ".join(k.rstrip(".") for k in kept))
    return "\n".join(lines), sorted(kinds)
