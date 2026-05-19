from .utils import clean_number, extract_row, calculate_average, calculate_volatility, calculate_trend, metric, safe_last

def build_business_quality(data):
    if not isinstance(data, dict):
        return {}

    pnl_table = data.get("profit_loss") or []
    shareholding_table = data.get("shareholding") or []
    ratios = data.get("ratios") or []
    metrics_raw = data.get("metrics") or {}

    roe = clean_number(metrics_raw.get("ROE"))
    roce = clean_number(metrics_raw.get("ROCE"))
    market_cap = clean_number(metrics_raw.get("Market Cap"))

    opm_series = extract_row(pnl_table, "OPM %")
    roce_series = extract_row(ratios, "ROCE %")

    promoter_shareholding = extract_row(shareholding_table, "Promoters +")
    fii_shareholding = extract_row(shareholding_table, "FIIs +")
    dii_shareholding = extract_row(shareholding_table, "DIIs +")

    insti_latest = None
    fii_last = safe_last(fii_shareholding)
    dii_last = safe_last(dii_shareholding)
    if fii_last is not None and dii_last is not None:
        insti_latest = fii_last + dii_last
    elif fii_last is not None:
        insti_latest = fii_last
    elif dii_last is not None:
        insti_latest = dii_last

    return {
        "roe": metric(roe, "%", "Return on Equity"),
        "roce": metric(roce, "%", "Return on Capital Employed"),
        "market_cap": metric(market_cap, "Cr", "Market Capitalization"),

        "roce_series": metric(roce_series, "%", "ROCE Series"),
        "avg_roce": metric(calculate_average(roce_series), "%", "Average ROCE"),
        "roce_trend": calculate_trend(roce_series),

        "opm_series": metric(opm_series, "%", "OPM Series"),
        "avg_opm": metric(calculate_average(opm_series), "%", "Average OPM"),
        "opm_volatility": metric(calculate_volatility(opm_series), "ratio", "OPM Volatility"),

        "promoter_holding_latest": metric(safe_last(promoter_shareholding), "%", "Promoter Shareholding"),
        "promoter_holding_trend": calculate_trend(promoter_shareholding),

        "institutional_holding_latest": metric(insti_latest, "%", "Institutional Shareholding"),
    }