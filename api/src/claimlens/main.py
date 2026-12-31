# KHÁI NIỆM: decorator và APIRouter
# - Là gì: @app.get("/health") đăng ký hàm ngay bên dưới làm handler, giống @Get() của NestJS.
#   APIRouter gom các route cùng nhóm, giống một controller.
# - Mạnh: ít code, tự sinh trang /docs. Yếu: các route cố định phải khai báo trước route có tham số.
# - Khi nào dùng router: khi có từ một nhóm route trở lên.
# - Vì sao ở đây: route hồ sơ nằm riêng trong routers/claims.py để main.py gọn.

import logging

import httpx
from anthropic import APIError
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from claimlens.request_log import setup_logging
from claimlens.routers import claims

app = FastAPI(title="ClaimLens API")
setup_logging(app)
app.include_router(claims.router)

logger = logging.getLogger("claimlens")


# KHÁI NIỆM: exception handler
# - Là gì: một chỗ đổi một loại lỗi thành response, cho mọi route. Giống ExceptionFilter của NestJS.
# - Mạnh: route không phải try/except lặp lại. Yếu: nhìn route không thấy lỗi được xử lý ở đâu.
# - Khi nào dùng: lỗi mà route nào cũng xử lý giống nhau.
# - Vì sao ở đây: mất mạng, hết hạn mức hay key sai là lỗi của dịch vụ AI (502), không phải lỗi
#   500 không lời giải thích.
@app.exception_handler(APIError)
async def ai_error_handler(request: Request, error: APIError) -> JSONResponse:
    logger.error("Claude API lỗi: %s", type(error).__name__)  # chỉ ghi loại lỗi
    return JSONResponse(
        status_code=502, content={"detail": "Dịch vụ AI không phản hồi, hãy thử lại"}
    )


# Voyage được gọi bằng httpx thuần (embeddings.py): mất mạng hay 429 đều là lỗi con của HTTPError.
@app.exception_handler(httpx.HTTPError)
async def search_error_handler(request: Request, error: httpx.HTTPError) -> JSONResponse:
    logger.error("Tìm điều khoản lỗi: %s", type(error).__name__)
    return JSONResponse(
        status_code=502, content={"detail": "Dịch vụ tìm điều khoản không phản hồi, hãy thử lại"}
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
