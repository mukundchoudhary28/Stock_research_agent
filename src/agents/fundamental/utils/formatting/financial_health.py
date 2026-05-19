from .utils import extract_row, calculate_trend, metric, safe_last

def build_financial_health(data):
    if not isinstance(data, dict):
        return {}

    pnl_table = data.get("profit_loss") or []
    balance_sheet_table = data.get("balance_sheet") or []
    cash_flow_table = data.get("cash_flow") or []

    equity_capital_series = extract_row(balance_sheet_table, "Equity Capital")
    reserves_series = extract_row(balance_sheet_table, "Reserves")
    borrowings_series = extract_row(balance_sheet_table, "Borrowings +")
    operating_profit_series = extract_row(pnl_table, "Operating Profit")
    interest_series = extract_row(pnl_table, "Interest")
    fcf_series = extract_row(cash_flow_table, "Free Cash Flow")

    de_series = []
    for debt, equity, reserves in zip(borrowings_series, equity_capital_series, reserves_series):
        if debt is None or equity is None or reserves is None:
            de_series.append(None)
            continue

        total_equity = (equity or 0) + (reserves or 0)
        if total_equity == 0:
            de_series.append(None)
        else:
            de_series.append(round(debt / total_equity, 2))

    interest_coverage_series = []
    for op, interest in zip(operating_profit_series, interest_series):
        if op is None or interest is None or interest == 0:
            interest_coverage_series.append(None)
        else:
            interest_coverage_series.append(round(op / interest, 2))

    return {
        "de_series": metric(de_series, "ratio", "Debt to Equity Ratio"),
        "latest_de": metric(safe_last(de_series), "ratio", "Latest Debt to Equity Ratio"),
        "de_trend": calculate_trend(de_series),

        "interest_coverage_series": metric(interest_coverage_series, "ratio", "Interest Coverage Ratio Series"),
        "latest_icr": metric(safe_last(interest_coverage_series), "ratio", "Latest Interest Coverage Ratio"),
        "icr_trend": calculate_trend(interest_coverage_series),

        "fcf_series": metric(fcf_series, "Cr", "Free Cash Flow"),
        "latest_fcf": metric(safe_last(fcf_series), "Cr", "Latest Free Cash Flow"),
        "fcf_trend": calculate_trend(fcf_series)
    }