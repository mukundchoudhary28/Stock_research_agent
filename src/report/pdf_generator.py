"""
PDF Report Generator

Builds a multi-page equity research PDF using fpdf2 and DejaVu fonts.
Fonts are auto-downloaded to assets/fonts/ on first run.
"""

from __future__ import annotations

import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

try:
    from fpdf import FPDF
except ImportError:
    raise ImportError("Please install fpdf2: pip install fpdf2")

from .formatters import (
    C_NAVY, C_TEAL, C_GOLD, C_BUY, C_SELL, C_HOLD,
    C_BODY, C_GREY, C_LIGHT, C_WHITE, C_RULE, C_ORANGE,
    SIGNAL_COLORS, SENTIMENT_COLORS,
    prepare_screener_for_pdf,
)

# ── Paths ─────────────────────────────────────────────────────────────────────

# Resolve project root from this file's location:
# src/reporting/pdf_generator.py → parent.parent.parent = project root
_PROJECT_ROOT = Path(__file__).parent.parent.parent
_FONT_DIR     = _PROJECT_ROOT / "assets" / "fonts"
_OUTPUT_DIR   = _PROJECT_ROOT / "reports"

_DEJAVU_URLS = {
    "DejaVuSans.ttf":            "https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37/ttf/DejaVuSans.ttf",
    "DejaVuSans-Bold.ttf":       "https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37/ttf/DejaVuSans-Bold.ttf",
    "DejaVuSans-Oblique.ttf":    "https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37/ttf/DejaVuSans-Oblique.ttf",
    "DejaVuSans-BoldOblique.ttf":"https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37/ttf/DejaVuSans-BoldOblique.ttf",
}


def _ensure_fonts() -> Path:
    """Download DejaVu fonts to assets/fonts/ if not already present."""
    _FONT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, url in _DEJAVU_URLS.items():
        path = _FONT_DIR / filename
        if not path.exists() or path.stat().st_size < 1024:
            print(f"  Downloading {filename}...")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            if not data.startswith(b"\x00\x01\x00\x00"):
                raise ValueError(
                    f"Downloaded {filename} is not a valid TTF font. "
                    "Please manually download from https://dejavu-fonts.github.io/ "
                    "and place in ./assets/fonts/."
                )
            path.write_bytes(data)
            print(f"  ✓ Saved {path} ({path.stat().st_size:,} bytes)")
    return _FONT_DIR


# ── PDF class ─────────────────────────────────────────────────────────────────

class ResearchPDF(FPDF):

    def __init__(self, company: str, ticker: str):
        super().__init__()
        fonts = _ensure_fonts()
        self.add_font("DV", "",   str(fonts / "DejaVuSans.ttf"), uni=True)
        self.add_font("DV", "B",  str(fonts / "DejaVuSans-Bold.ttf"), uni=True)
        self.add_font("DV", "I",  str(fonts / "DejaVuSans-Oblique.ttf"), uni=True)
        self.add_font("DV", "BI", str(fonts / "DejaVuSans-BoldOblique.ttf"), uni=True)

        self.set_auto_page_break(auto=True, margin=22)
        self.set_margins(15, 15, 15)
        self._company = company
        self._ticker  = ticker

    def cw(self) -> float:
        return self.w - self.l_margin - self.r_margin

    # ── Header / footer ───────────────────────────────────────────────────────

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("DV", "", 7.5)
        self.set_text_color(*C_NAVY)
        self.cell(self.cw() / 2, 8, f"{self._company}  ({self._ticker})", align="L")
        self.cell(self.cw() / 2, 8, "Equity Research  |  Confidential", align="R", ln=1)
        self.set_draw_color(*C_RULE)
        self.set_line_width(0.3)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self):
        if self.page_no() == 1:
            return
        self.set_y(-13)
        self.set_draw_color(*C_RULE)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.set_font("DV", "I", 7.5)
        self.set_text_color(*C_GREY)
        self.cell(self.cw() / 2, 8, f"Page {self.page_no()}", align="L")
        self.cell(self.cw() / 2, 8, f"Generated {datetime.now().strftime('%B %d, %Y')}", align="R")

    # ── Drawing helpers ───────────────────────────────────────────────────────

    def _section(self, title: str):
        self.ln(4)
        self.set_font("DV", "B", 12)
        self.set_text_color(*C_NAVY)
        self.cell(0, 8, title.upper(), ln=1)
        self.set_draw_color(*C_TEAL)
        self.set_line_width(0.8)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def _subsection(self, title: str):
        self.set_font("DV", "B", 9.5)
        self.set_text_color(*C_TEAL)
        self.cell(0, 6, title, ln=1)
        self.ln(1)

    def _body(self, text: str, size: float = 9):
        self.set_font("DV", "", size)
        self.set_text_color(*C_BODY)
        self.multi_cell(self.cw(), 5.5, str(text))
        self.ln(2)

    def _bullet(self, text: str, color=None, size: float = 9):
        self.set_font("DV", "", size)
        self.set_text_color(*(color or C_BODY))
        indent, bullet_w = 5, 5
        self.set_x(self.l_margin + indent)
        self.cell(bullet_w, 5.5, "\u2022", align="L")         
        self.multi_cell(self.cw() - indent - bullet_w, 5.5, str(text))
        self.ln(0.5)

    def _rule(self, color=C_RULE, thickness=0.3):
        self.set_draw_color(*color)
        self.set_line_width(thickness)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(3)

    def _tag(self, text: str, bg: tuple, x: float, y: float, w: float = None, h: float = 5):
        self.set_xy(x, y)
        self.set_font("DV", "B", 6.5)
        text_upper = f"  {text.upper()}"
        if w is None:
            w = self.get_string_width(text_upper) + 4
        self.set_fill_color(*bg)
        self.set_text_color(*C_WHITE)
        self.cell(w, h, text_upper, fill=True, ln=0)

    def _check_page_break(self, needed_height: float):
        if self.get_y() + needed_height > self.page_break_trigger:
            self.add_page()

    # ── Pages ─────────────────────────────────────────────────────────────────

    def page_cover(self, result: dict):
        self.add_page()
        profile = result.get("company_profile") or {}
        company = profile.get("company_name") or result.get("company_name", "Unknown")
        sector  = profile.get("sector", "")
        ticker  = result.get("ticker", "N/A")

        # Navy top band
        self.set_fill_color(*C_NAVY)
        self.rect(0, 0, 210, 55, style="F")

        self.set_xy(15, 14)
        self.set_font("DV", "B", 22)
        self.set_text_color(*C_WHITE)
        self.cell(0, 12, company)

        self.set_xy(15, 28)
        self.set_font("DV", "", 11)
        self.set_text_color(*C_GOLD)
        self.cell(0, 8, f"{ticker}   |   {sector}   |   Equity Research Report")

        self.set_xy(15, 42)
        self.set_font("DV", "I", 9)
        self.set_text_color(176, 196, 222)
        self.cell(0, 6, f"Generated {datetime.now().strftime('%B %d, %Y')}")

        thesis   = result.get("thesis") or {}
        signal   = thesis.get("investment_signal") or {}
        news     = result.get("news_analysis") or {}
        sig_val  = (signal.get("signal") or "N/A").upper()
        sig_col  = SIGNAL_COLORS.get(sig_val, C_HOLD)
        sent     = news.get("overall_sentiment", "neutral")
        sent_col = SENTIMENT_COLORS.get(sent, C_GREY)

        self.set_y(65)
        box_w, box_h = 55, 28
        gx, gy = self.l_margin, self.get_y()

        # Signal pill
        self.set_fill_color(*sig_col)
        self.rect(gx, gy, box_w, box_h, style="F")
        self.set_xy(gx, gy + 4)
        self.set_font("DV", "B", 20)
        self.set_text_color(*C_WHITE)
        self.cell(box_w, 10, sig_val, align="C")
        self.set_xy(gx, gy + 16)
        self.set_font("DV", "", 8)
        conf = signal.get("confidence", "")
        hor  = (signal.get("time_horizon") or "").replace("_", " ").title()
        self.cell(box_w, 5, f"Confidence {conf}  |  {hor}", align="C")

        # Sentiment pill
        sx = gx + box_w + 4
        self.set_fill_color(*sent_col)
        self.rect(sx, gy, box_w, box_h, style="F")
        self.set_xy(sx, gy + 3)
        self.set_font("DV", "B", 11)
        self.set_text_color(*C_WHITE)
        self.cell(box_w, 7, sent.replace("_", " ").title(), align="C")
        self.set_xy(sx, gy + 12)
        self.set_font("DV", "", 8)
        self.cell(box_w, 5, f"Score: {news.get('sentiment_score', 'N/A')}", align="C")
        self.set_xy(sx, gy + 18)
        self.set_font("DV", "I", 7.5)
        self.cell(box_w, 5, news.get("data_freshness", ""), align="C")

        # Price targets block
        tx = sx + box_w + 4
        self.set_fill_color(*C_NAVY)
        self.rect(tx, gy, box_w + 10, box_h, style="F")
        self.set_xy(tx, gy + 2)
        self.set_font("DV", "B", 7.5)
        self.set_text_color(*C_GOLD)
        self.cell(box_w + 10, 5, "PRICE TARGETS (Rs.)", align="C")

        targets = [
            ("Bear", signal.get("target_price_low",  "N/A"), C_SELL),
            ("Base", signal.get("target_price_base", "N/A"), C_WHITE),
            ("Bull", signal.get("target_price_high", "N/A"), C_BUY),
        ]
        tcw = (box_w + 10) / 3
        for i, (lbl, val, col) in enumerate(targets):
            self.set_xy(tx + i * tcw, gy + 9)
            self.set_font("DV", "", 7)
            self.set_text_color(*C_GREY)
            self.cell(tcw, 4, lbl, align="C")
            self.set_xy(tx + i * tcw, gy + 14)
            self.set_font("DV", "B", 10)
            self.set_text_color(*col)
            price_str = str(val) if val is not None else "N/A"
            if price_str not in ("N/A", "None", "") and "." in price_str:
                try:
                    price_str = f"{float(price_str):,.0f}"
                except ValueError:
                    pass
            self.cell(tcw, 6, price_str, align="C")

        # Executive summary
        self.set_y(gy + box_h + 8)
        self._rule(C_TEAL, 0.6)
        summary = thesis.get("executive_summary", "")
        if summary:
            self.set_font("DV", "", 8.5)
            self.set_text_color(*C_BODY)
            self.multi_cell(self.cw(), 5.5, summary)

        # Disclaimer
        self.set_y(260)
        self._rule()
        self.set_font("DV", "I", 7.5)
        self.set_text_color(*C_GREY)
        self.multi_cell(self.cw(), 4.5,
            "This report is generated by an AI-powered equity research pipeline for informational "
            "purposes only. It does not constitute investment advice. Conduct your own due diligence "
            "before investing.", align="C")

    def page_company_profile(self, result: dict):
        self.add_page()
        self._section("1. Company Profile")
        profile = result.get("company_profile") or {}

        self._body(profile.get("business_summary", "N/A"))

        segments = profile.get("business_segments") or []
        if segments:
            self._subsection("Business Segments")
            cw     = self.cw()
            col_w  = [40, 20, cw - 60]
            self.set_fill_color(*C_NAVY)
            self.set_text_color(*C_WHITE)
            self.set_font("DV", "B", 8)
            for txt, w in zip(["Segment", "Rev %", "Description"], col_w):
                self.cell(w, 7, txt, border=0, fill=True, align="L")
            self.ln()
            for i, s in enumerate(segments):
                bg  = C_LIGHT if i % 2 == 0 else C_WHITE
                self.set_fill_color(*bg)
                pct     = s.get("revenue_contribution_pct")
                pct_str = f"{pct}%" if pct else "N/A"
                row_data = [s.get("name", ""), pct_str, s.get("description", "")]
                max_h    = 6
                start_x  = self.l_margin
                start_y  = self.get_y()
                for txt, w in zip(row_data, col_w):
                    self.set_xy(start_x, start_y)
                    self.set_font("DV", "", 8)
                    self.set_text_color(*C_BODY)
                    self.multi_cell(w, 5.5, txt, fill=True)
                    max_h   = max(max_h, self.get_y() - start_y)
                    start_x += w
                self.set_y(start_y + max_h)
            self.ln(3)

        subs = profile.get("subsidiary") or []
        if subs:
            self._subsection("Key Subsidiaries")
            for s in subs:
                pct  = s.get("ownership_pct", "N/A")
                name = s.get("name", "")
                desc = s.get("description", "")
                self.set_font("DV", "B", 8.5)
                self.set_text_color(*C_NAVY)
                self.cell(0, 5.5, f"{name}  ({pct}% owned)", ln=1)
                self.set_font("DV", "", 8.5)
                self.set_text_color(*C_BODY)
                self.set_x(self.l_margin + 4)
                self.multi_cell(self.cw() - 4, 5.5, desc)
                self.ln(1)

        for label, field in [
            ("Competitive Moat",    "competitive_moat"),
            ("Geographic Presence", "geographic_presence"),
            ("Management",          "management_quality"),
        ]:
            val = profile.get(field)
            if val:
                self._subsection(label)
                self._body(str(val))

        self._subsection("Recent Strategic Initiatives")
        for item in (profile.get("recent_strategic_initiatives") or []):
            self._bullet(item)

        self._subsection("Key Risk Factors")
        for item in (profile.get("key_risk_factors") or []):
            self._bullet(item, color=C_BODY)

    def page_fundamentals(self, result: dict):
        self.add_page()
        self._section("2. Fundamental Analysis")

        raw      = result.get("raw_screener_data") or {}
        screener = prepare_screener_for_pdf(raw)
        rows     = screener.get("rows", [])

        if rows:
            self._subsection("Key Financial Metrics")
            half = self.cw() / 2 - 3
            mid  = len(rows) // 2 + len(rows) % 2
            left, right = rows[:mid], rows[mid:]

            start_y = self.get_y()
            for i, (lbl, val, ctx) in enumerate(left):
                bg = C_LIGHT if i % 2 == 0 else C_WHITE
                self.set_fill_color(*bg)
                self.set_x(self.l_margin)
                self.set_font("DV", "", 7.5)
                self.set_text_color(*C_GREY)
                self.cell(38, 5.8, lbl, fill=True, align="L")
                self.set_font("DV", "B", 8.5)
                self.set_text_color(*C_NAVY)
                self.cell(22, 5.8, val, fill=True, align="L")
                self.set_font("DV", "I", 7)
                self.set_text_color(*C_GREY)
                self.cell(half - 60, 5.8, ctx, fill=True, align="L", ln=1)

            mid_y = self.get_y()
            self.set_y(start_y)
            for i, (lbl, val, ctx) in enumerate(right):
                bg = C_LIGHT if i % 2 == 0 else C_WHITE
                self.set_fill_color(*bg)
                self.set_x(self.l_margin + half + 6)
                self.set_font("DV", "", 7.5)
                self.set_text_color(*C_GREY)
                self.cell(38, 5.8, lbl, fill=True, align="L")
                self.set_font("DV", "B", 8.5)
                self.set_text_color(*C_NAVY)
                self.cell(22, 5.8, val, fill=True, align="L")
                self.set_font("DV", "I", 7)
                self.set_text_color(*C_GREY)
                self.cell(half - 60, 5.8, ctx, fill=True, align="L", ln=1)

            self.set_y(max(mid_y, self.get_y()) + 4)


        fa = result.get("fundamental_analysis") or ""
        if fa:
            self._subsection("Analyst Note")
            # Normalize line endings first
            fa = fa.replace("\r\n", "\n").replace("\r", "\n")
            for block in fa.split("\n\n"):
                block = block.strip()
                if not block:
                    continue

                lines = block.splitlines()
                header_line = lines[0].strip()
                body_lines = [l.strip() for l in lines[1:] if l.strip()]

                if header_line.startswith("###"):
                    self.set_font("DV", "B", 9)
                    self.set_text_color(*C_NAVY)
                    self.cell(0, 6, header_line.lstrip("# ").strip(), ln=1)
                    self.ln(1)
                    if body_lines:
                        self.set_font("DV", "", 8.5)
                        self.set_text_color(*C_BODY)
                        self.multi_cell(self.cw(), 5.5, "\n".join(body_lines))
                        self.ln(2)

                elif header_line.startswith("##"):
                    self.set_font("DV", "B", 10)
                    self.set_text_color(*C_TEAL)
                    self.cell(0, 7, header_line.lstrip("# ").strip(), ln=1)
                    self.ln(1)
                    if body_lines:
                        self.set_font("DV", "", 8.5)
                        self.set_text_color(*C_BODY)
                        self.multi_cell(self.cw(), 5.5, "\n".join(body_lines))
                        self.ln(2)

                else:
                    # Regular paragraph block
                    self.set_font("DV", "", 8.5)
                    self.set_text_color(*C_BODY)
                    self.multi_cell(self.cw(), 5.5, block)
                    self.ln(2)

        # fa = result.get("fundamental_analysis") or ""
        # if fa:
        #     self._subsection("Analyst Note")
        #     for block in fa.split("\n\n"):
        #         block = block.strip()
        #         if not block:
        #             continue
        #         if block.startswith("###"):
        #             self.set_font("DV", "B", 9)
        #             self.set_text_color(*C_NAVY)
        #             self.cell(0, 6, block.lstrip("# ").strip(), ln=1)
        #             self.ln(1)
        #         elif block.startswith("##"):
        #             self.set_font("DV", "B", 10)
        #             self.set_text_color(*C_TEAL)
        #             self.cell(0, 7, block.lstrip("# ").strip(), ln=1)
        #             self.ln(1)
        #         else:
        #             self.set_font("DV", "", 8.5)
        #             self.set_text_color(*C_BODY)
        #             self.multi_cell(self.cw(), 5.5, block)
        #             self.ln(2)

    def page_news(self, result: dict):
        self.add_page()
        self._section("3. News Flow & Market Context")
        news     = result.get("news_analysis") or {}
        thesis   = result.get("thesis") or {}
        sent     = news.get("overall_sentiment", "neutral")
        sent_col = SENTIMENT_COLORS.get(sent, C_GREY)
        score    = news.get("sentiment_score", "N/A")
        fresh    = news.get("data_freshness", "N/A")

        self.set_fill_color(*sent_col)
        self.rect(self.l_margin, self.get_y(), self.cw(), 9, style="F")
        self.set_font("DV", "B", 9)
        self.set_text_color(*C_WHITE)
        self.set_x(self.l_margin + 3)
        self.cell(self.cw() - 3, 9,
                  f"Sentiment: {sent.replace('_', ' ').title()}   |   "
                  f"Score: {score}   |   Data: {fresh}")
        self.ln(12)

        summary = news.get("summary", "")
        if summary:
            self._body(summary)
            self.ln(2)

        impact = thesis.get("news_flow_impact", "")
        if impact:
            self._subsection("News Impact on Thesis")
            self._body(impact)
            self.ln(2)

        headlines = news.get("key_headlines") or []
        if headlines:
            self._subsection("Key Headlines")
            for h in headlines:
                direction = h.get("impact_direction", "neutral")
                magnitude = h.get("impact_magnitude", "")
                category  = h.get("category", "").upper()
                headline  = h.get("headline", "")
                date      = h.get("date", "")
                source    = h.get("source", "")
                try:
                    domain = urlparse(source).netloc.replace("www.", "")
                except Exception:
                    domain = source[:40]

                icon_col = C_BUY if direction == "positive" else C_SELL if direction == "negative" else C_GREY
                icon     = "+" if direction == "positive" else "-" if direction == "negative" else "~"

                self._check_page_break(23)
                card_y = self.get_y()

                self.set_fill_color(*icon_col)
                self.rect(self.l_margin, card_y, 3, 18, style="F")

                tag_x = self.l_margin + 6
                self._tag(category, C_NAVY, tag_x, card_y + 1)
                mag_col = C_BUY if direction == "positive" else C_SELL if direction == "negative" else C_GREY
                self._tag(f"{icon} {direction} ({magnitude})", mag_col, tag_x + 26, card_y + 1)

                self.set_xy(self.l_margin + 6, card_y + 7)
                self.set_font("DV", "B", 8.5)
                self.set_text_color(*C_NAVY)
                self.multi_cell(self.cw() - 6, 5, headline)

                self.set_x(self.l_margin + 6)
                self.set_font("DV", "I", 7.5)
                self.set_text_color(*C_GREY)
                self.cell(0, 4.5, f"{domain}   |   {date}", ln=1)

                self.set_x(self.l_margin + 6)
                self.set_font("DV", "", 8)
                self.set_text_color(*C_BODY)
                self.multi_cell(self.cw() - 6, 5, h.get("summary", ""))
                self.ln(2)
                self._rule()

        self.ln(2)
        sections = [
            ("Macro Factors",      news.get("macro_factors") or []),
            ("Sector Trends",      news.get("sector_trends") or []),
            ("Upcoming Catalysts", news.get("upcoming_catalysts") or []),
        ]
        for lbl, items in sections:
            if not items:
                continue
            self._check_page_break(8 + len(items) * 12)
            self._subsection(lbl)
            for item in items:
                self._bullet(item)
            self.ln(1)

        emerging = news.get("emerging_risks") or []
        if emerging:
            self._subsection("Emerging Risks")
            for item in emerging:
                self._bullet(item, color=C_ORANGE)

    def page_thesis(self, result: dict):
        self.add_page()
        self._section("4. Investment Thesis & Signal")
        thesis    = result.get("thesis") or {}
        signal    = thesis.get("investment_signal") or {}
        reasoning = signal.get("reasoning") or {}
        sig_val   = (signal.get("signal") or "HOLD").upper()
        sig_col   = SIGNAL_COLORS.get(sig_val, C_HOLD)

        self.set_fill_color(*sig_col)
        self.rect(self.l_margin, self.get_y(), self.cw(), 11, style="F")
        self.set_font("DV", "B", 14)
        self.set_text_color(*C_WHITE)
        conf = signal.get("confidence", "")
        hor  = (signal.get("time_horizon") or "").replace("_", " ").title()
        self.set_x(self.l_margin + 4)
        self.cell(0, 11, f"{sig_val}   |   Confidence: {conf}   |   {hor}")
        self.ln(14)

        def _fmt_price(p):
            if p is None or p in ("N/A", "None", ""):
                return "N/A"
            try:
                return f"{float(p):,.0f}"
            except (TypeError, ValueError):
                return str(p)

        bear = signal.get("target_price_low",  "N/A")
        base = signal.get("target_price_base", "N/A")
        bull = signal.get("target_price_high", "N/A")
        meth = signal.get("target_price_methodology", "")
        ctx  = signal.get("current_price_context", "")

        self.set_font("DV", "", 8)
        self.set_text_color(*C_GREY)
        self.cell(self.cw() / 3, 5, f"Bear: Rs. {_fmt_price(bear)}", align="C")
        self.cell(self.cw() / 3, 5, f"Base: Rs. {_fmt_price(base)}", align="C")
        self.cell(self.cw() / 3, 5, f"Bull: Rs. {_fmt_price(bull)}", align="C", ln=1)
        if ctx:
            self.set_font("DV", "I", 8)
            self.cell(0, 5, ctx, align="C", ln=1)
        if meth:
            self.set_font("DV", "I", 7.5)
            self.multi_cell(self.cw(), 5, f"Method: {meth}")
        self.ln(4)

        drivers = signal.get("conviction_drivers") or []
        if drivers:
            self._subsection("Conviction Drivers")
            for d in drivers:
                self._bullet(d)

        bull_items = reasoning.get("bullish_factors") or []
        bear_items = reasoning.get("bearish_factors") or []
        half       = self.cw() / 2 - 2
        header_y   = self.get_y()

        self.set_fill_color(*C_BUY)
        self.set_xy(self.l_margin, header_y)
        self.set_font("DV", "B", 8.5)
        self.set_text_color(*C_WHITE)
        self.cell(half, 7, "  Bullish Factors", fill=True)

        self.set_xy(self.l_margin + half + 4, header_y)
        self.set_fill_color(*C_SELL)
        self.cell(half, 7, "  Bearish Factors", fill=True)

        bull_y = bear_y = header_y + 7
        for i, item in enumerate(bull_items):
            self.set_xy(self.l_margin, bull_y)
            self.set_fill_color(*(C_LIGHT if i % 2 == 0 else C_WHITE))
            self.set_font("DV", "", 8)
            self.set_text_color(*C_BODY)
            self.multi_cell(half, 5.5, f"  + {item}", fill=True)
            bull_y = self.get_y()

        for i, item in enumerate(bear_items):
            self.set_xy(self.l_margin + half + 4, bear_y)
            self.set_fill_color(*(C_LIGHT if i % 2 == 0 else C_WHITE))
            self.set_font("DV", "", 8)
            self.set_text_color(*C_BODY)
            self.multi_cell(half, 5.5, f"  - {item}", fill=True)
            bear_y = self.get_y()

        self.set_y(max(bull_y, bear_y) + 4)

        for label, field in [
            ("Decision Logic", "decision_logic"),
            ("Tiebreaker",     "tiebreaker"),
        ]:
            val = reasoning.get(field, "")
            if val:
                self._subsection(label)
                self._body(val)

        changes = reasoning.get("what_would_change_signal") or []
        if changes:
            self._subsection("What Would Change the Signal")
            for c in changes:
                self._bullet(c)

        flags = thesis.get("red_flags") or []
        if flags:
            self._subsection("Red Flags")
            for f in flags:
                self._bullet(f, color=C_SELL)

        self.ln(3)
        third = self.cw() / 3 - 2
        cases = [
            ("Bull Case",     thesis.get("bull_case", ""),    C_BUY),
            ("Bear Case",     thesis.get("bear_case", ""),    C_SELL),
            ("Portfolio Fit", thesis.get("portfolio_fit", ""), C_TEAL),
        ]
        self._check_page_break(45)
        start_y = self.get_y()
        for ci, (lbl, txt, col) in enumerate(cases):
            cx = self.l_margin + ci * (third + 3)
            self.set_xy(cx, start_y)
            self.set_fill_color(*col)
            self.set_font("DV", "B", 8.5)
            self.set_text_color(*C_WHITE)
            self.cell(third, 7, f"  {lbl}", fill=True)
            self.set_xy(cx, start_y + 7)
            self.set_fill_color(*C_LIGHT)
            self.set_font("DV", "", 8)
            self.set_text_color(*C_BODY)
            self.multi_cell(third, 5.5, txt or "N/A", fill=True)

    def page_caveats(self, result: dict):
        self.add_page()
        self._section("5. Data Quality & Caveats")
        thesis = result.get("thesis") or {}
        news   = result.get("news_analysis") or {}
        errors = result.get("errors") or []

        self.set_font("DV", "", 8.5)
        self.set_text_color(*C_BODY)
        self.cell(self.cw() / 2, 6,
                  f"Report Date: {datetime.now().strftime('%B %d, %Y')}", ln=0)
        self.cell(self.cw() / 2, 6,
                  f"Data Freshness: {thesis.get('data_freshness', 'Unknown')}", ln=1)
        self.cell(0, 6, f"News Freshness: {news.get('data_freshness', 'Unknown')}", ln=1)
        self.ln(3)
        self._rule()

        dq_flags = thesis.get("data_quality_flags") or []
        if dq_flags:
            self._subsection("Data Quality Flags")
            for f in dq_flags:
                self._bullet(f, color=C_ORANGE)

        if errors:
            self._subsection("Pipeline Errors")
            for e in errors:
                self._bullet(e, color=C_SELL)

        self.ln(4)
        self._rule()
        self.set_font("DV", "I", 7.5)
        self.set_text_color(*C_GREY)
        self.multi_cell(self.cw(), 4.5,
            "This report is generated by an AI-powered equity research pipeline for informational "
            "purposes only. It does not constitute investment advice. Always conduct your own "
            "due diligence before making any investment decisions.",
            align="C")


# ── Public API ─────────────────────────────────────────────────────────────────

def generate_pdf(result: dict, output_path: str | None = None) -> Path:
    """
    Render a full equity research PDF for *result* (supervisor pipeline output).

    Args:
        result:      The dict returned by ``supervisor.ainvoke()``.
        output_path: Optional explicit file path. Defaults to
                     reports/<TICKER>_<TIMESTAMP>.pdf.

    Returns:
        Path to the generated PDF file.
    """
    profile = result.get("company_profile") or {}
    company = profile.get("company_name") or result.get("company_name", "Unknown")
    ticker  = result.get("ticker", "UNKNOWN")

    if output_path is None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        _OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        output_path = str(_OUTPUT_DIR / f"{ticker}_{ts}.pdf")

    pdf = ResearchPDF(company, ticker)
    pdf.page_cover(result)
    pdf.page_company_profile(result)
    pdf.page_fundamentals(result)
    pdf.page_news(result)
    pdf.page_thesis(result)
    pdf.page_caveats(result)
    pdf.output(output_path)

    print(f"  PDF saved → {output_path}")
    return Path(output_path)
