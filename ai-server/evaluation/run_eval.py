"""평가 실행.

예)
  검색만 측정 (LLM 호출 없음)
    python -m evaluation.run_eval --config md_hybrid --corpus v1 --retrieval-only
  답변까지 측정
    python -m evaluation.run_eval --config md_hybrid --corpus v1
  전체 흐름 점검 (가짜 LLM)
    python -m evaluation.run_eval --config md_bm25 --fake-llm --limit 5
  저장된 응답만으로 다시 재기 (API 호출 0회. 프롬프트를 건드리지 않은 변경을 잴 때)
    python -m evaluation.run_eval --config md_hybrid_glossary --corpus v2 --cache-only
    응답이 없는 문항은 지표에서 빠지고 cache_miss에 적힌다. 그 문항만 --ids로 한 번 돌리면 채워진다.

결과: eval/runs/<시각>_<config>[_<임베딩>]_<corpus>[_seedN][_retrieval].jsonl 과 .summary.json
답변까지 재면 문항마다 답변 모델을 많아야 한 번 부른다 (아동 안전 신호 문항은 부르지 않는다. 채점은 evaluation.judge가 따로 한다).
"""
from __future__ import annotations

import argparse
import re
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from app import qa
from app.config import settings
from app.llm import get_eval_model, get_embedder
from app.pipelines import CONFIGS, build_retriever
from app.retrieval import get_reranker

from .metrics import evidence_match, gold_ranks, summarize


class ShuffledRetriever:
    """검색된 상위 k개의 순서만 섞는다 (내용은 같다). 답변 지표가 자료 순서에 따라 얼마나 흔들리는지 보고,
    여러 번 재서 평균을 내기 위한 것이다. 같은 seed와 질문이면 항상 같은 순서가 나온다."""

    def __init__(self, inner, seed: int):
        self.inner, self.seed = inner, seed
        self.name = f"{getattr(inner, 'name', 'retriever')}+shuffle{seed}"

    def __getattr__(self, name):   # embedder, reranker 같은 속성은 안쪽 검색기의 것을 그대로 보여 준다
        return getattr(self.inner, name)

    def search(self, query: str, k: int):
        import random

        hits = list(self.inner.search(query, k))
        random.Random(f"{self.seed}:{query}").shuffle(hits)
        return hits


class FakeLLM:
    """네트워크 없이 흐름만 확인하는 가짜 모델. 1번 자료를 근거로 '답할 수 있음'이라고 답한다."""

    name = "fake"

    def complete(self, system: str, user: str) -> str:
        return json.dumps({"answerable": "yes", "answer": "(가짜 답변)", "citations": [1], "route": None}, ensure_ascii=False)


def _embedder_name(r) -> str | None:
    """검색기가 쓰는 임베딩 이름. 하이브리드·리랭크처럼 감싼 검색기는 안쪽까지 내려가 찾고, BM25만이면 None."""
    if hasattr(r, "embedder"):
        return r.embedder.name
    for child in [getattr(r, "inner", None), *getattr(r, "retrievers", [])]:
        if child is not None and (name := _embedder_name(child)):
            return name
    return None


def load_items(path: Path, corpus: str, ids: set[str] | None, limit: int | None):
    """(문항, 그 코퍼스 기준 정답)을 차례로 준다. v2 정답이 비어 있는 문항은 공지가 들어와도 답이 같은 것이라 v1 정답을 쓴다."""
    data = json.loads(path.read_text(encoding="utf-8"))["items"]
    if ids:
        data = [it for it in data if it["id"] in ids]
    if limit:
        data = data[:limit]
    for it in data:
        gold = it["v1"] if corpus == "v1" or it["v2"] is None else it["v2"]
        yield it, gold


def run(config: str, corpus: str, retrieval_only: bool = False, fake_llm: bool = False, limit: int | None = None,
        ids: set[str] | None = None, embedder=None, out_dir: Path | None = None, k: int | None = None,
        note: str = "", reranker=None, vector_backend: str = "file", order_seed: int | None = None,
        cache_only: bool = False) -> tuple[Path, dict]:
    k = k or settings.top_k
    # 평가는 DB 없이 돌도록 기본이 file 방식이다
    retriever, chunks = build_retriever(config, corpus, embedder=embedder, reranker=reranker, vector_backend=vector_backend)
    if order_seed:   # 0이나 None이면 검색 순서 그대로
        retriever = ShuffledRetriever(retriever, order_seed)
    by_id = {c.id: c for c in chunks}
    superseding_docs = {c.doc_id for c in chunks if c.supersedes}  # 매뉴얼 내용을 대체한 공지
    llm = None if retrieval_only else (FakeLLM() if fake_llm else get_eval_model("answer", cache_only=cache_only))
    missed = []   # --cache-only에서 저장된 응답이 없던 문항
    out_dir = out_dir or settings.root / "eval" / "runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    emb = _embedder_name(retriever)
    emb_tag = f"_{re.sub(r'[^A-Za-z0-9.-]+', '-', emb.split('/')[-1])}" if emb else ""
    seed_tag = f"_seed{order_seed}" if order_seed else ""
    out = out_dir / f"{stamp}_{config}{emb_tag}_{corpus}{seed_tag}{'_retrieval' if retrieval_only else ''}.jsonl"

    records = []
    items = list(load_items(settings.root / "eval" / "eval_set.json", corpus, ids, limit))
    for n, (it, gold) in enumerate(items, 1):
        rec = {"id": it["id"], "question": it["question"], "category": it["category"], "origin": it["origin"],
               "type": it["type"], "gold": gold,
               "supersede": any(ev.partition(":")[0] in superseding_docs for ev in gold["evidence"])}
        if retrieval_only:
            hits = [c for c, _ in retriever.search(qa.guard.check(it["question"]).text, k)]
            rec["retrieved"] = [c.id for c in hits]
        else:
            res = qa.answer(it["question"], retriever, llm, k)
            if cache_only and (res.error or "").startswith("CacheMiss"):
                missed.append(it["id"])
                continue
            hits = [by_id[i] for i in res.retrieved]
            rec["retrieved"] = res.retrieved
            rec["pred"] = res.to_dict()
            rec["cite_ok"] = [any(evidence_match(by_id[c], ev) for ev in gold["evidence"]) for c in res.citations]
        rec["ranks"] = gold_ranks(hits, gold["evidence"])
        records.append(rec)
        print(f"\r{n}/{len(items)} {it['id']}", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)

    with out.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    summary = {
        "config": config, "description": CONFIGS[config].description, "corpus": corpus, "k": k,
        "retrieval_only": retrieval_only, "llm": None if llm is None else llm.name,
        "embedding": _embedder_name(retriever),
        "reranker": getattr(getattr(retriever, "reranker", None), "name", None),
        "chunks": len(chunks), "created": stamp, "note": note, "order_seed": order_seed or 0, **summarize(records, k),
    }
    if cache_only:
        summary["cache_miss"] = missed
    out.with_suffix(".summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return out, summary


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="md_hybrid", choices=list(CONFIGS))
    p.add_argument("--corpus", default="v1", choices=["v1", "v2"])
    p.add_argument("--retrieval-only", action="store_true")
    p.add_argument("--fake-llm", action="store_true")
    p.add_argument("--cache-only", action="store_true", help="저장된 응답만 쓴다 (API 호출 0회). 없는 문항은 cache_miss에 적는다")
    p.add_argument("--limit", type=int)
    p.add_argument("--ids", help="쉼표로 구분한 문항 ID (예: Q023,Q024)")
    p.add_argument("--k", type=int)
    p.add_argument("--embedding-model", help="이번 실행만 임베딩 모델 바꾸기 (예: BAAI/bge-m3)")
    p.add_argument("--embedding-provider", choices=["local", "gemini", "hash"])
    p.add_argument("--reranker-model", help="이번 실행만 리랭커 모델 바꾸기 (rerank 설정에서만 쓰인다)")
    p.add_argument("--vector-backend", default="file", choices=["file", "pgvector"])
    p.add_argument("--order-seed", type=int, default=0, help="1 이상이면 검색된 자료의 순서를 그 값으로 섞는다 (답변 지표의 흔들림 측정용)")
    p.add_argument("--note", default="", help="비교표에 적을 메모 (예: 가드 수정 후)")
    a = p.parse_args()
    t0 = time.time()
    embedder = None
    if a.embedding_model or a.embedding_provider:
        embedder = get_embedder(a.embedding_provider, a.embedding_model)
    out, s = run(a.config, a.corpus, a.retrieval_only, a.fake_llm, a.limit, set(a.ids.split(",")) if a.ids else None,
                 embedder=embedder, k=a.k, note=a.note,
                 reranker=get_reranker(a.reranker_model) if a.reranker_model else None,
                 vector_backend=a.vector_backend, order_seed=a.order_seed, cache_only=a.cache_only)
    print(json.dumps({k: v for k, v in s.items() if k != "by_category"}, ensure_ascii=False, indent=2))
    print(f"저장: {out}  ({time.time() - t0:.0f}초)")


if __name__ == "__main__":
    main()
