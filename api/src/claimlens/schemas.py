# KHÁI NIỆM: structured output
# - Là gì: gửi kèm một JSON Schema, API ép câu trả lời đúng khuôn đó. Giống khai báo DTO cho
#   response của model. SDK tự đổi class Pydantic thành schema và đọc kết quả thành object.
# - Mạnh: không phải tự tách chữ, không lo JSON hỏng. Yếu: chỉ đảm bảo ĐÚNG KHUÔN, không đảm
#   bảo ĐÚNG NỘI DUNG; bị cắt giữa chừng hoặc bị từ chối thì vẫn có thể lệch khuôn.
# - Khi nào dùng: code phía sau cần đọc từng trường. Cách khác: tool use, hoặc dặn "trả JSON".
# - Vì sao ở đây: kết quả đi thẳng vào database.
#
# Mọi trường đều BẮT BUỘC nhưng được phép None (không có "= None"):
# - Cho phép None: giấy thiếu thông tin thì model có lối trả "không có", không phải bịa.
# - Bắt buộc: model không được lặng lẽ bỏ qua một trường.
#
# description trong Field được gửi cho model, nên nó cũng là một phần của prompt.

from datetime import date

from pydantic import BaseModel, Field


class ExtractedItem(BaseModel):
    description: str | None = Field(description="Name of the charge, exactly as printed")
    amount_vnd: int | None = Field(description="Line amount in VND, digits only")


class ClaimData(BaseModel):
    patient_name: str | None
    hospital: str | None
    admission_date: date | None
    discharge_date: date | None
    diagnosis: str | None
    total_vnd: int | None = Field(
        description="Total cost of the treatment as printed, before any insurance deduction"
    )
    line_items: list[ExtractedItem]
