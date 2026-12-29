# Development image: Python 3.12 with uv.
FROM ghcr.io/astral-sh/uv:python3.12-trixie-slim

WORKDIR /app

# Keep the environment outside /app, so the mounted Windows .venv is not used.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH

# Dependencies first: this layer is rebuilt only when they change.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-install-project

COPY . .
RUN uv sync --locked

CMD ["fastapi", "dev", "src/claimlens/main.py", "--host", "0.0.0.0", "--port", "8000"]
