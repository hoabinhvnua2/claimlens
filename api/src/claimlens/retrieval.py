# KHÁI NIỆM: RAG (Retrieval-Augmented Generation)
# - Là gì: TÌM những đoạn liên quan trong tài liệu trước, rồi mới đưa đúng các đoạn đó cho LLM.
#   File này là phần "tìm"; bài 19 nối với agent.
# - Mạnh: tài liệu dài bao nhiêu cũng được, rẻ hơn gửi cả bộ, trích dẫn được nguồn. Yếu: tìm sót
#   đoạn nào thì model không biết đoạn đó tồn tại.
# - Khi nào dùng: tài liệu lớn hơn mức nên nhét vào prompt, hoặc cần dẫn nguồn.
# - Vì sao ở đây: viết tay, không dùng framework (LangChain...), để hiểu từng bước.
#
# KHÁI NIỆM: chunking (cắt đoạn)
# - Đoạn quá ngắn thì mất ngữ cảnh; quá dài thì một vector phải gánh nhiều ý nên tìm không trúng.
# - Ở đây cắt theo "Điều": ranh giới có sẵn và cũng là đơn vị để trích dẫn.
#
# KHÁI NIỆM: cosine distance
# - Đo góc giữa hai vector: 0 là cùng hướng (rất giống), càng lớn càng khác.
# - Dùng để XẾP HẠNG; không có một ngưỡng chung nào nghĩa là "đúng".
#
# KHÁI NIỆM: index HNSW (chưa dùng)
# - Tìm gần đúng rất nhanh trên nhiều vector, đổi lại có thể sót kết quả và tốn RAM. Vài chục dòng
#   thì quét hết vẫn nhanh và chính xác tuyệt đối, nên chưa tạo.

import re
from dataclasses import dataclass

from sqlalchemy import delete
from sqlmodel import Session, col, select

from claimlens.embeddings import Embedder
from claimlens.hybrid import keyword_rank, reciprocal_rank_fusion
from claimlens.models import PolicyChunk

# (?m): ^ và $ khớp đầu và cuối TỪNG DÒNG. Hai cặp ngoặc bắt số điều và tiêu đề.
ARTICLE = re.compile(r"(?m)^## Điều (\d+)\. (.+)$")


@dataclass
class Article:
    number: int
    title: str
    content: str  # gồm cả số điều và tiêu đề, để vector "biết" đoạn đang nói về gì


@dataclass
class Hit:
    article: int
    title: str
    content: str
    distance: float  # khoảng cách vector, càng nhỏ càng gần nghĩa; KHÔNG phải thứ tự kết quả


def split_articles(text: str) -> list[Article]:
    """Cắt file điều khoản thành từng Điều. Phần trước Điều 1 (tên hợp đồng) bị bỏ."""
    # split với regex có ngoặc trả về: [phần đầu, số, tiêu đề, thân, số, tiêu đề, thân, ...]
    parts = ARTICLE.split(text)
    articles = []
    for i in range(1, len(parts), 3):
        number, title, body = int(parts[i]), parts[i + 1].strip(), parts[i + 2].strip()
        articles.append(Article(number, title, f"Điều {number}. {title}\n{body}"))
    return articles


def index_policy(session: Session, embedder: Embedder, policy_id: str, text: str) -> int:
    """Thay toàn bộ đoạn của một hợp đồng. Chạy lại không bị trùng. Trả về số token đã dùng."""
    articles = split_articles(text)
    if not articles:
        raise ValueError(f"Không tìm thấy điều nào cho hợp đồng {policy_id}")
    # Gọi API TRƯỚC khi xóa: nếu lỗi thì dữ liệu cũ còn nguyên.
    result = embedder.embed([article.content for article in articles], "document")

    session.exec(delete(PolicyChunk).where(col(PolicyChunk.policy_id) == policy_id))
    # zip: đi song song hai danh sách. strict=True: lệch số lượng thì báo lỗi ngay.
    for article, vector in zip(articles, result.vectors, strict=True):
        chunk = PolicyChunk(
            policy_id=policy_id,
            article=article.number,
            title=article.title,
            content=article.content,
            embedding_model=embedder.model,
            embedding=vector,
        )
        session.add(chunk)
    session.commit()  # xóa và thêm trong cùng một transaction
    return result.tokens


def policy_clauses(session: Session, policy_id: str) -> list[PolicyChunk]:
    """Toàn bộ điều khoản của một hợp đồng, theo số Điều."""
    statement = select(PolicyChunk).where(PolicyChunk.policy_id == policy_id)
    return list(session.exec(statement.order_by(col(PolicyChunk.article))))


def search_policy(
    session: Session, embedder: Embedder, policy_id: str, query: str, k: int = 5
) -> list[Hit]:
    """k đoạn liên quan nhất, CHỈ trong hợp đồng policy_id: gộp tìm theo nghĩa và theo từ khóa.

    Cách gộp và lý do chọn: hybrid.py và docs/ket-qua-retrieval.md.
    """
    return search_policy_many(session, embedder, policy_id, [query], k)


def search_policy_many(
    session: Session, embedder: Embedder, policy_id: str, queries: list[str], k: int = 5
) -> list[Hit]:
    """Như search_policy cho nhiều câu, nhưng chỉ tốn MỘT request embed.

    Mỗi câu lấy k đoạn; đoạn trùng giữa các câu chỉ xuất hiện một lần.
    """
    vectors = embedder.embed(queries, "query").vectors
    found: dict[int, Hit] = {}  # số điều -> đoạn; dict giữ thứ tự thêm vào
    for query, vector in zip(queries, vectors, strict=True):
        for hit in rank_chunks(session, embedder.model, policy_id, query, vector)[:k]:
            found.setdefault(hit.article, hit)  # đã có thì giữ bản đầu
    return list(found.values())


def rank_chunks(
    session: Session, model: str, policy_id: str, query: str, vector: list[float]
) -> list[Hit]:
    """Xếp hạng mọi đoạn của một hợp đồng cho một câu đã embed."""
    # cosine_distance thành toán tử <=> của pgvector.
    distance = col(PolicyChunk.embedding).cosine_distance(vector)  # type: ignore[attr-defined]
    statement = (
        select(PolicyChunk, distance.label("distance"))
        # WHERE chạy trước khi xếp hạng: đoạn của hợp đồng khác không thể lọt vào.
        .where(PolicyChunk.policy_id == policy_id)
        .where(PolicyChunk.embedding_model == model)
        .order_by(col(PolicyChunk.article))
    )
    # Lấy mọi điều của MỘT hợp đồng (vài chục dòng) để xếp hạng hai cách rồi gộp.
    rows = list(session.exec(statement))
    by_meaning = sorted(range(len(rows)), key=lambda i: rows[i][1])  # khoảng cách nhỏ đứng trước
    by_words = keyword_rank(session, query, [chunk.content for chunk, _ in rows])
    best = reciprocal_rank_fusion([by_meaning, by_words])
    return [
        Hit(chunk.article, chunk.title, chunk.content, float(d))
        for chunk, d in (rows[i] for i in best)
    ]
