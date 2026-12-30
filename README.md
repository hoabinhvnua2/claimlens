# ClaimLens

[![CI](https://github.com/hoabinhvnua2/claimlens/actions/workflows/ci.yml/badge.svg)](https://github.com/hoabinhvnua2/claimlens/actions/workflows/ci.yml)

AI-assisted review of hospital insurance claims: read invoices and discharge papers, check them with rules in code, and let an agent propose a decision that a human reviewer confirms. **All data is synthetic.** This is a learning project, not a product.

## What it does

1. A reviewer uploads a PDF or a photo. Claude reads it into a validated schema.
2. Code checks required fields, totals and dates, and shows warnings.
3. On request, an agent reads the claim, searches the clauses of its policy, has code compute the payout and proposes `approve`, `reject` or `needs_more_info`, citing the articles behind every excluded line.
4. The reviewer corrects and decides. This is the only path that changes a claim's decision.

A read-only MCP server exposes claims and policy clauses to Claude Desktop.

## Rules the code enforces

- Money is calculated in code, never by the model.
- No tool can approve, reject or pay a claim.
- The agent cannot propose approval while a claim has warnings, or cite a clause it was not shown.
- Patient names are masked in API responses, logs and agent prompts. Diagnoses are not.
- Text inside documents is data, never instructions.

## Stack

FastAPI, SQLModel, PostgreSQL with pgvector, Alembic, Claude, Voyage AI embeddings, React and TypeScript. The retrieval pipeline is written by hand, without a framework.

## Measured results

Each number comes from a real run on synthetic data, on the date in the linked report. The samples were written by the project itself, so treat them as optimistic.

| What | Result | Details |
| --- | --- | --- |
| Extraction, `claude-haiku-5-5`, 18 documents, one run | all 7 fields right on 18/18, about $0.0006 and 2.3 s per document | [report](docs/ket-qua-eval.md) |
| Clause search (vector + keyword), 30 questions | recall@5 0.97, MRR 0.79 | [report](docs/ket-qua-retrieval.md) |
| Agent recommendation, 20 cases run 3 times | 51/60 correct, 15/20 cases correct every time, no wrong `approve`, about $0.0032 per run | [report](docs/ket-qua-agent.md) |
| Explanations scored by an LLM judge, 20 cases | accurate 18/20, grounded 13/20, useful 13/20 | [report](docs/ket-qua-agent.md) |

## Known limits

- Documents are clean, printed and machine-made. No handwriting, no crumpled paper. One correct run does not show resistance to prompt injection.
- The payout does not subtract what public health insurance already paid.
- Policies do not state the price of a standard bed, so bed surcharges cannot be decided.
- Pre-existing conditions and filing deadlines are not checked: there is no data for them.
- A cited article is proven to exist and to have been read, not to be applied correctly.
- The free tier of Voyage rate-limits quickly, which slows the agent down.
- The MCP server has no authentication. Run it only on your own machine.

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/) and Node 26. Extraction and the agent call the Claude API, which **costs money**. Clause search needs a Voyage API key.

Copy `.env.example` to `.env` and set:

- `POSTGRES_PASSWORD`, and the same password inside `DATABASE_URL`
- `REVIEWER_KEYS`: a long random string of your own
- `ANTHROPIC_API_KEY` and `VOYAGE_API_KEY`

Then, from the repository root:

```bash
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python scripts/seed_policies.py

cd api
uv sync
uv run python scripts/index_policies.py   # needs VOYAGE_API_KEY

cd ../web
npm ci
npm run dev
```

Open http://localhost:5173, sign in with your reviewer key and upload `samples/hoso_01.pdf` under policy `P-001`. The API docs are at http://127.0.0.1:8000/docs.

Without the two API keys the app still starts and tests still pass, but uploaded documents end up `failed`, and the agent and clause search do not work.

### Claude Desktop

Add this to `claude_desktop_config.json`, with your own path, then restart the app. The database must be running.

```json
{
  "mcpServers": {
    "claimlens": {
      "command": "uv",
      "args": ["--directory", "/path/to/claimlens/api", "run", "python", "-m", "claimlens.mcp_server"]
    }
  }
}
```

## Tests

```bash
docker compose up -d db

cd api
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest

cd ../web
npm test && npm run build
```

Tests use fake Claude and Voyage clients and are blocked from reaching the network.

## Layout

| Path | Content |
| --- | --- |
| `api/` | backend, migrations, scripts and tests ([notes in Vietnamese](api/README.md)) |
| `web/` | review screen |
| `samples/` | synthetic documents, policies and expected answers |
| `docs/` | measured results, and the learning plan in Vietnamese ([docs/plan](docs/plan/README.md)) |

Code comments are in Vietnamese: the project is built to learn from.

## Not done yet

Agent memory, prompt versioning experiments and operations (cost and latency tracking, regression evals).
