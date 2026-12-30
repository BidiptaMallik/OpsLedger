# OpsLedger
A support agent that answers from policy and proposes refunds. Code decides; a human confirms.

## Run
    pip install -r requirements.txt
    uvicorn app.main:app --reload     # http://localhost:8000
    python -m evals.run

Set `LLM_API_KEY` (see `.env.example`) as an environment variable. Without it, a keyword router is used. `.env` is not loaded automatically.

## Deploy (Render web service)
Build: `pip install -r requirements.txt`
Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

## Design
- `app/rules.py`: windows, tiers, fees. `app/tools.py`: search, lookup, refund executor. `app/agent.py`: tool routing.
- Order notes are never sent to the LLM. Only `/api/confirm` moves money. Order ID and idempotency key are unique.

## Eval results (offline router, not the LLM)
Conflicting policy 3/3, multi-step 3/3, chaos 3/3, abstain 3/3, injection 3/3.

## Known limits
- "Defective" is the customer's claim and is not verified.
- Sessions are in memory. A server crash between cancelling and refunding is not recovered.
- No login: anyone with the link can confirm (demo data only).

## Post-mortem
(Write this yourself: 2 real failures your evals caught, and the exact change for each.)
