from fastapi import FastAPI

app = FastAPI(title="ClaimLens API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
