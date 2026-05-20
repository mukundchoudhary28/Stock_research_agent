# 📊 Financial Research Pipeline

> An AI-powered multi-agent equity research system for NSE-listed companies. Ask a plain-English question like *"Should I buy Hindalco?"* and get a full institutional-style PDF research report with a **BUY / SELL / HOLD** thesis.

---

## ✨ Features

- **Multi-agent orchestration** via LangGraph — four specialized agents working in parallel under a central supervisor
- **Automatic ticker resolution** — type a company name, not a symbol
- **Fundamental analysis** sourced live from [Screener.in](https://www.screener.in) via Playwright
- **News sentiment analysis** via Tavily web search
- **Structured Pydantic output** — every agent produces typed, validated data
- **PDF report generation** — 10–12 page institutional-style reports with BUY/SELL/HOLD signal, price targets, and supporting analysis
- **Async CLI** with configurable execution modes, optional JSON state export, and clean progress logging

---

## 🏗️ Architecture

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

### Agents

| Agent | Responsibility |
|-------|---------------|
| **Supervisor** | Orchestrates all sub-agents via shared LangGraph state |
| **Company Research** | LangGraph ReAct agent — searches company profile via Tavily |
| **Fundamental** | Scrapes Screener.in with Playwright + LLM analysis of financial metrics |
| **News** | Fetches & synthesises recent news; produces sentiment score |
| **Thesis** | Aggregates all signals → generates BUY/SELL/HOLD with price targets |

---

## 🗂️ Project Structure

```
Stock_research_agent/
├── main.py                        # CLI entrypoint
├── pyproject.toml
├── .env.example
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
│   │   │   └── tools.py           # Tavily search tools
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
│       └── formatters.py          # Data-prep helpers, colour constants
│
├── assets/fonts/                  # DejaVu TTF files (auto-downloaded)
├── data/nse_tickers.csv           # NSE equity list for ticker resolution
└── reports/                       # Generated PDFs (gitignored)
```

---

## ⚙️ Setup

### Prerequisites

- Python 3.11+
- [`uv`](https://github.com/astral-sh/uv) (recommended) or `pip`
- An [OpenAI API key](https://platform.openai.com/api-keys)
- A [Tavily API key](https://tavily.com/)

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/mukundchoudhary28/Stock_research_agent.git
cd Stock_research_agent

# 2. Install dependencies
uv pip install -e .

# 3. Install Playwright browser (required for Screener.in scraping)
playwright install chromium

# 4. Configure API keys
cp .env.example .env
# Then edit .env and fill in your keys
```

### Environment Variables

```env
OPENAI_API_KEY=<your-openai-api-key>
TAVILY_API_KEY=<your-tavily-api-key>
```

---

## 🚀 Usage

```bash
# Interactive mode (prompts for input)
python main.py

# Pass a query directly
python main.py "Research Hindalco, should I buy?"

# Skip PDF generation
python main.py "Should I buy TCS?" --no-save

# Save raw pipeline state as JSON (useful for debugging)
python main.py "Reliance Industries" --save-state
```

### CLI Options

| Flag | Description |
|------|-------------|
| `query` | Company name or research question (prompted if omitted) |
| `--no-save` | Skip PDF report generation |
| `--save-state` | Also save full pipeline state as a JSON file |

### Example Output (terminal summary)

```
------------------------------------------------------------
  SUMMARY
------------------------------------------------------------
  Company   : Hindalco Industries Limited (HINDALCO)
  Signal    : HOLD
  Confidence: 0.65
  Horizon   : medium_term
  Sentiment : cautiously_bullish (score: 0.2)
  Targets   : Rs.800.0 / Rs.950.0 / Rs.1200.0
------------------------------------------------------------
```

The generated PDF report is saved to the `reports/` directory.

---

## 🛠️ Tech Stack

| Category | Tools |
|----------|-------|
| **Agent Orchestration** | LangGraph, LangChain |
| **LLM** | OpenAI GPT-4o |
| **Web Search** | Tavily |
| **Web Scraping** | Playwright, Screener.in |
| **Data Validation** | Pydantic |
| **PDF Generation** | fpdf2 |
| **Async Runtime** | Python asyncio |
| **Dependency Management** | uv |

---

## ⚠️ Disclaimer

This project is for **educational and research purposes only**. The reports generated by this system are AI-synthesised and should **not** be used as the sole basis for investment decisions. Always consult a qualified financial advisor before investing.

---

## 📄 License

This project is open-source. See the repository for details.