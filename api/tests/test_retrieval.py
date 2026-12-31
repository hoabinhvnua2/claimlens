"""Cắt điều khoản, index, tìm kiếm, và request gửi tới Voyage (không gọi mạng)."""

import hashlib
import json
from pathlib import Path

import httpx
import pytest
from sqlmodel import Session, select

from claimlens.embeddings import DIMENSIONS, Embeddings, InputType, VoyageEmbedder
from claimlens.models import Policy, PolicyChunk
from claimlens.retrieval import index_policy, search_policy, split_articles

POLICIES = Path(__file__).parents[2] / "samples" / "policies"


class FakeEmbedder:
    """Mỗi từ cộng 1 vào một chiều, rồi chuẩn hóa độ dài về 1.

    Chỉ "hiểu" trùng từ, KHÔNG hiểu nghĩa. Đủ để test đường ống; chất lượng tìm kiếm thật
    phải đo bằng model thật (bài 17).
    """

    model = "fake-embedding"

    def embed(self, texts: list[str], input_type: InputType) -> Embeddings:
        vectors = []
        for text in texts:
            vector = [0.0] * DIMENSIONS
            for word in text.lower().split():
                # sha256 cho cùng một số ở mọi lần chạy; hash() của Python thì không.
                vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % DIMENSIONS] += 1
            length = sum(v * v for v in vector) ** 0.5 or 1
            vectors.append([v / length for v in vector])
        return Embeddings(vectors, tokens=len(texts))


# Fixture riêng của file này. Nó dùng lại fixture session, rồi trả về chính session đó sau khi đã
# nạp hai hợp đồng. Test khai báo "policies" là có sẵn dữ liệu.
@pytest.fixture
def policies(session: Session) -> Session:
    for policy_id in ("P-001", "P-002"):
        session.add(
            Policy(id=policy_id, deductible_vnd=0, coverage_percent=100, annual_limit_vnd=1)
        )
    session.commit()
    for policy_id in ("P-001", "P-002"):
        text = (POLICIES / f"{policy_id}.md").read_text(encoding="utf-8")
        index_policy(session, FakeEmbedder(), policy_id, text)
    return session


def test_split_keeps_number_and_title() -> None:
    [first, second] = split_articles("# Tên\n\n## Điều 1. A\nmột\n\n## Điều 2. B\nhai\n")

    assert (first.number, first.title, first.content) == (1, "A", "Điều 1. A\nmột")
    assert second.content == "Điều 2. B\nhai"


def test_indexing_twice_does_not_duplicate(policies: Session) -> None:
    before = len(policies.exec(select(PolicyChunk)).all())
    text = (POLICIES / "P-001.md").read_text(encoding="utf-8")

    index_policy(policies, FakeEmbedder(), "P-001", text)

    assert len(policies.exec(select(PolicyChunk)).all()) == before == 36


def test_search_stays_inside_the_policy(policies: Session) -> None:
    hits = search_policy(policies, FakeEmbedder(), "P-001", "Loại trừ thai sản sinh con", k=50)

    own = split_articles((POLICIES / "P-001.md").read_text(encoding="utf-8"))
    assert {hit.content for hit in hits} == {article.content for article in own}


def test_search_finds_words_typed_without_diacritics(policies: Session) -> None:
    # Bản giả không coi "giuong" và "giường" là một từ, nên chỉ phần từ khóa tìm ra được.
    hits = search_policy(policies, FakeEmbedder(), "P-001", "giuong dich vu", k=5)

    assert 11 in [hit.article for hit in hits]


def test_an_identical_text_is_the_closest(policies: Session) -> None:
    # Bản giả không hiểu nghĩa, nên chỉ kiểm tra điều chắc chắn: đoạn y hệt phải đứng đầu.
    wanted = split_articles((POLICIES / "P-002.md").read_text(encoding="utf-8"))[7]

    [hit] = search_policy(policies, FakeEmbedder(), "P-002", wanted.content, k=1)

    assert hit.article == 8
    # approx: so số thực có sai số nhỏ. 0.1 + 0.2 == 0.3 là False trong Python, y như trong JS.
    assert hit.distance == pytest.approx(0, abs=1e-6)


def test_vectors_of_another_model_are_ignored(policies: Session) -> None:
    other = FakeEmbedder()
    other.model = "another-model"

    assert search_policy(policies, other, "P-001", "giường") == []


def test_voyage_request_and_order() -> None:
    seen: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        data = [{"index": 1, "embedding": [2.0]}, {"index": 0, "embedding": [1.0]}]
        return httpx.Response(200, json={"data": data, "usage": {"total_tokens": 7}})

    # MockTransport: httpx đưa request cho hàm respond ở trên thay vì ra mạng. Nhờ vậy vừa giả được
    # câu trả lời, vừa xem được request đã gửi (danh sách seen).
    http = httpx.Client(transport=httpx.MockTransport(respond))
    embedder = VoyageEmbedder("secret", "https://example.test/v1/embeddings", "m", http)

    result = embedder.embed(["a", "b"], "query")

    assert result.vectors == [[1.0], [2.0]] and result.tokens == 7
    assert seen[0].headers["authorization"] == "Bearer secret"
    assert json.loads(seen[0].content) == {"input": ["a", "b"], "model": "m", "input_type": "query"}


def test_voyage_error_is_raised_without_the_key() -> None:
    http = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(401)))
    embedder = VoyageEmbedder("secret", "https://example.test", "m", http)

    # "as error": giữ lại lỗi để kiểm tra tiếp. error.value là chính object lỗi.
    with pytest.raises(httpx.HTTPStatusError) as error:
        embedder.embed(["a"], "query")

    assert "secret" not in str(error.value)


def flaky_voyage(*failures: int | Exception) -> tuple[VoyageEmbedder, list[float]]:
    """Voyage giả: lần lượt trả các lỗi đã cho (mã HTTP hoặc exception), sau đó thành công.

    Trả kèm danh sách số giây code ĐỊNH đợi; test không đợi thật.
    """
    left = list(failures)
    waits: list[float] = []

    def respond(request: httpx.Request) -> httpx.Response:
        if left:
            failure = left.pop(0)
            if isinstance(failure, Exception):
                raise failure
            return httpx.Response(failure)
        data = [{"index": 0, "embedding": [1.0]}]
        return httpx.Response(200, json={"data": data, "usage": {"total_tokens": 1}})

    http = httpx.Client(transport=httpx.MockTransport(respond))
    # waits.append thay cho time.sleep: ghi lại số giây rồi chạy tiếp ngay.
    return VoyageEmbedder("secret", "https://example.test", "m", http, wait=waits.append), waits


# Mỗi dòng: (các lỗi gặp phải trước khi thành công, số giây phải đợi).
@pytest.mark.parametrize(
    ("failures", "expected"),
    [
        ([429], [15]),
        ([429, 429], [15, 30]),
        ([503], [1]),
        ([httpx.ConnectError("mất mạng"), 500], [1, 2]),
    ],
)
def test_temporary_errors_are_retried(
    failures: list[int | Exception], expected: list[float]
) -> None:
    embedder, waits = flaky_voyage(*failures)

    assert embedder.embed(["a"], "query").vectors == [[1.0]]
    assert waits == expected


@pytest.mark.parametrize(
    ("failures", "waited"),
    [
        ([429, 429, 429], [15, 30]),  # hết lượt thì bỏ cuộc, không lặp mãi
        ([401], []),  # key sai: gọi lại vẫn sai
        ([400], []),
    ],
)
def test_retrying_stops(failures: list[int], waited: list[float]) -> None:
    embedder, waits = flaky_voyage(*failures)

    with pytest.raises(httpx.HTTPStatusError):
        embedder.embed(["a"], "query")

    assert waits == waited
