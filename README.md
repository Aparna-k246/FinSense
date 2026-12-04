```markdown
# FinSense — AI Financial Decision Coach

FinSense is a production-grade Applied AI financial coaching system built for young Indian professionals. It combines **Hybrid Reciprocal Rank Fusion (RRF) RAG**, **deterministic financial calculators**, a standalone **Model Context Protocol (MCP) server**, **circuit-breaker LLM routing**, and **non-blocking LLMOps evaluation** to deliver reliable, compliant personal finance guidance.

---

## System Architecture

```text
┌────────────────────┐      POST /chat       ┌─────────────────────────────────────────────┐
│   Streamlit UI     │ ────────────────────▶ │              FastAPI Backend                │
│     (app.py)       │ ◀──────────────────── │                 (main.py)                   │
└────────────────────┘   Reply + Model Badge └──────┬──────────────────┬──────────────────┘
                                                    │                  │
                       ┌────────────────────────────┘                  └────────────────────────────┐
                       ▼                                                                            ▼
┌─────────────────────────────────────────────┐                              ┌─────────────────────────────────────────────┐
│         Hybrid RRF RAG & Memory             │                              │       Circuit-Breaker Inference & Tools      │
│ • Supabase pgvector (match_financial_kb)    │                              │ • Primary: Groq (openai/gpt-oss-120b)        │
│ • Lexical Keyword Ranker + RRF Fusion (k=60)│                              │ • Fallback: Gemini (gemini-3.5-flash-lite)   │
│ • User Profile & 20-Turn Window + Summary   │                              │ • Deterministic INR Calculators + Web Search │
└─────────────────────────────────────────────┘                              └──────────────────────┬──────────────────────┘
                                                                                                    │
                       ┌────────────────────────────────────────────────────────────────────────────┘
                       ▼
┌─────────────────────────────────────────────┐      ┌─────────────────────────────────────────────┐
│     Synchronous SEBI Compliance Gate        │      │     Async BackgroundTasks Telemetry         │
│ • Regex Guardrail (<5ms) for High-Risk      │      │ • Conversation & Profile Auto-Extraction     │
│   Claims (Penny Stocks, Assured Returns)    │      │ • 3-Criteria LLM-as-Judge Scoring           │
│ • Appends SEBI Advisor Disclaimer           │      │ • 30-Message Rolling Summarization          │
└─────────────────────────────────────────────┘      └─────────────────────────────────────────────┘

```

---

## Key Engineering Highlights

* **Hybrid RRF RAG (`knowledge_base.py`):** Combines dense Supabase `pgvector` cosine similarity (`all-MiniLM-L6-v2`, 384-dim) with lexical keyword overlap scoring using Reciprocal Rank Fusion ($k=60$), with graceful local fallback if the database RPC is unavailable.
* **Deterministic Financial Tools & MCP Server (`main.py`, `mcp_server.py`):** Offloads arithmetic (SIP compounding, loan EMI, quarterly FD maturity, and 3–6 month emergency fund audits) to deterministic Python functions rather than relying on LLM math. Exposes all 6 domain tools over the standard `MCPServer` (`mcp` v2.3) protocol for external MCP clients.
* **Fault-Tolerant Circuit-Breaker Routing (`main.py`):** Tracks consecutive upstream errors and opens a 60-second circuit after 3 failures, seamlessly failing over from Groq (`openai/gpt-oss-120b`) to Google Gemini (`gemini-3.5-flash-lite`) while preserving multi-turn tool `thought_signature` state.
* **Synchronous SEBI Compliance Guardrail (`main.py`):** Runs a sub-5ms regex safety gate on every generated response to catch high-risk financial claims (guaranteed returns, penny stocks, intraday tips) and enforce SEBI-registered advisor disclaimers before returning to the client.
* **Latency-Decoupled LLMOps (`main.py`):** Offloads Supabase chat persistence, structured user profile extraction (`monthly_income`, `fixed_expenses`, `emi_amount`, `financial_goals`), 3-dimension LLM-as-judge evaluation (`specificity`, `actionability`, `safety`), and 30-turn rolling summarization to FastAPI `BackgroundTasks` so user-facing response latency stays unaffected.

---

## Project Structure

```text
FinSense/
├── app.py               # Streamlit frontend with Supabase Auth, Demo Mode, profile sidebar & model badge
├── main.py              # FastAPI backend: Hybrid RAG, circuit-breaker LLM loop, SEBI gate & BackgroundTasks
├── knowledge_base.py    # Dense pgvector + lexical hybrid retriever with Reciprocal Rank Fusion (RRF)
├── embed_knowledge.py   # Embedding ingestion script for Indian financial domain documents
├── mcp_server.py        # Standalone MCPServer exposing FinSense calculators, RAG KB & live search
├── requirements.txt     # Python dependencies
└── .env.example         # Environment variable template

```

---

## Local Setup & Verification

### 1. Install Dependencies

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\activate
pip install -r requirements.txt

```

### 2. Configure Environment Variables

Create `.env` in the project root:

```env
GROQ_API_KEY=your_groq_api_key
GEMINI_API_KEY=your_gemini_api_key
SUPABASE_URL=your_supabase_project_url
SUPABASE_KEY=your_supabase_anon_key
GROQ_MODEL=openai/gpt-oss-120b
GEMINI_MODEL=gemini-3.5-flash-lite

```

Create `.streamlit/secrets.toml` for the Streamlit frontend:

```toml
SUPABASE_URL = "your_supabase_project_url"
SUPABASE_KEY = "your_supabase_anon_key"
BACKEND_URL = "[http://127.0.0.1:8000](http://127.0.0.1:8000)"

```

### 3. Run Backend & Frontend

```bash
# Terminal 1 — Start FastAPI backend
uvicorn main:app --reload --port 8000

# Terminal 2 — Start Streamlit UI
streamlit run app.py

```

### 4. Run Standalone MCP Server

```bash
python mcp_server.py

```

```

Save this to `README.md`, push it with `git add README.md && git commit -m "docs: update README with production architecture and local setup" && git push`, and freeze the repository so you can focus 100% on interviews and outreach.

Would you like to kick off a Hiring Manager architectural grill on FinSense and your CUDA/SWE-bench work, or run a timed DSA coding drill?

```
