# KHÁI NIỆM: engine và session
# - Là gì: engine giữ các kết nối tới database (connection pool). Session là một "phiên làm việc":
#   gom các thay đổi rồi ghi xuống khi commit(). Gần giống DataSource và EntityManager của TypeORM.
# - Mạnh: tái sử dụng kết nối, có transaction. Yếu: phải nhớ commit(), quên là mất thay đổi.
# - Khi nào dùng: mọi ứng dụng dùng SQLModel hay SQLAlchemy. Mỗi request một session.
# - Vì sao ở đây: để request này không thấy dữ liệu dở dang của request khác.
#
# KHÁI NIỆM: generator (yield)
# - Là gì: hàm tạm dừng ở yield, đưa giá trị ra, rồi chạy tiếp phần sau. Giống function* của JS.
# - Mạnh: viết "mở, dùng, đóng" trong một hàm. Yếu: khó đọc nếu mới gặp.
# - Khi nào dùng: tài nguyên cần dọn sau khi dùng.
# - Vì sao ở đây: FastAPI chạy phần sau yield khi request xong. Cách khác: tự gọi close().

from collections.abc import Iterator

from sqlmodel import Session, create_engine

from claimlens.config import get_settings

# Tạo engine chưa kết nối gì cả; câu truy vấn đầu tiên mới kết nối.
engine = create_engine(get_settings().database_url)


def get_session() -> Iterator[Session]:
    # "with" tự đóng session khi ra khỏi khối, kể cả khi có lỗi (giống try/finally).
    with Session(engine) as session:
        yield session
