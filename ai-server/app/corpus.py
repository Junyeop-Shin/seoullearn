"""RAG 원본 문서를 청크로 만든다.

두 가지 방식을 지원한다 (개선 전후 비교용).
- markdown: 정리한 섹션 문서(data/manual, data/notice). '## 제목' 하나 = 청크 하나, 메타데이터 포함
- pdf: 활동가이드 원본 PDF를 페이지 텍스트 그대로 고정 길이로 자름 (기본형)
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from .config import settings

# 섹션 제목 바로 아랫줄의 표시. 예: <!-- page: 62 | type: 공통 -->. 쪽수와 멘토링 유형을 청크 메타데이터로 쓴다
MARK = re.compile(r"^<!-- page: (?P<page>[^|]+?) \| type: (?P<type>\S+) -->$")
# 그 아랫줄에 올 수 있는 표시. 예: <!-- scope: 친화·성장활동을 승인받아 진행한 경우의 활동비와 혜택에만 해당합니다. -->. 멘토가 화면에서 읽는 글이라 존댓말로 적는다
SCOPE = re.compile(r"^<!-- scope: (?P<scope>.+?) -->$")


@dataclass
class Chunk:
    id: str
    doc_id: str
    title: str
    heading: str
    text: str
    page: str = "-"
    mtype: str = "공통"  # 공통 / 온라인 / 오프라인
    doc_type: str = "manual"
    status: str = "active"
    published: str = "unknown"
    supersedes: list[str] = field(default_factory=list)
    recurring: str = ""  # yearly = 매년 반복되는 공고
    superseded_by: list[str] = field(default_factory=list)  # 이 문서의 내용을 바꾼 유효한 공지의 제목 (활동가이드 청크에만)
    # 이 절의 내용이 해당하는 대상 (적어 둔 절만). 답이 이 절을 근거로 쓰면 화면이 함께 보여 준다.
    # 본문과 검색, 모델에 주는 자료에는 넣지 않는다: 모델에 줘 봤더니 겨냥한 답은 고쳐졌지만 이 절이 검색된 다른 질문의 답까지 달라졌다 (eval/reports/scope_errors.md)
    scope: str = ""

    @property
    def cite(self) -> str:
        """모델에 주는 자료 머리말과 인용 표기. 화면에 보여 줄 이름표는 label이다."""
        if self.doc_type == "manual":
            return f"활동가이드 p.{self.page} {self.heading}"
        if self.status == "expired":
            return f"지난 공고 「{self.title}」 {self.heading}"
        return f"공지 「{self.title}」 {self.heading}"

    @property
    def label(self) -> str:
        """화면에 보여 줄 근거 이름표. 활동가이드는 문서 이름까지 적는다: '활동 혜택'만으로는 어느 활동의 혜택인지 알 수 없어,
        답변이 특정 활동의 규정을 일반 규정처럼 말해도 멘토가 알아채기 어렵다. 모델에 주는 자료 머리말은 cite 그대로다."""
        return f"활동가이드 p.{self.page} {self.title} > {self.heading}" if self.doc_type == "manual" else self.cite


def front_matter(text: str) -> tuple[dict, str]:
    """문서 머리말(--- 사이의 key: value)과 본문을 나눈다. 값은 문자열이거나 [a, b] 꼴의 목록이다."""
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}, text
    fm: dict = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        v = v.strip().strip('"')
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip() for x in v[1:-1].split(",") if x.strip()]
        fm[k.strip()] = v
    return fm, text[m.end():]


def parse_page_range(p: str) -> tuple[int, int] | None:
    p = p.strip()
    if not p or p == "-":
        return None
    a, _, b = p.partition("-")
    return int(a), int(b or a)


def load_markdown(corpus: str = "v1", include_expired: bool = False, data_dir: Path | None = None) -> list[Chunk]:
    """corpus v1 = 매뉴얼만, v2 = 매뉴얼 + 공지.
    만료된 공지는 빼되, 매년 반복되는 공고(recurring: yearly)는 '지난 공고'로 남겨 참고 정보로 쓴다."""
    data_dir = data_dir or settings.data_dir
    folders = ["manual"] + (["notice"] if corpus == "v2" else [])
    chunks: list[Chunk] = []
    for folder in folders:
        for f in sorted((data_dir / folder).glob("*.md")):
            fm, body = front_matter(f.read_text(encoding="utf-8"))
            status = fm.get("status", "active")
            if status == "expired" and not include_expired and fm.get("recurring") != "yearly":
                continue
            sections = re.split(r"(?m)^## ", body)
            for n, sec in enumerate(sections[1:], 1):
                lines = sec.splitlines()
                heading = lines[0].strip()
                page, mtype, scope = "-", fm.get("mentoring_type", "공통"), ""
                rest = lines[1:]
                if rest and (m := MARK.match(rest[0].strip())):
                    page, mtype = m["page"].strip(), m["type"]
                    rest = rest[1:]
                if rest and (m := SCOPE.match(rest[0].strip())):
                    scope, rest = m["scope"].strip(), rest[1:]
                content = "\n".join(rest).strip()
                # 청크 앞에 문서 제목 > 소제목 경로를 붙여 검색에 걸리게 한다
                text = f"[{fm.get('title', '')} > {heading}]\n{content}"
                chunks.append(Chunk(
                    id=f"{fm['doc_id']}#{n}", doc_id=fm["doc_id"], title=fm.get("title", ""), heading=heading,
                    text=text, page=page, mtype=mtype, doc_type=fm.get("doc_type", "manual"), status=status,
                    published=fm.get("published", "unknown"), supersedes=fm.get("supersedes") or [],
                    recurring=fm.get("recurring", ""), scope=scope,
                ))
    # 활동가이드 문서를 바꾼 유효한 공지를 그 문서의 청크에 적어 둔다: 답변이 그 청크를 근거로 삼으면 화면이 공지도 보라고 알린다.
    # supersedes에 'manual-2026-00:3'처럼 쪽을 적으면 그 쪽의 청크에만 적는다 (문서 전체에 적으면 무관한 절의 답에도 알림이 뜬다)
    changed: dict[str, list[tuple[str, str]]] = {}
    for c in chunks:
        if c.doc_type != "manual" and c.status == "active":
            for target in c.supersedes:
                doc_id, _, page = target.partition(":")
                if (page, c.title) not in changed.setdefault(doc_id, []):
                    changed[doc_id].append((page, c.title))
    for c in chunks:
        mine = parse_page_range(c.page)
        c.superseded_by = list(dict.fromkeys(
            title for page, title in changed.get(c.doc_id, [])
            if not (want := parse_page_range(page)) or not mine or not (mine[1] < want[0] or want[1] < mine[0])))
    return chunks


# ------------------------------------------------------------------ PDF 기본형
def _manual_page_map(data_dir: Path) -> list[tuple[int, int, str]]:
    """정리한 매뉴얼 문서의 pages 범위 (시작 쪽, 끝 쪽, doc_id). PDF 청크에 같은 doc_id를 붙이는 데 쓴다."""
    out = []
    for f in (data_dir / "manual").glob("*.md"):
        fm, _ = front_matter(f.read_text(encoding="utf-8"))
        r = parse_page_range(fm.get("pages", ""))
        if r:
            out.append((r[0], r[1], fm["doc_id"]))
    return out


def _pdf_pages(pdf: Path) -> list[str]:
    try:
        import fitz  # pymupdf

        with fitz.open(pdf) as doc:
            return [page.get_text() for page in doc]
    except ImportError:
        if not shutil.which("pdftotext"):
            raise RuntimeError("pymupdf 또는 pdftotext가 필요합니다")
        out = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
        return out.split("\f")


def load_pdf(pdf: Path | None = None, size: int = 500, overlap: int = 100, data_dir: Path | None = None) -> list[Chunk]:
    """원본 PDF를 페이지별로 고정 길이 청크로 자른다. 인쇄 페이지 = PDF 페이지 - 1."""
    data_dir = data_dir or settings.data_dir
    if pdf is None:
        found = sorted((data_dir / "raw").glob("*.pdf"))
        if not found:
            raise FileNotFoundError("data/raw/ 에 활동가이드 PDF를 넣어 주세요")
        pdf = found[0]
    page_map = _manual_page_map(data_dir)
    chunks = []
    for idx, raw in enumerate(_pdf_pages(pdf), 1):
        printed = idx - 1
        text = re.sub(r"[ \t]+", " ", raw).strip()
        if len(text) < 20:
            continue
        doc_id = next((d for a, b, d in page_map if a <= printed <= b), "manual-2026-other")
        for k, start in enumerate(range(0, max(len(text) - overlap, 1), size - overlap)):
            piece = text[start : start + size]
            chunks.append(Chunk(id=f"pdf-p{printed}-{k}", doc_id=doc_id, title="활동가이드 원문", heading=f"p.{printed}",
                                text=piece, page=str(printed)))
    return chunks


def load_chunks(source: str, corpus: str = "v1") -> list[Chunk]:
    if source == "pdf":
        if corpus != "v1":
            raise ValueError("PDF 기본형은 매뉴얼만(v1) 지원")
        return load_pdf()
    return load_markdown(corpus)
