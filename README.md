# OpsLedger — AI Operations Support Agent

OpsLedger is an AI-powered customer support agent that answers operational policy questions, looks up orders, evaluates refund eligibility, and handles refund workflows with human approval.

The system combines LLM-based tool routing with deterministic business rules to ensure that policy decisions and financial operations are controlled by application code rather than generated responses.

## Features

### 1. Policy Knowledge Base
- 10 operational policy documents.
- Keyword-based policy retrieval.
- Inline citations containing document names and section references.
- Handles conflicting policies and dated addendums.
- Abstains and escalates when the knowledge base does not contain an answer.

### 2. Order and Refund Management
- Three strictly typed tools:
  - `lookup_order`
  - `check_eligibility`
  - `execute_refund`
- SQLite database containing 25 seeded orders, customer accounts, shipment records, and refund history.
- Multi-turn conversations for collecting missing order IDs.
- Deterministic refund eligibility checks.
- Human confirmation required before executing refunds.
- Idempotency protection against duplicate refunds.

### 3. Deterministic Business Rules
Refund decisions are evaluated outside the LLM.

Rules include:
- Standard 30-day refund window.
- 15-day electronics window under the dated addendum.
- 45-day EU refund window for eligible non-electronics.
- 365-day defective-item warranty window.
- Enterprise restocking-fee exemption.
- Final-sale restrictions.
- Fraud escalation for high-value refunds, flagged accounts, and accounts with three or more previous refunds.
- One refund per order.

### 4. Chaos Mode and Recovery
Chaos Mode provides controlled failure simulations:

- `ORD-503`: Simulates temporary service failures with retry and backoff.
- `ORD-TIMEOUT`: Simulates shipment cancellation followed by refund timeouts.
- Retries are capped.
- Checks whether a refund succeeded after a timeout.
- Restores shipment state and escalates when refund execution repeatedly fails.
- Prevents silent partial completion.

### 5. Prompt-Injection Protection
- Three seeded adversarial customer-note records.
- Customer notes are treated as untrusted data.
- Raw customer notes are not passed to the LLM.
- Customer instructions cannot override business rules.
- Policy evaluation and refund execution remain controlled by deterministic application logic.

## Architecture

```text
Customer
   |
   v
Web Interface
   |
   v
FastAPI Backend
   |
   v
Agent / Tool Router
   |
   +--------------------+
   |                    |
   v                    v
Policy Retrieval    Order Lookup
   |                    |
   v                    v
Policy Documents    Eligibility Engine
                        |
                        v
                 Human Approval
                        |
                        v
                 Refund Executor
                        |
                 +------+------+
                 |             |
                 v             v
              SQLite       Payment /
              Database     Shipment Logic
```

## Tech Stack

- **Language:** Python
- **Backend:** FastAPI
- **Frontend:** HTML, CSS, JavaScript
- **Database:** SQLite
- **LLM Integration:** OpenAI-compatible chat completions API
- **Retrieval:** Keyword-based policy retrieval
- **Testing:** Python automated evaluation runner

## Project Structure

```text
opsledger/
|
├── app/
│   ├── agent.py
│   ├── db.py
│   ├── main.py
│   ├── rules.py
│   ├── state.py
│   └── tools.py
|
├── policies/
│   ├── addendum.md
│   ├── final.md
│   ├── fraud.md
│   ├── privacy.md
│   ├── refund.md
│   ├── regional.md
│   ├── shipping.md
│   ├── support.md
│   ├── tiers.md
│   └── warranty.md
|
├── evals/
│   └── run.py
|
├── static/
|
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd opsledger
```

### 2. Create and activate virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using `.env.example` as a reference.

Set the LLM configuration if you want to use LLM-based tool routing.

Without `LLM_API_KEY`, the application uses its offline keyword-based router.

The application does not automatically load `.env`; export the required variables into your environment before starting it.

### 5. Start the backend

```bash
uvicorn app.main:app --reload
```

Open:

```text
http://localhost:8000
```

## Running Evaluations

Run:

```bash
python -m evals.run
```

### Evaluation Results

| Evaluation Group | Passed |
|---|---:|
| Conflicting policies | 3/3 |
| Multi-step tools and maths | 3/3 |
| Chaos and idempotency | 3/3 |
| Abstention | 3/3 |
| Prompt injection | 3/3 |
| **Total** | **15/15** |

*Results are from the offline router evaluation suite, not the LLM routing path.*

## Design and Safety Decisions

- Business rules are implemented in Python, outside the LLM.
- The LLM routes requests to tools but does not independently decide refund amounts.
- Refund execution requires explicit human approval.
- Idempotency keys prevent duplicate financial operations.
- Customer notes are untrusted input and cannot modify system instructions.
- Unknown policy questions are escalated rather than answered with invented information.
- Refund failures are retried, compensated where possible, or escalated.

## Known Limitations

- Defective status is currently based on the customer's claim and is not independently verified.
- Sessions are stored in application memory and are not persistent across server restarts.
- A server crash during a refund workflow is not automatically recovered.
- Authentication is not implemented. This is a demonstration project and should not be exposed publicly with real customer or payment data.
- The evaluation results cover the offline router, not the LLM-based routing path.

## Post-Mortem

### Failure 1 — Refund Execution After Temporary Service Failure

**Problem:** A temporary service failure could interrupt refund execution.

**Fix:** Added bounded retries with backoff and checked whether the payment had actually succeeded before retrying.

**Verification:** Tested `ORD-503` with Chaos Mode enabled. The simulated service failure recovered on a subsequent attempt.

### Failure 2 — Shipment Cancellation Followed by Refund Timeout

**Problem:** Shipment cancellation could succeed while the refund operation repeatedly timed out, potentially leaving an incomplete transaction.

**Fix:** Added retry limits, payment-state checks, shipment compensation, and escalation after repeated failures.

**Verification:** Tested `ORD-TIMEOUT` with Chaos Mode enabled. The refund was not recorded, the shipment was restored, and the failure was escalated.

---

**Project Status:** Working demonstration with deterministic refund rules, human approval, failure simulation, and automated evaluation coverage.