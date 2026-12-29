from fastapi import FastAPI

from claimlens.routers import claims

app = FastAPI(title="ClaimLens API")
app.include_router(claims.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
