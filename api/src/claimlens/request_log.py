# KHÁI NIỆM: middleware
# - Là gì: hàm bọc ngoài MỌI request: chạy trước route, gọi route, rồi chạy tiếp sau đó.
#   Giống middleware của Express, hoặc Interceptor của NestJS.
# - Mạnh: viết một lần, áp cho cả app. Yếu: chạy cả với request không cần; lỗi ở đây làm hỏng
#   mọi route.
# - Khi nào dùng: log, đo thời gian, header chung.
# - Vì sao ở đây: muốn tự quyết định CHÍNH XÁC cái gì được ghi log, kể cả khi có lỗi.
#
# Luật: log chỉ có phương thức, đường dẫn, mã trạng thái, số hồ sơ. Không query string, không
# body, không header (có API key), không nội dung lỗi (có thể chứa tên người bệnh).

import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

logger = logging.getLogger("claimlens.request")


def setup_logging(app: FastAPI) -> None:
    # Mọi logger tên "claimlens.*" dùng chung handler này. Không có nó thì logger.info bị bỏ qua.
    package_logger = logging.getLogger("claimlens")
    if not package_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        package_logger.addHandler(handler)
        package_logger.setLevel(logging.INFO)
    # Tắt log mặc định của uvicorn: nó ghi cả query string.
    logging.getLogger("uvicorn.access").disabled = True
    app.middleware("http")(log_request)


async def log_request(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    # async/await giống JavaScript. call_next chạy phần còn lại và trả về response.
    error_type = None
    try:
        response = await call_next(request)
    except Exception as error:  # noqa: BLE001 - chặn traceback vì nội dung lỗi có thể lộ dữ liệu
        error_type = type(error).__name__
        response = JSONResponse({"detail": "Lỗi máy chủ"}, status_code=500)

    # Ghi MẪU đường dẫn ("/claims/{claim_id}"), không ghi đường dẫn thô: ai đó có thể gõ tên
    # người bệnh vào URL.
    route = request.scope.get("route")
    path = getattr(route, "path", "(không khớp route nào)")
    claim_id = str(request.path_params.get("claim_id", ""))
    logger.info(
        "%s %s %s claim=%s%s",
        request.method,
        path,
        response.status_code,
        claim_id if claim_id.isdigit() else "-",
        f" error={error_type}" if error_type else "",
    )
    return response
