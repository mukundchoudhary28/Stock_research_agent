"""
Financial Research Pipeline — CLI Entrypoint

Usage:
    python main.py "Research Hindalco"
    python main.py "Should I buy TCS?" --no-save
    python main.py "Reliance buy or sell?" --save-state
"""
import asyncio
import argparse
import json
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()  # Load .env once at startup — agents must not call this themselves

from src.core.config import REPORTS_DIR
from src.agents.supervisor.graph import supervisor
from src.reporting.pdf_generator import generate_pdf


# ── Pipeline runner ───────────────────────────────────────────────────────────

async def run(query: str) -> dict:
    """Invoke the full multi-agent pipeline and return the final state."""
    print(f"\n{'='*60}")
    print(f"  EQUITY RESEARCH PIPELINE")
    print(f"  Query : {query}")
    print(f"  Time  : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}\n")

    return await supervisor.ainvoke({
        "raw_query":            query,
        "company_name":         None,
        "ticker":               None,
        "intent":               None,
        "horizon":              None,
        "company_profile":      None,
        "raw_screener_data":    None,
        "fundamental_analysis": None,
        "news_analysis":        None,
        "thesis":               None,
        "final_report":         None,
        "errors":               [],
    })


# ── Output helpers ────────────────────────────────────────────────────────────

def print_summary(result: dict) -> None:
    thesis  = result.get("thesis") or {}
    signal  = thesis.get("investment_signal") or {}
    news    = result.get("news_analysis") or {}
    errors  = result.get("errors") or []

    print(f"\n{'-'*60}")
    print(f"  SUMMARY")
    print(f"{'-'*60}")
    print(f"  Company   : {result.get('company_name', 'N/A')} ({result.get('ticker', 'N/A')})")
    print(f"  Signal    : {signal.get('signal', 'N/A')}")
    print(f"  Confidence: {signal.get('confidence', 'N/A')}")
    print(f"  Horizon   : {signal.get('time_horizon', 'N/A')}")
    print(f"  Sentiment : {news.get('overall_sentiment', 'N/A')} "
          f"(score: {news.get('sentiment_score', 'N/A')})")
    print(f"  Targets   : Rs.{signal.get('target_price_low', 'N/A')} / "
          f"Rs.{signal.get('target_price_base', 'N/A')} / "
          f"Rs.{signal.get('target_price_high', 'N/A')}")

    if errors:
        print(f"\n  (!) {len(errors)} pipeline error(s):")
        for e in errors:
            print(f"      * {e}")

    print(f"{'-'*60}\n")


def save_state_json(result: dict) -> Path:
    """Persist the full pipeline state (minus the formatted report) as JSON."""
    REPORTS_DIR.mkdir(exist_ok=True)
    ticker = result.get("ticker", "UNKNOWN")
    ts     = datetime.now().strftime("%Y%m%d_%H%M%S")
    path   = REPORTS_DIR / f"{ticker}_{ts}_state.json"

    serialisable = {k: v for k, v in result.items() if k != "final_report"}
    path.write_text(
        json.dumps(serialisable, indent=2, default=str),
        encoding="utf-8",
    )
    print(f"  State JSON → {path}")
    return path


# ── CLI ───────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="AI-powered equity research pipeline for Indian markets.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
    python main.py "Research Hindalco"
    python main.py "Should I buy TCS?" --no-save
    python main.py "Reliance buy or sell?" --save-state
        """,
    )
    parser.add_argument(
        "query",
        nargs="?",
        default=None,
        help="Company name or research question (prompted if omitted)",
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Skip PDF generation",
    )
    parser.add_argument(
        "--save-state",
        action="store_true",
        help="Also save raw pipeline state as JSON",
    )
    return parser


async def main() -> None:
    parser = build_parser()
    args   = parser.parse_args()

    query = args.query or input("Enter research query. Make sure to input the full company name: ").strip()
    if not query:
        print("No query provided. Exiting.")
        return

    result = await run(query)
    print_summary(result)

    if not args.no_save:
        REPORTS_DIR.mkdir(exist_ok=True)
        generate_pdf(result)

    if args.save_state:
        save_state_json(result)


if __name__ == "__main__":
    asyncio.run(main())
