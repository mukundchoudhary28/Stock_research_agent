from .utils import extract_row, calculate_volatility, calculate_trend, calculate_cagr, metric


def build_growth(data):

    pnl_table = data["profit_loss"]

    sales_series = extract_row(pnl_table, "Sales +")
    net_profit_series = extract_row(pnl_table, "Net Profit +")

    return {

        "sales_series": metric(sales_series, "Cr", "Sales"),
        "net_profit_series": metric(net_profit_series, "Cr", "Net Profit"),

        "sales_cagr_3y":
            metric(calculate_cagr(sales_series, 3), "%", "Sales CAGR 3Y"),

        "sales_cagr_5y":
            metric(calculate_cagr(sales_series, 5), "%", "Sales CAGR 5Y"),

        "sales_cagr_10y":
            metric(calculate_cagr(sales_series, 10), "%", "Sales CAGR 10Y"),

        "profit_cagr_3y":
            metric(calculate_cagr(net_profit_series, 3), "%", "Profit CAGR 3Y"),

        "profit_cagr_5y":
            metric(calculate_cagr(net_profit_series, 5), "%", "Profit CAGR 5Y"),

        "profit_cagr_10y":
            metric(calculate_cagr(net_profit_series, 10), "%", "Profit CAGR 10Y"),

        "sales_volatility":
            metric(calculate_volatility(sales_series), "ratio", "Sales Volatility"),

        "profit_volatility":
            metric(calculate_volatility(net_profit_series), "ratio", "Profit Volatility"),

        "sales_trend":
            calculate_trend(sales_series),

        "profit_trend":
            calculate_trend(net_profit_series)
    }