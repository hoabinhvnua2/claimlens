# KHÁI NIỆM: reranker
# - Là gì: model nhận CÙNG LÚC câu hỏi và từng đoạn, chấm mức liên quan. Embedding thì đổi mỗi bên
#   thành vector riêng rồi mới so, nên bỏ sót quan hệ giữa hai bên.
# - Mạnh: xếp hạng chính xác hơn. Yếu: phải chạy lại cho mỗi câu hỏi, không tính trước được, chậm
#   và tốn token theo số đoạn.
# - Khi nào dùng: lấy rộng bằng cách rẻ (vector, từ khóa) rồi rerank vài chục đoạn còn lại.
# - Vì sao ở đây: thử xem điều đúng đang đứng thứ 2, 3 có được đẩy lên đầu không.

import httpx


class VoyageReranker:
    def __init__(self, api_key: str, url: str, model: str, http: httpx.Client) -> None:
        self.api_key = api_key
        self.url = url
        self.model = model
        self.http = http

    def rerank(self, query: str, documents: list[str]) -> tuple[list[int], int]:
        """Trả về (vị trí các đoạn, liên quan nhất đứng đầu) và số token đã dùng."""
        response = self.http.post(
            self.url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"query": query, "documents": documents, "model": self.model},
        )
        response.raise_for_status()
        body = response.json()
        best_first = sorted(body["data"], key=lambda item: -item["relevance_score"])
        return [item["index"] for item in best_first], body["usage"]["total_tokens"]
