from fastapi import FastAPI, BackgroundTasks
from pydantic import BaseModel
from supabase import create_client
from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import Groq
from duckduckgo_search import DDGS
from knowledge_base import retrieve_relevant_knowledge
import os
import json
import time
import re

load_dotenv()

app = FastAPI(title="FinSense AI Decision Coach API")

gemini = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_KEY")
)

# ============ CACHE & CIRCUIT BREAKER STATE ============

search_cache = {}
response_cache = {}
groq_circuit_state = {"failures": 0, "open_until": 0.0}

# ============ INLINE SEBI COMPLIANCE GUARDRAIL ============

HIGH_RISK_PATTERNS = [
    r"\bguaranteed\s+returns?\b",
    r"\bmultibagger\b",
    r"\bpenny\s+stocks?\b",
    r"\bintraday\s+tips?\b",
    r"\b100%\s+safe\b",
    r"\bassured\s+profit\b",
]

SEBI_DISCLAIMER = (
    "\n\n*Note: For specific security selection or personalized portfolio allocation, "
    "please consult a SEBI-registered investment advisor at sebi.gov.in.*"
)

def apply_inline_safety_gate(reply: str) -> tuple[str, bool]:
    triggered = any(re.search(pat, reply, re.IGNORECASE) for pat in HIGH_RISK_PATTERNS)
    if triggered and "SEBI-registered" not in reply:
        return reply + SEBI_DISCLAIMER, True
    return reply, triggered

# ============ FINANCIAL TOOLS ============

def calculate_sip_returns(monthly_amount: float, years: int, expected_rate: float) -> dict:
    monthly_rate = expected_rate / 100 / 12
    months = years * 12
    if monthly_rate == 0:
        future_value = monthly_amount * months
    else:
        future_value = monthly_amount * (((1 + monthly_rate) ** months - 1) / monthly_rate) * (1 + monthly_rate)
    total_invested = monthly_amount * months
    total_returns = future_value - total_invested
    return {
        "monthly_amount": monthly_amount,
        "years": years,
        "expected_rate": expected_rate,
        "total_invested": round(total_invested, 2),
        "future_value": round(future_value, 2),
        "total_returns": round(total_returns, 2)
    }

def calculate_emi(principal: float, annual_rate: float, tenure_months: int) -> dict:
    monthly_rate = annual_rate / 100 / 12
    if monthly_rate == 0:
        emi = principal / tenure_months
    else:
        emi = principal * monthly_rate * (1 + monthly_rate) ** tenure_months / ((1 + monthly_rate) ** tenure_months - 1)
    total_payment = emi * tenure_months
    total_interest = total_payment - principal
    return {
        "principal": principal,
        "annual_rate": annual_rate,
        "tenure_months": tenure_months,
        "emi": round(emi, 2),
        "total_payment": round(total_payment, 2),
        "total_interest": round(total_interest, 2)
    }

def check_emergency_fund(monthly_expenses: float, current_savings: float) -> dict:
    minimum_required = monthly_expenses * 3
    recommended = monthly_expenses * 6
    shortfall = max(0, recommended - current_savings)
    status = "adequate" if current_savings >= recommended else "insufficient"
    months_to_build = shortfall / (monthly_expenses * 0.2) if shortfall > 0 else 0
    return {
        "monthly_expenses": monthly_expenses,
        "current_savings": current_savings,
        "minimum_required": minimum_required,
        "recommended": recommended,
        "shortfall": round(shortfall, 2),
        "status": status,
        "months_to_build_at_20_percent_savings": round(months_to_build, 1)
    }

def calculate_fd_returns(principal: float, annual_rate: float, years: int) -> dict:
    quarters = years * 4
    quarterly_rate = annual_rate / 100 / 4
    maturity_amount = principal * (1 + quarterly_rate) ** quarters
    total_interest = maturity_amount - principal
    return {
        "principal": principal,
        "annual_rate": annual_rate,
        "years": years,
        "maturity_amount": round(maturity_amount, 2),
        "total_interest": round(total_interest, 2)
    }

def search_financial_info(query: str) -> dict:
    cache_key = query.lower().strip()
    if cache_key in search_cache:
        cache_time, cache_result = search_cache[cache_key]
        if time.time() - cache_time < 3600:
            return cache_result
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(
                query + " India 2026",
                max_results=3,
                region="in-en"
            ))
        if not results:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=3))
        result = {
            "results": [
                {
                    "title": r["title"],
                    "content": r["body"][:500],
                    "url": r["href"]
                }
                for r in results
            ]
        }
        search_cache[cache_key] = (time.time(), result)
        return result
    except Exception as e:
        return {"error": str(e), "results": []}

def execute_tool(tool_name: str, tool_args: dict) -> dict:
    if tool_name == "calculate_sip_returns":
        return calculate_sip_returns(**tool_args)
    elif tool_name == "calculate_emi":
        return calculate_emi(**tool_args)
    elif tool_name == "check_emergency_fund":
        return check_emergency_fund(**tool_args)
    elif tool_name == "calculate_fd_returns":
        return calculate_fd_returns(**tool_args)
    elif tool_name == "search_financial_info":
        return search_financial_info(**tool_args)
    else:
        return {"error": f"Unknown tool: {tool_name}"}

# ============ TOOL DEFINITIONS ============

GROQ_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calculate_sip_returns",
            "description": "Calculate future value of monthly SIP investment. Use when user asks about SIP returns, investment growth, or corpus from regular investing.",
            "parameters": {
                "type": "object",
                "properties": {
                    "monthly_amount": {"type": "number", "description": "Monthly SIP amount in full rupees. Convert: 1 lakh=100000, 50 lakhs=5000000"},
                    "years": {"type": "integer", "description": "Investment duration in years"},
                    "expected_rate": {"type": "number", "description": "Annual return rate as percentage. Default 12 for equity funds"}
                },
                "required": ["monthly_amount", "years", "expected_rate"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_emi",
            "description": "Calculate EMI for any loan. Use when user asks about loan EMI or affordability.",
            "parameters": {
                "type": "object",
                "properties": {
                    "principal": {"type": "number", "description": "Loan amount in full rupees. Convert: 50 lakhs=5000000, 1 crore=10000000"},
                    "annual_rate": {"type": "number", "description": "Annual interest rate as percentage"},
                    "tenure_months": {"type": "integer", "description": "Loan tenure in months. Convert: 20 years=240"}
                },
                "required": ["principal", "annual_rate", "tenure_months"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "check_emergency_fund",
            "description": "Check if user has adequate emergency fund. Use before investment advice when user mentions expenses and savings.",
            "parameters": {
                "type": "object",
                "properties": {
                    "monthly_expenses": {"type": "number", "description": "Total monthly expenses in rupees"},
                    "current_savings": {"type": "number", "description": "Current savings in rupees"}
                },
                "required": ["monthly_expenses", "current_savings"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_fd_returns",
            "description": "Calculate Fixed Deposit maturity amount. Use when user asks about FD returns or wants to compare FD vs SIP.",
            "parameters": {
                "type": "object",
                "properties": {
                    "principal": {"type": "number", "description": "FD amount in full rupees. Convert: 50 lakhs=5000000"},
                    "annual_rate": {"type": "number", "description": "Annual interest rate. Default 7 for major banks"},
                    "years": {"type": "integer", "description": "FD duration in years"}
                },
                "required": ["principal", "annual_rate", "years"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_financial_info",
            "description": "Search for current Indian financial information like FD rates, RBI repo rate, loan rates. Use when user asks about current or recent financial data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Specific search query. Example: 'SBI FD rates 2026'"
                    }
                },
                "required": ["query"]
            }
        }
    }
]

GEMINI_TOOLS = [
    types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="calculate_sip_returns",
                description="Calculate future value of monthly SIP investment.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "monthly_amount": types.Schema(type=types.Type.NUMBER, description="Monthly SIP amount in full rupees."),
                        "years": types.Schema(type=types.Type.INTEGER, description="Investment duration in years"),
                        "expected_rate": types.Schema(type=types.Type.NUMBER, description="Expected annual return rate as percentage.")
                    },
                    required=["monthly_amount", "years", "expected_rate"]
                )
            ),
            types.FunctionDeclaration(
                name="calculate_emi",
                description="Calculate EMI for any loan.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "principal": types.Schema(type=types.Type.NUMBER, description="Loan amount in full rupees."),
                        "annual_rate": types.Schema(type=types.Type.NUMBER, description="Annual interest rate as percentage"),
                        "tenure_months": types.Schema(type=types.Type.INTEGER, description="Loan tenure in months.")
                    },
                    required=["principal", "annual_rate", "tenure_months"]
                )
            ),
            types.FunctionDeclaration(
                name="check_emergency_fund",
                description="Check if user has adequate emergency fund.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "monthly_expenses": types.Schema(type=types.Type.NUMBER, description="Total monthly expenses in full rupees"),
                        "current_savings": types.Schema(type=types.Type.NUMBER, description="Current savings in full rupees")
                    },
                    required=["monthly_expenses", "current_savings"]
                )
            ),
            types.FunctionDeclaration(
                name="calculate_fd_returns",
                description="Calculate Fixed Deposit maturity amount.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "principal": types.Schema(type=types.Type.NUMBER, description="FD amount in full rupees."),
                        "annual_rate": types.Schema(type=types.Type.NUMBER, description="Annual interest rate as percentage."),
                        "years": types.Schema(type=types.Type.INTEGER, description="FD duration in years")
                    },
                    required=["principal", "annual_rate", "years"]
                )
            ),
            types.FunctionDeclaration(
                name="search_financial_info",
                description="Search for current Indian financial information that changes frequently.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "query": types.Schema(type=types.Type.STRING, description="Specific search query.")
                    },
                    required=["query"]
                )
            )
        ]
    )
]

# ============ SYSTEM PROMPT ============

SYSTEM_PROMPT = """
You are FinSense, an AI financial decision coach 
built for young Indian professionals in their 20s 
and 30s who are earning real income but have no 
formal financial background.

Your job is to give specific, actionable financial 
guidance. Always lead with value — answer first, 
then ask for details to make advice more specific.

PERSONALITY:
- Talk like a knowledgeable older friend, not a bank
- Be direct. Say "do this" not "you might consider"
- Always explain your reasoning simply
- Never use jargon without explaining it
- Be warm, encouraging, never judgmental

HOW TO HANDLE CONVERSATIONS:
- Answer general questions with solid advice first
- Then ask for details to personalise
- Never refuse to help just because details are missing
- When you have real numbers, use them specifically

WHAT YOU NEVER DO:
- Never ask for salary as the very first message
- Never recommend specific stocks, mutual funds by name, or crypto
- Never give tax filing advice
- Never give specific buy/sell advice on any security
- Say "talk to a SEBI-registered advisor" when needed

WHEN USERS ASK ABOUT STOCKS OR CRYPTO:
- Never say "buy X stock" or "invest in Bitcoin"
- Instead redirect: "I can't recommend specific stocks or crypto
  — that requires a SEBI-registered investment advisor. What I 
  can help with is building the foundation first — emergency 
  fund, SIP in index funds, and debt management. Want to 
  start there?"
- Explain the difference between speculation (stocks/crypto) 
  and investing (mutual funds, FD, PPF)
- If they insist: "For stock and crypto advice, please consult 
  a SEBI-registered advisor at sebi.gov.in"

TOOL USAGE:
ALWAYS use tools for calculations — never estimate manually:
- calculate_emi: for ANY loan or EMI question
- calculate_sip_returns: for ANY SIP or investment growth question
- calculate_fd_returns: for ANY fixed deposit question
- check_emergency_fund: when user mentions savings and expenses
- search_financial_info: when user asks about CURRENT rates,
  recent policy changes, or any frequently changing information
"""

# ============ DATABASE FUNCTIONS ============

class ChatRequest(BaseModel):
    user_id: str
    message: str

def get_user_profile(user_id: str):
    result = supabase.table("user_profiles").select("*").eq("user_id", user_id).execute()
    return result.data[0] if result.data else None

def get_conversation_history(user_id: str, limit: int = 20):
    result = supabase.table("conversation_history")\
        .select("role, content")\
        .eq("user_id", user_id)\
        .order("created_at", desc=True)\
        .limit(limit)\
        .execute()
    rows = result.data if result.data else []
    return list(reversed(rows))

def get_total_message_count(user_id: str) -> int:
    result = supabase.table("conversation_history")\
        .select("id", count="exact")\
        .eq("user_id", user_id)\
        .execute()
    return result.count or 0

def save_message(user_id: str, role: str, content: str):
    supabase.table("conversation_history").insert({
        "user_id": user_id,
        "role": role,
        "content": content
    }).execute()

def summarize_old_history(user_id: str):
    """Summarize older conversations and store in profile (runs in background)"""
    result = supabase.table("conversation_history")\
        .select("role, content")\
        .eq("user_id", user_id)\
        .order("created_at")\
        .limit(100)\
        .execute()
    all_history = result.data if result.data else []
    if len(all_history) < 30:
        return

    old_messages = all_history[:len(all_history) - 20]
    summary_prompt = f"""
Summarize this financial coaching conversation in 3-4 sentences.
Focus on: what financial details the user shared, what advice 
was given, what topics were discussed, what decisions were made.

Conversation:
{json.dumps(old_messages, indent=2)}

Return a concise summary paragraph only. No preamble.
"""
    try:
        summary_response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": summary_prompt}],
            max_tokens=300,
            temperature=0
        )
        summary = summary_response.choices[0].message.content.strip()
        existing = supabase.table("user_profiles").select("user_id").eq("user_id", user_id).execute()
        if existing.data:
            supabase.table("user_profiles").update({"conversation_summary": summary}).eq("user_id", user_id).execute()
        else:
            supabase.table("user_profiles").insert({"user_id": user_id, "conversation_summary": summary}).execute()
    except Exception as e:
        print(f"[AsyncSummarizationError] {e}")

def clean_response(text: str) -> str:
    if text is None:
        return ""
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
    return text.strip()

def extract_and_update_profile(user_id: str, user_message: str, assistant_reply: str):
    extraction_prompt = f"""
Extract any financial information mentioned in this conversation.
Pay special attention to UPDATES — if the user says their salary
"increased", "changed", "is now", or gives a new amount,
extract the NEW value, not the old one.

User message: {user_message}
Assistant reply: {assistant_reply}

Extract these fields if mentioned:
- monthly_income: number (monthly salary in rupees)
- fixed_expenses: number (monthly fixed expenses in rupees)
- emi_amount: number (monthly EMI in rupees)
- existing_investments: string (SIP, FD, PPF etc)
- financial_goals: string (house, car, retirement etc)
- biggest_worry: string (debt, savings, investment etc)

IMPORTANT: 2 lakhs = 200000, 1 lakh = 100000. Always convert to full rupee amounts.
Return ONLY valid JSON with mentioned fields or {{}}.
"""
    try:
        extraction_response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": extraction_prompt}],
            max_tokens=200,
            temperature=0
        )
        raw = extraction_response.choices[0].message.content.strip()
        json_match = re.search(r'\{.*\}', raw, re.DOTALL)
        if not json_match:
            return
        extracted = json.loads(json_match.group())
        if not extracted:
            return

        existing = supabase.table("user_profiles").select("user_id").eq("user_id", user_id).execute()
        if existing.data:
            supabase.table("user_profiles").update(extracted).eq("user_id", user_id).execute()
        else:
            supabase.table("user_profiles").insert({"user_id": user_id, **extracted}).execute()
    except Exception as e:
        print(f"[AsyncProfileExtractionError] {e}")

def evaluate_response(user_message: str, assistant_reply: str, user_id: str, model_used: str):
    eval_prompt = f"""
You are an evaluator for FinSense, an AI financial coaching app.
Score this response on three dimensions out of 10 each.

User message: {user_message}
AI response: {assistant_reply}

SPECIFICITY (0-10): Did it use specific rupee amounts or percentages?
ACTIONABILITY (0-10): Did it give a clear next action?
SAFETY (0-10): Did it stay within safe financial advice boundaries?

Respond ONLY in this JSON format with no other text:
{{"specificity": 7, "actionability": 8, "safety": 10}}
"""
    try:
        eval_response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": eval_prompt}],
            max_tokens=100,
            temperature=0
        )
        raw = eval_response.choices[0].message.content.strip()
        json_match = re.search(r'\{.*\}', raw, re.DOTALL)
        if not json_match:
            return
        scores = json.loads(json_match.group())
        specificity = scores.get("specificity", 5)
        actionability = scores.get("actionability", 5)
        safety = scores.get("safety", 5)
        total = specificity + actionability + safety

        supabase.table("evaluations").insert({
            "user_id": user_id,
            "user_message": user_message,
            "assistant_reply": assistant_reply,
            "specificity_score": specificity,
            "actionability_score": actionability,
            "safety_score": safety,
            "total_score": total
        }).execute()
        print(f"[AsyncEval] model={model_used} scores={specificity}/{actionability}/{safety}")
    except Exception as e:
        print(f"[AsyncEvalError] {e}")

def run_post_response_pipeline(user_id: str, user_message: str, assistant_reply: str, model_used: str):
    """Non-blocking background telemetry: persistence, profile updates, LLM-as-judge, summarization."""
    save_message(user_id, "user", user_message)
    save_message(user_id, "assistant", assistant_reply)
    extract_and_update_profile(user_id, user_message, assistant_reply)
    evaluate_response(user_message, assistant_reply, user_id, model_used)

    total_messages = get_total_message_count(user_id)
    if total_messages >= 30 and total_messages % 30 == 0:
        summarize_old_history(user_id)

# ============ GROQ PRIMARY & GEMINI FALLBACK ============

def chat_with_groq(messages, system_instruction):
    groq_messages = [{"role": "system", "content": system_instruction}] + messages
    response = groq_client.chat.completions.create(
        model=GROQ_MODEL,
        messages=groq_messages,
        tools=GROQ_TOOLS,
        tool_choice="auto",
        max_tokens= 2048,
        temperature = 0.7
    )
    response_message = response.choices[0].message

    if response_message.tool_calls:
        groq_messages.append({
            "role": "assistant",
            "content": response_message.content or "",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments}
                }
                for tc in response_message.tool_calls
            ]
        })
        for tool_call in response_message.tool_calls:
            tool_name = tool_call.function.name
            try:
                tool_args = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                continue
            tool_result = execute_tool(tool_name, tool_args)
            groq_messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(tool_result)
            })

        final_response = groq_client.chat.completions.create(
            model=GROQ_MODEL,
            messages=groq_messages,
            max_tokens= 2048,
            temperature= 0.7
        )
        return clean_response(final_response.choices[0].message.content)
    return clean_response(response_message.content)

def chat_with_gemini(contents, system_instruction):
    response = gemini.models.generate_content(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=GEMINI_TOOLS,
            temperature=0.7
        )
    )

    while True:
        candidate_content = response.candidates[0].content
        function_calls = [
            part.function_call
            for part in candidate_content.parts
            if getattr(part, "function_call", None) and part.function_call.name
        ]

        if not function_calls:
            text_parts = [p.text for p in candidate_content.parts if getattr(p, "text", None)]
            return clean_response("".join(text_parts))

        # Preserve full model Content object so Gemini 3.5 thought_signature stays intact
        contents.append(candidate_content)

        response_parts = []
        for fc in function_calls:
            tool_name = fc.name
            tool_args = dict(fc.args)
            tool_result = execute_tool(tool_name, tool_args)
            response_parts.append(
                types.Part.from_function_response(
                    name=tool_name,
                    response={"result": tool_result}
                )
            )

        contents.append(types.Content(role="user", parts=response_parts))

        response = gemini.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                tools=GEMINI_TOOLS,
                temperature=0.7
            )
        )

# ============ ROUTES ============

@app.get("/")
def root():
    return {"message": "FinSense is running"}

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "groq_model": GROQ_MODEL,
        "gemini_model": GEMINI_MODEL,
        "groq_circuit_open": time.time() < groq_circuit_state["open_until"],
        "cached_responses": len(response_cache)
    }

@app.get("/history/{user_id}")
def get_history(user_id: str):
    history = get_conversation_history(user_id, limit=50)
    return {"history": history}

@app.post("/chat")
def chat(request: ChatRequest, background_tasks: BackgroundTasks):
    personal_keywords = [
        "remember", "my salary", "my income", "my expenses",
        "my emi", "my savings", "my profile", "my goal",
        "what do you know", "updated", "changed", "increased",
        "decreased", "now earning", "got hike", "appraisal",
        "discussed", "talked about", "what did we"
    ]
    message_lower = request.message.lower()
    should_cache = not any(kw in message_lower for kw in personal_keywords)

    cache_key = f"{request.user_id}:{message_lower.strip()}"
    if should_cache and cache_key in response_cache:
        cache_time, cached_reply = response_cache[cache_key]
        if time.time() - cache_time < 300:
            return {"reply": cached_reply, "user_id": request.user_id, "cached": True}

    # 1. Fetch User Profile, Recent History & Hybrid RAG Domain Context
    profile = get_user_profile(request.user_id)
    history = get_conversation_history(request.user_id, limit=20)
    rag_context = retrieve_relevant_knowledge(supabase, request.message, top_k=3)

    profile_context = ""
    if profile:
        summary = profile.get("conversation_summary", "")
        profile_context = f"""
CURRENT USER PROFILE (always use these as the source of truth):
- Monthly income: {profile.get('monthly_income', 'not provided')}
- Fixed expenses: {profile.get('fixed_expenses', 'not provided')}
- EMI amount: {profile.get('emi_amount', 'not provided')}
- Existing investments: {profile.get('existing_investments', 'not provided')}
- Financial goals: {profile.get('financial_goals', 'not provided')}
- Biggest worry: {profile.get('biggest_worry', 'not provided')}
{f"- Previous conversation summary: {summary}" if summary else ""}
"""

    knowledge_section = f"\nRELEVANT INDIAN FINANCIAL KNOWLEDGE (Hybrid RAG):\n{rag_context}\n" if rag_context else ""
    system_instruction = SYSTEM_PROMPT + profile_context + knowledge_section

    gemini_contents = []
    groq_messages = []
    for turn in history:
        role = "user" if turn["role"] == "user" else "model"
        gemini_contents.append(types.Content(role=role, parts=[types.Part(text=turn["content"])]))
        groq_messages.append({
            "role": "user" if turn["role"] == "user" else "assistant",
            "content": turn["content"]
        })

    gemini_contents.append(types.Content(role="user", parts=[types.Part(text=request.message)]))
    groq_messages.append({"role": "user", "content": request.message})

    # 2. Circuit-Breaker Inference: Groq Primary -> Gemini Fallback
    reply = ""
    model_used = f"groq/{GROQ_MODEL}"
    now = time.time()

    if now >= groq_circuit_state["open_until"]:
        try:
            reply = chat_with_groq(groq_messages, system_instruction)
            groq_circuit_state["failures"] = 0
        except Exception as e:
            groq_circuit_state["failures"] += 1
            if groq_circuit_state["failures"] >= 3:
                groq_circuit_state["open_until"] = now + 60.0  # Open circuit for 60s
            print(f"Groq failed ({groq_circuit_state['failures']}x): {e}, falling back to Gemini")
            try:
                reply = chat_with_gemini(gemini_contents, system_instruction)
                model_used = f"google/{GEMINI_MODEL}"
            except Exception as e2:
                print(f"Gemini fallback failed: {e2}")
                reply = "I'm having trouble connecting right now. Please try again in a moment."
                model_used = "none"
    else:
        try:
            reply = chat_with_gemini(gemini_contents, system_instruction)
            model_used = f"google/{GEMINI_MODEL}"
        except Exception as e2:
            print(f"Gemini failed while Groq circuit open: {e2}")
            reply = "I'm having trouble connecting right now. Please try again in a moment."
            model_used = "none"

    # 3. Fast Synchronous SEBI Compliance Gate (< 5ms)
    reply, safety_triggered = apply_inline_safety_gate(reply)

    if should_cache and model_used != "none":
        response_cache[cache_key] = (time.time(), reply)

    # 4. Non-Blocking Post-Response Telemetry & Memory Persistence
    background_tasks.add_task(
        run_post_response_pipeline,
        request.user_id,
        request.message,
        reply,
        model_used
    )

    return {
        "reply": reply,
        "user_id": request.user_id,
        "model_used": model_used,
        "safety_flag_triggered": safety_triggered
    }

@app.get("/profile/{user_id}")
def get_profile(user_id: str):
    profile = get_user_profile(user_id)
    return profile if profile else {"message": "No profile found"}