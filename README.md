**FinSense: AI Financial Decision Coach**

FinSense is an Applied AI financial coaching system built for young Indian professionals. It combines Hybrid Reciprocal Rank Fusion (RRF) RAG, deterministic financial calculators, a standalone Model Context Protocol (MCP) server, circuit-breaker LLM routing, and non-blocking LLMOps evaluation.

---

**System Architecture**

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

**Key Engineering Highlights**

* **Hybrid RRF RAG (knowledge_base.py):** Fuses Supabase pgvector cosine similarity (all-MiniLM-L6-v2, 384 dimensions) with lexical keyword ranking via Reciprocal Rank Fusion (k=60) and local fallback.
* **Deterministic Financial Tools & MCP Server (main.py, mcp_server.py):** Offloads SIP, EMI, FD, and emergency fund calculations to deterministic Python functions and exposes 6 domain tools over MCPServer (mcp v2.3).
* **Circuit-Breaker LLM Routing (main.py):** Opens a 60-second circuit after 3 failures and fails over from Groq (openai/gpt-oss-120b) to Google Gemini (gemini-3.5-flash-lite) while preserving multi-turn tool thought_signature state.
* **Synchronous SEBI Compliance Gate (main.py):** Runs a sub-5ms regex safety filter to catch high-risk claims and append SEBI-registered advisor disclaimers before returning responses.
* **Async BackgroundTasks Telemetry (main.py):** Decouples Supabase chat persistence, user profile extraction, 3-criteria LLM-as-judge evaluation, and 30-turn rolling summarization from user-facing latency.

---

**Project Structure**

* **app.py:** Streamlit UI with Supabase Auth, Demo Mode, profile sidebar, and active model badge
* **main.py:** FastAPI backend with Hybrid RAG, circuit-breaker inference, SEBI gate, and BackgroundTasks
* **knowledge_base.py:** Dense pgvector and lexical hybrid retriever using Reciprocal Rank Fusion (RRF)
* **embed_knowledge.py:** Embedding ingestion script for Indian financial domain documents
* **mcp_server.py:** Standalone MCPServer exposing FinSense calculators, RAG knowledge base, and live search
* **requirements.txt:** Python dependencies
* **.env.example:** Environment variable template

---

**Local Setup**

1. **Install Dependencies**
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
2. **Configure .env**
GROQ_API_KEY=your_groq_api_key
GEMINI_API_KEY=your_gemini_api_key
SUPABASE_URL=your_supabase_project_url
SUPABASE_KEY=your_supabase_anon_key
GROQ_MODEL=openai/gpt-oss-120b
GEMINI_MODEL=gemini-3.5-flash-lite
3. **Configure .streamlit/secrets.toml**
SUPABASE_URL = "your_supabase_project_url"
SUPABASE_KEY = "your_supabase_anon_key"
BACKEND_URL = "[http://127.0.0.1:8000](http://127.0.0.1:8000)"
4. **Run Services**
uvicorn main:app --reload --port 8000
streamlit run app.py
python mcp_server.py
