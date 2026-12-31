"""Bảng model_call: mỗi lần gọi model một dòng, kể cả lần lỗi, và không có dữ liệu cá nhân."""

from typing import Any

import httpx
import pytest
from anthropic import APIConnectionError, omit
from conftest import FakeAI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlmodel import Session, col, select
from test_agent import SEARCH, ScriptedAI, payout, run, submit
from test_extraction import PDF, upload
from test_retrieval import FakeEmbedder
from test_tools import HOSO_01, add_claim, add_clauses, add_policy

from claimlens import agent_eval, ai, evaluation
from claimlens.agent import assess_claim
from claimlens.config import Settings
from claimlens.errors import ClaimError
from claimlens.models import ClaimStatus, ModelCall
from claimlens.usage import error_label


def calls(session: Session) -> list[ModelCall]:
    return list(session.exec(select(ModelCall).order_by(col(ModelCall.id))))


# usefixtures: chạy fixture upload_dir (đổi nơi lưu file sang thư mục tạm) mà không nhận giá trị của
# nó. Chỉ gắn cho test có upload; các test agent bên dưới không cần. Xem thêm ở conftest.py.
@pytest.mark.usefixtures("upload_dir")
def test_extraction_is_recorded(client: TestClient, session: Session) -> None:
    claim = upload(client, session, PDF, "application/pdf")

    [call] = calls(session)
    assert (call.claim_id, call.purpose, call.model) == (claim.id, "extract", "fake-model")
    assert (call.input_tokens, call.output_tokens, call.error) == (100, 20, None)
    assert call.prompt == evaluation.prompt_version()  # khớp với mã trong báo cáo eval


@pytest.mark.usefixtures("upload_dir")
def test_unusable_answer_still_counts_its_tokens(
    client: TestClient, session: Session, fake_ai: FakeAI
) -> None:
    fake_ai.stop_reason = "max_tokens"

    claim = upload(client, session, PDF, "application/pdf")

    assert claim.status == ClaimStatus.FAILED
    [call] = calls(session)
    assert (call.input_tokens, call.output_tokens) == (100, 20)
    assert call.error == "stop_reason=max_tokens"


@pytest.mark.usefixtures("upload_dir")
def test_failed_call_keeps_only_the_error_type(
    client: TestClient, session: Session, fake_ai: FakeAI
) -> None:
    fake_ai.error = ValueError("patient Nguyen Van An")

    upload(client, session, PDF, "application/pdf")

    [call] = calls(session)
    assert call.error == "ValueError"
    assert call.input_tokens is None  # không biết, không phải 0
    assert "Nguyen" not in call.model_dump_json()


def test_every_agent_step_and_search_is_recorded(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)

    run(session, ScriptedAI([SEARCH], [payout()], [submit("approve", "Lê Minh Khang")]), claim)

    recorded = calls(session)
    assert [c.purpose for c in recorded] == ["agent", "search", "agent", "agent"]
    # {... for ...}: tạo set, tự bỏ giá trị trùng. Bằng {claim.id} nghĩa là mọi dòng cùng một hồ sơ.
    assert {c.claim_id for c in recorded} == {claim.id}
    search = recorded[1]
    assert (search.model, search.input_tokens, search.prompt) == ("fake-embedding", 2, None)
    assert recorded[0].prompt == agent_eval.prompt_version()
    assert "Khang" not in "".join(c.model_dump_json() for c in recorded)


def test_cache_tokens_are_recorded_and_the_switch_works(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None
    ai_on, ai_off = ScriptedAI([submit("needs_more_info")]), ScriptedAI([submit("needs_more_info")])

    result = run(session, ai_on, claim)  # Settings() mặc định: bật cache
    settings = Settings(agent_prompt_cache=False)
    assess_claim(session, ai_off, FakeEmbedder(), settings, claim.id)  # type: ignore[arg-type]

    assert (result.cache_write_tokens, result.cache_read_tokens) == (50, 0)
    assert (calls(session)[0].cache_write_tokens, calls(session)[0].cache_read_tokens) == (50, 0)
    assert ai_on.requests[0]["cache_control"] == {"type": "ephemeral"}
    assert ai_off.requests[0]["cache_control"] is omit  # SDK bỏ tham số này khỏi request


def test_steps_before_a_network_failure_are_kept(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)
    ai = ScriptedAI([("get_claim", {})])

    def offline(number: int) -> None:
        if number == 2:
            raise APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))

    ai.before_turn = offline

    # raises "giữ" lỗi lại, nên test chạy tiếp được để xem bảng còn những dòng nào.
    with pytest.raises(APIConnectionError):
        run(session, ai, claim)
    session.rollback()  # như khi request kết thúc vì lỗi: dòng đã commit phải còn

    assert [(c.error, c.input_tokens) for c in calls(session)] == [
        (None, 100),
        ("APIConnectionError", None),
    ]


def test_cut_off_agent_step_is_marked(session: Session) -> None:
    add_policy(session)
    claim = add_claim(session, HOSO_01)

    with pytest.raises(ClaimError):
        run(session, ScriptedAI([submit("approve")], stop_reason="max_tokens"), claim)

    [call] = calls(session)
    assert (call.error, call.input_tokens) == ("stop_reason=max_tokens", 100)


def test_failed_search_is_recorded(session: Session) -> None:
    add_policy(session)
    add_clauses(session)
    claim = add_claim(session, HOSO_01)
    assert claim.id is not None

    class Offline(FakeEmbedder):
        def embed(self, texts: Any, input_type: Any) -> Any:
            raise httpx.ConnectError("không nối được")

    with pytest.raises(httpx.ConnectError):
        assess_claim(session, ScriptedAI([SEARCH]), Offline(), Settings(), claim.id)  # type: ignore[arg-type]

    assert [(c.purpose, c.error) for c in calls(session)] == [
        ("agent", None),
        ("search", "ConnectError"),
    ]


def test_http_errors_keep_their_status_code() -> None:
    request = httpx.Request("POST", "https://example.test")
    error = httpx.HTTPStatusError("x", request=request, response=httpx.Response(429))

    assert error_label(error) == "HTTPStatusError 429"
    assert error_label(ValueError("Nguyen Van An")) == "ValueError"


def test_claude_client_does_not_wait_ten_minutes(monkeypatch: pytest.MonkeyPatch) -> None:
    # Key giả, để test không phụ thuộc file .env (máy CI không có file đó).
    monkeypatch.setattr(ai, "get_settings", lambda: Settings(anthropic_api_key=SecretStr("x")))

    # __wrapped__: hàm gốc bên trong @lru_cache, để client giả không bị nhớ lại cho test khác.
    client = ai.get_ai.__wrapped__()  # chỉ tạo client, chưa gọi mạng

    assert client.timeout == ai.TIMEOUT
    assert client.max_retries == ai.MAX_RETRIES
