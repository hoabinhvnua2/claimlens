"""MCP server, gọi bằng client của SDK ngay trong tiến trình: không mạng, không tiến trình con."""

# KHÁI NIỆM: async/await và asyncio.run
# - Là gì: giống async/await của JavaScript, nhưng Python không tự có event loop: asyncio.run()
#   khởi động một cái, chạy hàm async đến xong rồi đóng.
# - Mạnh: chờ I/O không chặn. Yếu: hàm async chỉ gọi được từ hàm async.
# - Vì sao ở đây: client MCP là async. Cách khác: plugin pytest-asyncio, thêm một thư viện.

import asyncio
import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from mcp import Client
from sqlmodel import Session
from test_retrieval import FakeEmbedder
from test_tools import HOSO_01, add_claim, add_clauses, add_policy

from claimlens.mcp_server import create_server
from claimlens.models import ClaimStatus


def server_for(session: Session, embedder: Any = FakeEmbedder) -> Any:
    # @contextmanager: biến hàm có yield thành thứ dùng được với "with". create_server cần một
    # hàm mở session; ở đây đưa cho nó session của test.
    @contextmanager
    def same_session() -> Iterator[Session]:
        yield session  # không đóng: dữ liệu test chưa commit nằm trong session này

    return create_server(same_session, embedder)


def call(server: Any, name: str, arguments: dict[str, Any]) -> tuple[bool, str]:
    """Trả về (có lỗi không, nội dung chữ) đúng như client nhận được."""

    async def run() -> tuple[bool, str]:
        async with Client(server) as client:
            result = await client.call_tool(name, arguments)
            return bool(result.is_error), result.content[0].text  # type: ignore[union-attr]

    return asyncio.run(run())


# Test này là chốt chặn: ai thêm tool ghi hay duyệt vào MCP server thì nó hỏng ngay.
def test_only_read_tools_are_offered(session: Session) -> None:
    async def run() -> list[Any]:
        async with Client(server_for(session)) as client:
            return (await client.list_tools()).tools

    offered = asyncio.run(run())

    assert [tool.name for tool in offered] == [
        "list_claims",
        "get_claim",
        "get_policy",
        "search_policy",
    ]
    assert all(tool.annotations.read_only_hint for tool in offered)


def test_lists_claims_waiting_for_review_with_masked_names(session: Session) -> None:
    add_policy(session)
    waiting = add_claim(session, HOSO_01, diagnosis="Lê Minh Khang bị viêm ruột thừa")
    add_claim(session, HOSO_01, status=ClaimStatus.APPROVED)

    failed, text = call(server_for(session), "list_claims", {})

    assert not failed
    result = json.loads(text)
    assert result["total"] == 1
    assert [claim["id"] for claim in result["claims"]] == [waiting.id]
    assert "Khang" not in text


def test_missing_claim_says_which_one(session: Session) -> None:
    failed, text = call(server_for(session), "get_claim", {"claim_id": 99999})

    assert failed
    assert "Không có hồ sơ số 99999" in text


def test_searches_clauses_of_the_named_policy(session: Session) -> None:
    add_policy(session)
    add_clauses(session)
    server = server_for(session)

    failed, text = call(server, "search_policy", {"policy_id": "P-TEST", "queries": ["suất ăn"]})
    assert not failed
    assert "Không chi trả suất ăn" in text

    failed, text = call(server, "search_policy", {"policy_id": "P-9", "queries": ["a"]})
    assert failed
    assert "Không có hợp đồng P-9" in text


def test_unexpected_error_hides_its_details(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    add_policy(session)

    def broken() -> Any:
        raise RuntimeError("Lê Minh Khang trong câu lỗi")

    failed, text = call(
        server_for(session, broken), "search_policy", {"policy_id": "P-TEST", "queries": ["a"]}
    )

    assert failed
    assert "Khang" not in text + caplog.text
    assert "RuntimeError" in caplog.text
