"""
Screener.in scraper.

Fetches financial tables (P&L, balance sheet, cash flow, ratios, shareholding)
and peer comparison data for a given NSE ticker.
"""

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

API_HEADERS = {
    **HEADERS,
    "X-Requested-With": "XMLHttpRequest",
    "Referer": "https://www.screener.in/",
}


def scrape_screener(ticker: str) -> dict:
    """
    Scrape all fundamental data for a company from Screener.in.

    Returns a dict with keys: metrics, company_id, profit_loss,
    quarterly_results, balance_sheet, cash_flow, ratios, shareholding,
    peers, about.
    """
    urls = ["/consolidated/", "/"]
    data: dict = {}

    soup, scrape_url = _get_soup(ticker, urls)

    data["metrics"] = _extract_metrics(soup)
    if not data["metrics"] or not any(v for v in data["metrics"].values() if v):
        print("Retrying with standalone URL...")
        soup, scrape_url = _get_soup(ticker, ["/"])
        data["metrics"] = _extract_metrics(soup)

    data["company_id"]        = _get_warehouse_id(scrape_url)
    data["profit_loss"]       = _parse_table(soup, "profit-loss")
    data["quarterly_results"] = _parse_table(soup, "quarters")
    data["balance_sheet"]     = _parse_table(soup, "balance-sheet")
    data["cash_flow"]         = _parse_table(soup, "cash-flow")
    data["ratios"]            = _parse_table(soup, "ratios")
    data["shareholding"]      = _parse_table(soup, "shareholding")
    data["peers"]             = _fetch_peers(data.get("company_id"), ticker)
    data["about"]             = _extract_about(soup)

    return data


# ── Private helpers ────────────────────────────────────────────────────────────

def _get_soup(ticker: str, url_paths: list) -> tuple:
    """Fetch page HTML — tries consolidated view first, falls back to standalone."""
    for path in url_paths:
        url = f"https://www.screener.in/company/{ticker}{path}"
        try:
            res = requests.get(url, headers=HEADERS, timeout=15)
            if res.status_code == 200:
                return BeautifulSoup(res.text, "html.parser"), url
        except Exception as exc:
            print(f"  [Fetch warning] {url}: {exc}")
            continue

    raise RuntimeError(
        f"Could not fetch Screener page for '{ticker}'. "
        "Check the ticker symbol or your network connection."
    )


def _get_warehouse_id(scrape_url: str | None) -> str | None:
    """Extract the internal warehouse/company ID via Playwright network interception."""
    if not scrape_url:
        return None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page    = browser.new_page()

            warehouse_id = None

            def _handle_request(request):
                nonlocal warehouse_id
                import re
                match = re.search(r"/api/company/(\d+)/peers/", request.url)
                if match:
                    warehouse_id = match.group(1)

            page.on("request", _handle_request)
            page.goto(scrape_url, wait_until="domcontentloaded", timeout=15_000)
            page.wait_for_timeout(4_000)
            browser.close()

        return warehouse_id
    except Exception as exc:
        print(f"  [Playwright warning] Could not extract warehouse ID: {exc}")
        return None


def _extract_metrics(soup: BeautifulSoup) -> dict:
    metrics: dict = {}
    try:
        ul = soup.find("ul", id="top-ratios")
        if not ul:
            return metrics

        for li in ul.find_all("li"):
            name_el   = li.find("span", class_="name")
            value_wrapper = li.find("span", class_="value")
            number_el = value_wrapper.find("span", class_="number") if value_wrapper else None

            if name_el and number_el:
                name  = name_el.get_text(strip=True)
                value = number_el.get_text(strip=True)
                if name:
                    metrics[name] = value

    except Exception as exc:
        metrics["_error"] = str(exc)

    return metrics


def _parse_table(soup: BeautifulSoup, section_id: str) -> list[dict]:
    try:
        section = soup.find("section", id=section_id)
        if not section:
            return []

        table = section.find("table")
        if not table:
            return []

        raw_headers = [th.get_text(strip=True) for th in table.find_all("th")]
        headers     = _dedupe_headers(raw_headers)

        rows = []
        for tr in table.find_all("tr")[1:]:
            cols = [td.get_text(separator=" ", strip=True) for td in tr.find_all("td")]
            if not cols:
                continue

            if len(cols) < len(headers):
                cols += [""] * (len(headers) - len(cols))
            elif len(cols) > len(headers):
                cols = cols[: len(headers)]

            rows.append(dict(zip(headers, cols)))

        return rows

    except Exception as exc:
        return [{"_error": str(exc)}]


def _dedupe_headers(raw: list[str]) -> list[str]:
    seen: dict = {}
    result = []
    for i, h in enumerate(raw):
        key = h if h else f"col_{i}"
        if key in seen:
            seen[key] += 1
            key = f"{key}_{seen[key]}"
        else:
            seen[key] = 0
        result.append(key)
    return result


def _fetch_peers(company_id: str | None, ticker: str) -> list:
    if not company_id:
        print(f"  [Peers warning] No company_id for {ticker}, skipping peers.")
        return [{"_error": "No company_id available"}]

    url = f"https://www.screener.in/api/company/{company_id}/peers/"

    try:
        res = requests.get(url, headers=HEADERS, timeout=15)

        if res.status_code != 200:
            return [{"_error": f"HTTP {res.status_code}"}]

        soup  = BeautifulSoup(res.text, "html.parser")
        table = soup.find("table")

        if not table:
            return []

        raw_headers = [th.get_text(strip=True) for th in table.find_all("th")]
        headers     = _dedupe_headers(raw_headers)

        peers = []
        for tr in table.find_all("tr")[1:]:
            cols = [td.get_text(separator=" ", strip=True) for td in tr.find_all("td")]
            if not cols:
                continue

            if len(cols) < len(headers):
                cols += [""] * (len(headers) - len(cols))
            elif len(cols) > len(headers):
                cols = cols[: len(headers)]

            peer_row = dict(zip(headers, cols))

            first_td = tr.find("td")
            if first_td:
                a_tag = first_td.find("a")
                if a_tag:
                    peer_row["_url"] = "https://www.screener.in" + a_tag.get("href", "")

            peers.append(peer_row)

        return peers

    except Exception as exc:
        return [{"_error": str(exc)}]


def _extract_about(soup: BeautifulSoup) -> str:
    try:
        about_section = soup.find("div", class_="company-profile")
        if about_section:
            return about_section.get_text(separator=" ", strip=True)

        intro = soup.find("p", class_="about")
        if intro:
            return intro.get_text(separator=" ", strip=True)

    except Exception:
        pass

    return ""
