from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage

from .state import CompanyResearchState
from .schema import CompanyProfile
from .tools import (
    get_company_overview,
    get_business_segments,
    get_strategic_position,
    get_geographic_presence,
    get_management_info,
)

# ── LLM & Tools ───────────────────────────────────────────────────────────────

_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

_tools = [
    get_company_overview,
    get_business_segments,
    get_strategic_position,
    get_geographic_presence,
    get_management_info,
]

_llm_with_tools = _llm.bind_tools(_tools)

# ── Prompts ───────────────────────────────────────────────────────────────────

RESEARCH_SYSTEM_PROMPT = """\
You are a senior equity research analyst. The current year is 2026.
You are researching a company using data from 2025–2026 where available.

You have five tools — call ALL of them exactly once:
  get_company_overview      → business model, products, industry
  get_business_segments     → revenue % breakdown, subsidiaries, JVs
  get_strategic_position    → competitive moat, company-specific risks, credit rating
  get_geographic_presence   → named plants, countries, export % of revenue
  get_management_info       → CEO/MD name + tenure, promoter %, governance flags

Rules:
- Call each tool exactly once. Do not repeat any tool call.
- Do not fabricate information. Only use what the tools return.\
"""

SYNTHESIS_SYSTEM_PROMPT = """\
You are an equity research data extractor. The current year is 2026.
Extract a structured CompanyProfile strictly from the source material provided.

RULES — enforce these hard:

1. ONLY use facts explicitly present in the source material.
   Never invent names, figures, percentages, or dates.

2. business_segments: For each segment write 3–4 sentences:
   (1) what it produces or does,
   (2) revenue or % contribution,
   (3) margin or profitability if available,
   (4) recent growth direction.

   subsidiary: For each include: full legal name, ownership %,
   what it does in 2 sentences, revenue or scale if stated.
   Exclude shell or holding entities with no operating business.

3. competitive_moat: Minimum 4 advantages. Each must:
   (1) name a specific asset, resource, metric, or contract — not a category,
   (2) explain why it is hard for competitors to replicate,
   (3) be unique to this company, not generic to its sector.

4. geographic_presence: must name specific countries, states, or plant locations.
   "India and international markets" is not acceptable.

5. management_quality: must include the CEO/MD's actual name and their tenure in years.
   If not found, write exactly: "Not available in sources."

6. key_risk_factors: every risk must be specific to this company.
   Each risk must pass this test: "could this sentence appear verbatim in a
   competitor's risk section?" If yes, rewrite with this company's specific
   exposure or omit it.

7. For any genuinely missing field, write exactly: "Not available in sources."
   Do not write plausible-sounding filler.\
"""


# ── Nodes ─────────────────────────────────────────────────────────────────────

async def research_agent(state: CompanyResearchState) -> dict:
    messages = state.get("messages", [])

    if not messages:
        company = state.get("company_name", state["ticker"])
        messages = [
            SystemMessage(content=RESEARCH_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Research this company: {company} (ticker: {state['ticker']}). "
                    f"Call all five tools now."
                )
            ),
        ]

    return {"messages": [await _llm_with_tools.ainvoke(messages)]}


async def synthesize_node(state: CompanyResearchState) -> dict:
    tool_results = "\n\n---\n\n".join(
        msg.content
        for msg in state.get("messages", [])
        if isinstance(msg, ToolMessage) and msg.content
    )

    if not tool_results:
        return {"error": "No tool results found", "company_profile": None}

    company = state.get("company_name", state["ticker"])

    try:
        profile: CompanyProfile = await _llm.with_structured_output(CompanyProfile).ainvoke([
            SystemMessage(content=SYNTHESIS_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Company: {company} | Ticker: {state['ticker']}\n\n"
                    f"Source Material:\n{tool_results}"
                )
            ),
        ])
        return {"company_profile": profile.model_dump()}

    except Exception as e:
        return {"error": f"Synthesis failed: {e}", "company_profile": None}


# ── Graph ─────────────────────────────────────────────────────────────────────

def create_company_research_agent():
    graph = StateGraph(CompanyResearchState)

    graph.add_node("research_agent", research_agent)
    graph.add_node("tools", ToolNode(_tools))
    graph.add_node("synthesize", synthesize_node)

    graph.set_entry_point("research_agent")

    graph.add_conditional_edges(
        "research_agent",
        tools_condition,
        {"tools": "tools", "__end__": "synthesize"},
    )
    graph.add_edge("tools", "research_agent")
    graph.add_edge("synthesize", END)

    return graph.compile()


company_research_agent = create_company_research_agent()
