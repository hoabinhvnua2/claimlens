# KHÁI NIỆM: full-text search (tìm từ khóa) của PostgreSQL
# - Là gì: to_tsvector cắt đoạn văn thành từ, tsquery là các từ cần tìm, ts_rank chấm điểm khớp.
# - Mạnh: có sẵn, miễn phí, đúng với mã số và tên riêng. Yếu: khác chữ cùng nghĩa thì trượt; không
#   có sẵn bộ tách từ tiếng Việt nên "bồi thường" bị coi là hai từ rời "bồi" và "thường".
# - Khi nào dùng: người hỏi dùng đúng từ trong tài liệu.
# - Vì sao ở đây: thử xem có bù được chỗ vector yếu (câu không dấu) không.
#
# KHÁI NIỆM: unaccent
# - Extension của PostgreSQL bỏ dấu: "giường" -> "giuong". Bỏ dấu cả hai bên thì câu không dấu khớp
#   được. Đổi lại, các từ khác nghĩa bị nhập làm một ("mổ", "mỡ", "mở" đều thành "mo").
#
# KHÁI NIỆM: RRF (Reciprocal Rank Fusion)
# - Là gì: gộp nhiều bảng xếp hạng. Mỗi đoạn được cộng 1 / (60 + hạng) ở từng bảng.
# - Mạnh: chỉ cần thứ hạng, không phải quy đổi điểm của hai cách tìm về cùng thang.
# - Yếu: coi hai bảng đáng tin như nhau, bảng kém sẽ kéo bảng tốt xuống.

from sqlalchemy import text
from sqlmodel import Session

# unnest(...) biến một mảng thành các dòng, nên tìm được mà không cần tạo bảng.
# plainto_tsquery nối các từ bằng "&" (phải có ĐỦ mọi từ, câu hỏi dài sẽ không khớp gì), nên đổi
# thành "|" (có từ nào cũng được, khớp nhiều thì điểm cao).
KEYWORD_SQL = text("""
    WITH q AS (
        SELECT replace(plainto_tsquery('simple', unaccent(:query))::text, '&', '|')::tsquery AS words
    )
    SELECT c.position
    FROM unnest(CAST(:contents AS text[])) WITH ORDINALITY AS c(content, position), q
    WHERE to_tsvector('simple', unaccent(c.content)) @@ q.words
    ORDER BY ts_rank(to_tsvector('simple', unaccent(c.content)), q.words) DESC, c.position
""")


def keyword_rank(session: Session, query: str, contents: list[str]) -> list[int]:
    """Vị trí (từ 0) của các đoạn có chứa từ trong câu hỏi, khớp nhất đứng đầu.

    Cần extension unaccent. Đoạn không khớp từ nào thì không có trong danh sách.
    """
    rows = session.connection().execute(KEYWORD_SQL, {"query": query, "contents": contents})
    return [row.position - 1 for row in rows]


def reciprocal_rank_fusion(rankings: list[list[int]], c: int = 60) -> list[int]:
    """Gộp các bảng xếp hạng. c=60 là giá trị thường dùng: làm chênh lệch giữa các hạng đầu nhỏ lại."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0.0) + 1 / (c + rank)
    return sorted(scores, key=lambda item: (-scores[item], item))  # bằng điểm thì số nhỏ trước
