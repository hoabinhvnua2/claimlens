# ClaimLens

AI-assisted review of hospital insurance claims: extract data from invoices and discharge papers, check it with rules in code, and let an agent propose a decision that a human reviewer confirms. Synthetic data only.

This is also a learning project, built step by step.

## Status

Planning. Only the project skeleton exists; none of the features below are implemented yet.

## Planned design

- **API:** Python, FastAPI, PostgreSQL, SQLModel, Alembic
- **Extraction:** Claude reads each document into a validated schema
- **Checks:** totals, dates and required fields are verified in code
- **Agent:** looks up the policy, has code calculate the payout and explains a proposal
- **Review screen:** React and TypeScript
- **Also:** MCP server, accuracy evaluation on labelled samples, agent memory

## Principles

- Money is calculated in code, never by the model.
- Only a human reviewer can approve or reject a claim.
- Patient names are masked in API responses, logs and agent prompts.

## Roadmap

The step-by-step learning plan (in Vietnamese) is in [docs/plan](docs/plan/README.md).
