# Financial Research Pipeline

An AI-powered multi-agent equity research system for NSE-listed companies.
Given a plain-English query like *"Research Hindalco, should I buy?"*, the pipeline
produces a full PDF research report with a BUY / SELL / HOLD thesis.

## Architecture

```
main.py  (CLI entrypoint)
    └── src/
        ├── agents/
        │   ├── supervisor/          # Orchestrates all sub-agents
        │   ├── company_research/    # Web-searches company profile via Tavily
        │   ├── fundamental/         # Scrapes Screener.in + LLM analysis
        │   ├── news/                # Fetches & synthesises recent news
        │   └── thesis/              # Generates final BUY/SELL/HOLD thesis
        └── reporting/
            ├── pdf_generator.py     # ResearchPDF (fpdf2) → PDF report
            └── formatters.py        # Shared data-prep helpers
```

**Pipeline flow:**

```
query → validate → resolve_ticker → company_research
                                          │
                              ┌───────────┴───────────┐
                          fundamental               news
                              └───────────┬───────────┘
                                       thesis
                                          │
                                    format_output → PDF
```

## Setup

```bash
# 1. Clone and install (uv recommended)
uv pip install -e .

# 2. Install Playwright browser (for Screener.in ID extraction)
playwright install chromium

# 3. Copy and fill in your API keys
cp .env.example .env
```

## Usage

```bash
# Interactive
python main.py

# Pass query directly
python main.py "Research Swiggy, give me a buy/sell/hold"

# Skip PDF generation
python main.py "HINDALCO" --no-save

# Also save the raw state JSON
python main.py "Reliance Industries" --save-state
```

## Project Structure

```
financial-research/
├── main.py                        # Thin CLI entrypoint
├── pyproject.toml
├── .env                           # API keys (not committed)
├── .env.example
├── .gitignore
├── .python-version
│
├── src/
│   ├── agents/
│   │   ├── supervisor/
│   │   │   ├── graph.py           # LangGraph orchestration + all nodes
│   │   │   ├── state.py           # SupervisorState TypedDict
│   │   │   └── tools.py           # NSE ticker resolver
│   │   ├── company_research/
│   │   │   ├── graph.py           # LangGraph ReAct agent
│   │   │   ├── state.py
│   │   │   ├── schema.py          # CompanyProfile Pydantic model
│   │   │   └── tools.py           # Five Tavily search tools
│   │   ├── fundamental/
│   │   │   ├── graph.py           # fetch → LLM analysis
│   │   │   ├── state.py
│   │   │   ├── tools.py           # analyze_company entry point
│   │   │   └── utils/
│   │   │       ├── screener.py    # Screener.in scraper
│   │   │       └── formatting/    # Per-category metric builders
│   │   ├── news/
│   │   │   ├── graph.py           # strategy → fetch → analyse
│   │   │   ├── schema.py          # SearchStrategy, NewsAnalysis
│   │   │   └── state.py
│   │   └── thesis/
│   │       ├── graph.py           # Single synthesise node
│   │       ├── schema.py          # InvestmentThesis, InvestmentSignal
│   │       └── state.py
│   └── reporting/
│       ├── pdf_generator.py       # ResearchPDF class + generate_pdf()
│       └── formatters.py          # _prepare_screener, colour constants
│
├── assets/
│   └── fonts/                     # DejaVu TTF files (auto-downloaded)
├── data/
│   └── nse_tickers.csv            # NSE equity list for ticker resolution
└── reports/                       # Generated PDFs (gitignored)
```