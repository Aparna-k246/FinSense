# Indian Financial Knowledge Base & Hybrid Retriever for FinSense
import os
import re
from typing import List, Dict, Any
from sentence_transformers import SentenceTransformer

_embed_model = None

def get_embedding_model() -> SentenceTransformer:
    global _embed_model
    if _embed_model is None:
        _embed_model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    return _embed_model

FINANCIAL_KNOWLEDGE = [
    {
        "title": "Emergency Fund Basics",
        "category": "savings",
        "content": """An emergency fund is money set aside for unexpected expenses like job loss, 
        medical emergencies, or major repairs. For young Indian professionals, the recommended 
        emergency fund is 3 to 6 months of monthly expenses. If your monthly expenses are 30,000 
        rupees, your emergency fund should be between 90,000 and 180,000 rupees. Keep emergency 
        funds in a liquid instrument like a savings account or liquid mutual fund — not in FD or 
        equity. Never invest your emergency fund in stocks or SIP."""
    },
    {
        "title": "SIP Investment Basics",
        "category": "investment",
        "content": """Systematic Investment Plan or SIP is a method of investing a fixed amount 
        regularly in mutual funds. SIP uses rupee cost averaging — you buy more units when markets 
        are low and fewer when markets are high. For equity mutual funds, the historical average 
        return in India is 12 to 15 percent annually over long periods of 10 years or more. 
        Minimum SIP amount is typically 500 rupees per month. ELSS funds have a 3-year lock-in 
        and provide tax benefits under Section 80C up to 1.5 lakhs per year. Index funds track 
        Nifty 50 or Sensex and have lower expense ratios than actively managed funds."""
    },
    {
        "title": "Fixed Deposit Rates India 2025-26",
        "category": "savings",
        "content": """Fixed Deposit interest rates from major Indian banks range from 3.5 to 7.4 percent 
        depending on tenure. Senior citizens get 0.25 to 0.5 percent additional interest. Tax Saver 
        FDs have a 5-year lock-in and qualify for Section 80C deduction up to 1.5 lakhs. FD interest 
        is taxable as per income tax slab. TDS is deducted at 10 percent if interest exceeds 40,000 
        rupees per year (50,000 for senior citizens)."""
    },
    {
        "title": "Credit Card Debt Management",
        "category": "debt",
        "content": """Credit card interest rates in India are among the highest — typically 36 to 
        42 percent annually or 3 to 3.5 percent per month. Always pay the full outstanding amount 
        before the due date to avoid interest. Paying only the minimum amount due means you pay 
        interest on the remaining balance. If you have credit card debt, prioritize paying it off 
        before investing — no investment gives 36 percent returns consistently. Convert large 
        credit card bills to EMI if available — the interest rate on EMI conversion is typically 
        12 to 18 percent, much lower than revolving credit."""
    },
    {
        "title": "Home Loan Guidelines India",
        "category": "loan",
        "content": """Home loan interest rates in India range from 8.35 to 9.5 percent annually 
        depending on the lender and credit score. Maximum loan tenure is typically 30 years. Banks 
        typically finance 75 to 90 percent of property value — you need 10 to 25 percent as down 
        payment. EMI should not exceed 40 to 50 percent of monthly take-home salary. Under the old 
        tax regime, home loan interest up to 2 lakhs per year is tax deductible under Section 24, 
        and principal repayment up to 1.5 lakhs qualifies for Section 80C deduction."""
    },
    {
        "title": "Term Insurance Basics",
        "category": "insurance",
        "content": """Term insurance is pure life insurance that pays a lump sum to nominees if 
        the policyholder dies during the policy term. Recommended coverage is 10 to 15 times 
        annual income. For someone earning 6 lakhs per year, coverage should be 60 to 90 lakhs. 
        Buy term insurance early — premiums are lowest in your 20s and 30s. Online term plans 
        are 30 to 40 percent cheaper than offline plans. Do not mix insurance with investment — 
        avoid ULIPs and endowment plans."""
    },
    {
        "title": "Income Tax Slabs India (New vs Old Regime)",
        "category": "tax",
        "content": """Under the revised New Tax Regime in India, standard deduction for salaried 
        individuals is 75,000 rupees, with progressive slab rates and Section 87A rebate for 
        eligible taxpayers. Under the Old Tax Regime, deductions under Section 80C (up to 1.5 lakhs 
        for ELSS, PPF, EPF), Section 80D (health insurance), HRA, and Section 24(b) home loan 
        interest (up to 2 lakhs) are available. Consult a Chartered Accountant for exact tax filing."""
    },
    {
        "title": "Mutual Fund Categories India",
        "category": "investment",
        "content": """Types of mutual funds in India and their risk profiles. Equity funds invest 
        primarily in stocks and have high risk but high return potential — suitable for 5 plus 
        year goals. Debt funds invest in bonds and have low to medium risk — suitable for 1 to 
        3 year goals. Hybrid funds invest in both equity and debt — balanced risk. Liquid funds 
        invest in short-term instruments and are ideal for emergency funds and parking surplus 
        cash. Index funds passively track Nifty 50 or Sensex and have lower expense ratios."""
    },
    {
        "title": "50-30-20 Budgeting Rule",
        "category": "budgeting",
        "content": """The 50-30-20 budgeting rule allocates 50 percent of take-home salary to needs 
        (rent, groceries, utilities, EMIs, insurance), 30 percent to wants (dining out, travel, 
        shopping), and 20 percent to savings and investments (emergency fund, SIP, FD, retirement). 
        Metro residents in Bengaluru, Mumbai, or Delhi may adjust needs to 55-60 percent while 
        protecting the 20 percent savings floor."""
    },
    {
        "title": "PPF Public Provident Fund",
        "category": "investment",
        "content": """Public Provident Fund or PPF is a government-backed long-term savings 
        scheme in India paying 7.1 percent per annum compounded annually. Lock-in period is 15 years 
        with partial withdrawal allowed from the 7th year. Minimum investment is 500 rupees per 
        year, maximum is 1.5 lakhs per year, qualifying for Section 80C tax deduction with EEE 
        (Exempt-Exempt-Exempt) tax-free maturity."""
    },
    {
        "title": "NPS National Pension System",
        "category": "retirement",
        "content": """National Pension System or NPS is regulated by PFRDA and offers an exclusive 
        additional tax deduction of 50,000 rupees under Section 80CCD(1B) over and above the 1.5 lakh 
        Section 80C limit. Locked until age 60 — up to 60 percent can be withdrawn tax-free at 
        maturity, and at least 40 percent must purchase an annuity."""
    },
    {
        "title": "Gold Investment Options India",
        "category": "investment",
        "content": """Physical gold jewelry carries 10 to 25 percent making charges and storage risk. 
        Gold ETFs and Gold Mutual Funds trade cleanly without storage risk at ~0.5 percent expense 
        ratio. Sovereign Gold Bonds (SGBs) offer 2.5 percent annual interest plus gold price 
        appreciation with tax-free capital gains if held to 8-year maturity. Keep gold allocation 
        at 5 to 10 percent of total portfolio."""
    }
]


def _keyword_score(query: str, doc: Dict[str, Any]) -> float:
    """Exact lexical/term overlap score for financial identifiers (e.g., 80C, 80CCD, PPF, SIP, EMI)."""
    q_tokens = set(re.findall(r"[a-z0-9]+", query.lower()))
    if not q_tokens:
        return 0.0
    doc_text = f"{doc['title']} {doc['category']} {doc['content']}".lower()
    d_tokens = set(re.findall(r"[a-z0-9]+", doc_text))
    overlap = q_tokens.intersection(d_tokens)
    return len(overlap) / len(q_tokens)


def retrieve_relevant_knowledge(supabase_client, query: str, top_k: int = 3) -> str:
    """
    Hybrid RAG retriever combining:
    1. Dense vector similarity via Supabase pgvector RPC (`match_financial_knowledge`)
    2. Exact lexical/keyword ranking over financial terms (80C, 80D, PPF, SGB, SIP)
    Merged via Reciprocal Rank Fusion (RRF, k=60).
    """
    rrf_k = 60
    rrf_scores: Dict[str, float] = {}
    doc_map: Dict[str, Dict[str, Any]] = {}

    # 1. Dense Retrieval via Supabase pgvector RPC
    try:
        model = get_embedding_model()
        query_embedding = model.encode(query).tolist()
        rpc_res = supabase_client.rpc(
            "match_financial_knowledge",
            {"query_embedding": query_embedding, "match_threshold": 0.35, "match_count": top_k * 2},
        ).execute()
        if rpc_res.data:
            for rank, row in enumerate(rpc_res.data, start=1):
                title = row["title"]
                doc_map[title] = row
                rrf_scores[title] = rrf_scores.get(title, 0.0) + (1.0 / (rrf_k + rank))
    except Exception as exc:
        print(f"[HybridRAG] pgvector RPC fallback to local hybrid index: {exc}")

    # 2. Lexical / Keyword Ranking (catches exact tax sections like 80C, 80CCD, 24b)
    keyword_ranked = sorted(
        FINANCIAL_KNOWLEDGE,
        key=lambda d: _keyword_score(query, d),
        reverse=True,
    )
    for rank, doc in enumerate(keyword_ranked[: top_k * 2], start=1):
        if _keyword_score(query, doc) > 0:
            title = doc["title"]
            doc_map.setdefault(title, doc)
            rrf_scores[title] = rrf_scores.get(title, 0.0) + (1.0 / (rrf_k + rank))

    if not rrf_scores:
        return ""

    top_titles = sorted(rrf_scores.keys(), key=lambda t: rrf_scores[t], reverse=True)[:top_k]
    formatted_chunks = [
        f"[{doc_map[t].get('category', 'general').upper()}] {t}: {doc_map[t]['content'].strip()}"
        for t in top_titles
    ]
    return "\n\n".join(formatted_chunks)