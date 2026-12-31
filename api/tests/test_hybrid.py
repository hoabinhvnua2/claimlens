import json

import httpx
from sqlmodel import Session

from claimlens.hybrid import keyword_rank, reciprocal_rank_fusion
from claimlens.rerank import VoyageReranker

CONTENTS = ["Loại trừ răng: nhổ răng khôn", "Giường dịch vụ được chi trả", "Hạn nộp hồ sơ"]


def test_keyword_search_ignores_diacritics(session: Session) -> None:
    assert keyword_rank(session, "giuong dich vu co duoc tra khong", CONTENTS)[0] == 1
    assert keyword_rank(session, "máy bay", CONTENTS) == []


def test_fusion_prefers_items_found_by_both() -> None:
    assert reciprocal_rank_fusion([[0, 1, 2], [2, 1]])[:2] == [2, 1]
    assert reciprocal_rank_fusion([[0, 1], []]) == [0, 1]


def test_reranker_orders_by_score() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content) == {"query": "q", "documents": ["a", "b"], "model": "m"}
        data = [{"index": 0, "relevance_score": 0.1}, {"index": 1, "relevance_score": 0.9}]
        return httpx.Response(200, json={"data": data, "usage": {"total_tokens": 7}})

    http = httpx.Client(transport=httpx.MockTransport(handler))

    assert VoyageReranker("k", "https://x/rerank", "m", http).rerank("q", ["a", "b"]) == ([1, 0], 7)
