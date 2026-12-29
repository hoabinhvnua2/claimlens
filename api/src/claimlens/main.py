# KHÁI NIỆM: decorator và APIRouter
# - Là gì: @app.get("/health") đăng ký hàm ngay bên dưới làm handler, giống @Get() của NestJS.
#   APIRouter gom các route cùng nhóm, giống một controller.
# - Mạnh: ít code, tự sinh trang /docs. Yếu: các route cố định phải khai báo trước route có tham số.
# - Khi nào dùng router: khi có từ một nhóm route trở lên.
# - Vì sao ở đây: route hồ sơ nằm riêng trong routers/claims.py để main.py gọn.

from fastapi import FastAPI

from claimlens.request_log import setup_logging
from claimlens.routers import claims

app = FastAPI(title="ClaimLens API")
setup_logging(app)
app.include_router(claims.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
