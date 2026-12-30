# KHÁI NIỆM: exception tự định nghĩa
# - Là gì: class lỗi riêng, kế thừa Exception. Giống class extends Error trong TypeScript, hoặc
#   HttpException của NestJS nhưng không dính gì tới HTTP.
# - Mạnh: bắt đúng loại lỗi mình muốn, lỗi khác (bug, database) vẫn nổi lên bình thường.
#   Yếu: thêm một class phải nhớ dùng.
# - Khi nào dùng: lỗi nghiệp vụ mà nơi gọi cần xử lý khác với lỗi hệ thống.
# - Vì sao ở đây: lỗi loại này được gửi lại cho model để nó tự sửa. Lỗi hệ thống thì không,
#   vì nội dung của nó có thể chứa dữ liệu cá nhân.


class ClaimError(Exception):
    """Yêu cầu không làm được. Câu báo lỗi không được chứa dữ liệu cá nhân."""


class StaleClaimError(ClaimError):
    """Hồ sơ đổi trong lúc đang xử lý."""
