from .utils import extract_row, calculate_average, metric

def build_profitability(data):
    if not isinstance(data, dict):
        return {}

    pnl_table = data.get("profit_loss") or []
    cash_flow_table = data.get("cash_flow") or []

    sales_series = extract_row(pnl_table, "Sales +")
    net_profit_series = extract_row(pnl_table, "Net Profit +")
    opm_series = extract_row(pnl_table, "OPM %")
    cfo_series = extract_row(cash_flow_table, "Cash from Operating Activity +")

    npm_series = []
    for profit, sales in zip(net_profit_series, sales_series):
        if profit is None or sales is None or sales == 0:
            npm_series.append(None)
        else:
            npm_series.append(round((profit / sales) * 100, 2))

    cfo_pat_ratio_series = []
    for cfo, pat in zip(cfo_series, net_profit_series):
        if cfo is None or pat is None or pat == 0:
            cfo_pat_ratio_series.append(None)
        else:
            cfo_pat_ratio_series.append(round(cfo / pat, 2))

    return {
        "npm_series": metric(npm_series, "%", "Net Profit Margin"),
        "avg_npm": metric(calculate_average(npm_series), "%", "Average Net Profit Margin"),

        "opm_series": metric(opm_series, "%", "Operating Profit Margin"),
        "avg_opm": metric(calculate_average(opm_series), "%", "Average Operating Profit Margin"),

        "cfo_pat_ratio_series": metric(cfo_pat_ratio_series, "ratio", "Cash Flow from Operations to Net Profit Ratio"),
        "avg_cfo_pat_ratio": metric(calculate_average(cfo_pat_ratio_series), "ratio", "Average Cash Flow from Operations to Net Profit Ratio")
    }