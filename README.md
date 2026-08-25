# Opportunity Distribution System

Ingests sales opportunities and distributes them fairly across nodes within a
territory, minimizing the variance of gained commission independently for the
**WON** and **LOST** tracks.

## Setup

Requires a running local PostgreSQL instance.

```bash
uv sync
cp .env.example .env          # point DATABASE_URL at your Postgres
createdb opp_allocation
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

API docs at `http://localhost:8000/docs`.

## Frontend (React + Vite)

The frontend lives in `frontend/` and expects the backend auth/dashboard routes
under `/api/*`.

```bash
cd frontend
npm install
npm run dev
```

By default, Vite proxies `/api` requests to `http://localhost:8000`.
Do not set `VITE_USE_MOCK=true` when you want real backend/database data.

Default admin credentials after migration/startup:

- username: `admin`
- password: `admin`

### Frontend-only mock mode (no backend/database)

If you want to check only the frontend without backend or Postgres:

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

`frontend/.env.example` sets `VITE_USE_MOCK=true`, which enables in-memory mock
responses for login, dashboard, rep dashboard, and create user flow.

## Tests

```bash
uv run pytest
```

Unit tests cover `IndexedMinHeap` in isolation (no DB). Integration tests run
against in-memory SQLite for portability; the models are dialect-agnostic, so
the same code targets Postgres in production.

## How it works

Each territory owns **two** indexed min-heaps — one per track — keyed by node,
ordered by that node's gained commission. When an opportunity's revenue arrives,
`commission = revenue * commission_rate` is computed and the opportunity is
assigned to the heap's current minimum node. Ties break by insertion order, so
the longest-waiting node wins.

**The database is the source of truth; the heaps are a derived cache.** Every
transaction commits to Postgres *before* the in-memory heap is mutated, so a
crash in between self-heals — `TerritoryHeapRegistry.rebuild()` reconstructs the
heaps from node balances on startup.

Key behaviors:

| Event | Behavior |
|---|---|
| Revenue first set | Assigned to the min-commission node in its territory (§3.3) |
| Revenue revised while `DISTRIBUTED` | Same node keeps it; only the delta is applied — no reassignment |
| Revenue revised while `POOLED` | Updated in place, no heap interaction |
| `predicted_class` flips while `DISTRIBUTED` | Commission moves between tracks on the **same** node |
| New node joins | Seeded at the territory **median** per track, so it isn't flooded |
| Node deleted | Soft-deleted; its opportunities return to `POOLED` and redistribute in **descending commission order** |

Batches always distribute highest-commission-first, since heap state changes
after each pick and the largest allocations should be locked against the true
minimum.

### Audit trail

`distribution_transactions` is an immutable ledger of every commission
movement. `GET /admin/consistency-check` verifies that ledger sums plus median
seeds equal node balances, and that live heap values agree — use it to detect
drift.

## Salesforce boundary

The ingestion endpoint speaks the **internal** model, never raw Salesforce
columns. `app/adapters/salesforce_ingest.py` is the only module permitted to
name Salesforce fields (`Id → external_id`, `Amount → revenue`). A null
`Amount` is a valid unquoted state, not bad data — the opportunity simply
waits in `POOLED`.

Two open seams:

- **`territory_id` is unresolved.** All six candidate Salesforce territory
  fields are >98% null in the sample export, so none is canonical. Swap
  `resolve_territory()` in the adapter once the mapping is decided; callers
  currently supply an already-resolved `territory_id`.
- **`predicted_class` has no Salesforce counterpart.** It comes from a separate
  upstream ML prediction service and is an opaque required field on the
  ingestion payload.

`commission_rate` likewise arrives per-opportunity on the payload.

## v1 non-goals

Single-instance only — no distributed locks or multi-worker safety. Row-level
`SELECT ... FOR UPDATE` guards against interleaved async requests within the
one process.
