from mcp.server.mcpserver import MCPServer
from main import (
    calculate_sip_returns,
    calculate_emi,
    check_emergency_fund,
    calculate_fd_returns,
    search_financial_info,
    supabase,
)
from knowledge_base import retrieve_relevant_knowledge

mcp = MCPServer("FinSense Financial Tools")

@mcp.tool()
def sip_calculator(monthly_amount: float, years: int, expected_rate: float = 12.0) -> dict:
    """Calculate future corpus and returns for a monthly Indian Mutual Fund SIP."""
    return calculate_sip_returns(monthly_amount, years, expected_rate)

@mcp.tool()
def loan_emi_calculator(principal: float, annual_rate: float, tenure_months: int) -> dict:
    """Calculate monthly EMI, total interest, and total repayment for an Indian loan."""
    return calculate_emi(principal, annual_rate, tenure_months)

@mcp.tool()
def emergency_fund_audit(monthly_expenses: float, current_savings: float) -> dict:
    """Audit emergency fund readiness (3-6 months rule) and compute months to close shortfall."""
    return check_emergency_fund(monthly_expenses, current_savings)

@mcp.tool()
def fd_maturity_calculator(principal: float, annual_rate: float = 7.0, years: int = 5) -> dict:
    """Calculate quarterly compounded Fixed Deposit maturity value in INR."""
    return calculate_fd_returns(principal, annual_rate, years)

@mcp.tool()
def query_indian_finance_kb(query: str, top_k: int = 3) -> str:
    """Retrieve Indian personal finance guidelines (80C, 80CCD, PPF, SGB, SEBI rules) via Hybrid RAG."""
    return retrieve_relevant_knowledge(supabase, query, top_k=top_k)

@mcp.tool()
def live_indian_finance_search(query: str) -> dict:
    """Search current Indian bank FD rates, RBI repo rates, and financial updates."""
    return search_financial_info(query)

if __name__ == "__main__":
    mcp.run()