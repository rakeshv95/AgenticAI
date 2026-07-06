# eComBot — TechZone Electronics Support

> **Capstone project for the Google ADK course.**  
> Built incrementally: Day 01 → Day 07. Each layer is live and tested.

---

## What eComBot does

Production-oriented multi-agent AI support and sales platform for **TechZone** — an electronics e-commerce store (smartphones, TV decoders, accessories).

| Customer ask | How eComBot handles it |
|---|---|
| "Where is my order ORD-001?" | `get_order_status` → status, carrier, ETA |
| "Cancel ORD-004" | `cancel_order` → validates status, confirms cancellation |
| "Phones under ₹20,000?" | `lookup_product` → filters by budget |
| "What warranty does the TV have?" | RAG → grounded answer from knowledge base |
| "Compare Galaxy A55 vs Redmi Note 13" | Sales Agent (deep model, ReAct) |
| Unknown product / policy | Hallucination guard → graceful fallback |

---

## Project structure

```
ecombot/
├── docker-compose.yml               Day 04 — Redis + PostgreSQL infrastructure
├── demo.py                          Interactive REPL (all days)
├── session.py                       Runner + session factory
├── requirements.txt
├── .env.example
│
├── data/
│   ├── products.json                8 products — specs, warranty, pricing
│   └── faq.json                     10 FAQ entries — returns, warranty, delivery
│
├── scripts/
│   └── init_db.sql                  DB schema + seed data (auto-runs on Docker start)
│
├── src/
│   ├── config/
│   │   ├── settings.py              All config from env vars (pg, redis, models, rag)
│   │   └── routing.py               Day 07 — LiteLLM Router, classify_query()
│   │
│   ├── services/                    Day 04
│   │   ├── db.py                    PostgreSQL connection pool (psycopg2)
│   │   ├── session_service.py       Backend selector: memory | redis | database
│   │   └── history_service.py       Durable conversation history in PostgreSQL
│   │
│   ├── rag/                         Day 05-06
│   │   ├── embed_catalog.py         Build ChromaDB index from data/*.json
│   │   └── retriever.py             Semantic retrieval + hallucination guard
│   │
│   ├── tools/
│   │   └── order_tools.py           get_order_status, cancel_order, lookup_product,
│   │                                 save_customer_name, get_session_summary
│   │                                 (PostgreSQL-backed, mock fallback)
│   │
│   └── agents/
│       ├── support_agent.py         root_agent — RAG + routing, Day 01-07
│       ├── sales_agent.py           deep-support model, ReAct pattern
│       ├── product_agent.py         catalog specs specialist
│       └── support_instructions_v1/v2/v3.txt   Day 02 persona variants
│
└── tests/
    ├── test_support_agent_manual.md  Scenario test log (Days 01-03)
    ├── test_prompt_variants.md       Instruction v1/v2/v3 comparison (Day 02)
    └── test_rag_manual.md            RAG retrieval test log (Day 05-06)
```

---

## Quick start

### Day 01-03 (no infrastructure needed)

```bash
cd "Agentic AI/ecombot"
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env               # add OPENROUTER_API_KEY

python3 demo.py                    # support agent REPL (memory backend)
python3 demo.py --agent sales      # sales agent
python3 demo.py --agent product    # product info agent
adk web .                          # ADK Web UI
```

### Day 04 (PostgreSQL + Redis persistence)

```bash
# Edit .env — set SESSION_BACKEND=database + PG_* + REDIS_* values
docker compose up -d               # starts postgres + redis
SESSION_BACKEND=database python3 demo.py
```

### Day 05-06 (RAG — run once to build index)

```bash
python3 -m src.rag.embed_catalog   # indexes data/products.json + data/faq.json
python3 demo.py                    # RAG is active automatically if index exists
```

### Day 07 (routing is always on)

Each turn prints `[ROUTE: fast-faq]` or `[ROUTE: deep-support]` before the response.
Override model groups via env vars:
```bash
FAST_MODEL=openrouter/google/gemini-2.5-flash
DEEP_MODEL=openrouter/google/gemini-2.5-pro
BACKUP_MODEL=openrouter/openai/gpt-4o-mini
```

---

## Day-by-day feature map

| Day | Feature | Key files |
|-----|---------|-----------|
| 01-02 | Basic agent + 3 persona variants | `support_agent.py`, `support_instructions_v*.txt` |
| 03 | Tool calling + in-memory session state | `order_tools.py` |
| 04 | PostgreSQL tools + Redis sessions + conversation history | `services/`, `docker-compose.yml`, `scripts/init_db.sql` |
| 05-06 | RAG grounding + hallucination guard | `rag/`, `data/` |
| 07 | LiteLLM fast-faq / deep-support routing + fallback | `config/routing.py` |

---

## Environment variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPENROUTER_API_KEY` | **Yes** | — | LLM + embeddings via OpenRouter |
| `SESSION_BACKEND` | No | `memory` | `memory` \| `redis` \| `database` |
| `PG_HOST/PORT/DB/USER/PASSWORD` | Day 04+ | `localhost/5432/ecombot/ecombot` | PostgreSQL |
| `REDIS_HOST/PORT/PASSWORD` | Day 04+ | `localhost/6379` | Redis |
| `FAST_MODEL` | No | `gemini-2.5-flash` | fast-faq route model |
| `DEEP_MODEL` | No | `gemini-2.5-pro` | deep-support route model |
| `BACKUP_MODEL` | No | `gpt-4o-mini` | cross-provider fallback |
| `CHROMA_PERSIST_DIR` | No | `.chroma_store` | ChromaDB on-disk store path |


---

## What eComBot does

eComBot is a production-oriented, multi-agent AI customer support and sales
platform for **TechZone** — an electronics e-commerce store (smartphones, TV
decoders, accessories).

| Customer ask | How eComBot handles it |
|---|---|
| "Where is my order?" | Calls `get_order_status` → returns status, carrier, ETA |
| "Cancel my order" | Calls `cancel_order` → validates status, confirms cancellation |
| "What phones under ₹20,000?" | Calls `lookup_product` → filters catalog by budget |
| "Compare Galaxy A55 vs Redmi Note 13" | Sales Agent: looks up both, compares specs |
| Unknown product or order | Graceful fallback — no hallucination |

---

## Project structure

```
ecombot/
├── src/
│   ├── agents/
│   │   ├── support_agent.py          # Main support agent (Day 01–03, root_agent)
│   │   ├── sales_agent.py            # Sales / recommendation specialist (Day 02+)
│   │   ├── product_agent.py          # Product info specialist (Day 02 stretch)
│   │   ├── support_instructions_v1.txt
│   │   ├── support_instructions_v2.txt
│   │   └── support_instructions_v3.txt  ← current production instruction
│   ├── tools/
│   │   └── order_tools.py            # get_order_status, cancel_order, lookup_product
│   └── config/
│       └── settings.py               # MODEL, APP_NAME, key checks
├── tests/
│   ├── test_support_agent_manual.md  # Scenario test log (fill in after each run)
│   └── test_prompt_variants.md       # Instruction v1/v2/v3 comparison table
├── session.py                        # Runner + session factory (swap point for Redis)
├── demo.py                           # Interactive REPL — run this first
├── .env.example
└── requirements.txt
```

---

## Quick start

```bash
# 1. Clone / navigate to this folder
cd "Agentic AI/ecombot"

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate          # macOS / Linux
# .venv\Scripts\activate           # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment variables
cp .env.example .env
# Edit .env and add:  OPENROUTER_API_KEY=your-key-here

# 5. Run the interactive demo
python demo.py                     # support agent (default)
python demo.py --agent sales       # sales agent
python demo.py --agent product     # product info agent

# 6. Or launch ADK Web
adk web .
```

---

## Agents

### `support_agent` (root_agent)
The primary customer-facing agent. Handles order lookups, cancellations,
product search, and session state. Discovered automatically by `adk web .`.

### `sales_agent`
Product discovery, budget filtering, and side-by-side comparisons.
Used in the capstone multi-agent architecture (Module 6+).

### `product_agent`
Spec details, warranty info, and compatibility questions. Day 02 stretch target;
merged into the Sales Agent in the capstone final.

---

## Tools (`src/tools/order_tools.py`)

| Function | Description |
|---|---|
| `get_order_status(order_id)` | Returns order status, ETA, carrier, items |
| `cancel_order(order_id)` | Cancels Confirmed/Processing orders; rejects others |
| `lookup_product(query, category, max_budget)` | Filters mock product catalog |
| `save_customer_name(name)` | Persists name in session state |
| `get_session_summary()` | Returns name, last order, cancelled order from state |

---

## Instruction variants (Day 02)

| File | Purpose |
|---|---|
| `support_instructions_v1.txt` | Minimal baseline — good for initial comparison |
| `support_instructions_v2.txt` | Adds domain scope, tone guidelines, no-guessing rules |
| `support_instructions_v3.txt` | Full production instruction with empathy patterns and tool guidance |

Run two variants side-by-side in ADK Web to observe how instruction quality
changes response behaviour. Record observations in `tests/test_prompt_variants.md`.

---

## Module build progression (capstone roadmap)

| Module | What gets added | Target file(s) |
|---|---|---|
| 1–2 | Basic agent + persona | `support_agent.py`, `*_instructions_*.txt` |
| 3 | Tool calling + session state | `order_tools.py`, `support_agent.py` |
| 4 | ChromaDB RAG over product/FAQ KB | `src/kb/`, `src/agents/support_agent.py` |
| 5 | LiteLLM model routing | `src/config/settings.py`, routing logic |
| 6 | FastMCP external tool servers | `src/mcp_servers/` |
| 7 | Multi-agent orchestration | `src/agents/orchestrator.py` |
| 8 | Generative UI (Gradio/Chainlit) | `app.py` |
| 9 | Voice pipeline (STT → TTS) | `pipeline.py`, `audio_io.py` |
| 10 | ReAct reasoning loop | `src/agents/sales_agent.py` |
| 11 | Observability + PromptFoo evals | `tracing.py`, `eval/` |
| 12 | Guardrails (input/output/tool) | `src/guardrails.py` |
| 13 | CI/CD + Docker deploy | `Dockerfile`, `.github/workflows/` |

---

## Testing

```bash
# Manual tests — fill in after each ADK Web or demo run
tests/test_support_agent_manual.md

# Prompt variant comparison — Day 02
tests/test_prompt_variants.md
```

---

## Environment variables

| Variable | Required | Description |
|---|---|---|
| `OPENROUTER_API_KEY` | Yes | OpenRouter API key for model access |

---

## Dependencies

See `requirements.txt`. Key packages:

- `google-adk` — Agent Development Kit
- `litellm` — unified LLM gateway (OpenRouter, OpenAI, etc.)
- `python-dotenv` — `.env` file loading
