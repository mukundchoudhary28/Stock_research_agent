import numpy as np
from statistics import mean, stdev

def clean_number(x):
    """
    Converts:
    '12,340' -> 12340.0
    '15.2%' -> 15.2
    '—' -> None
    """

    if x is None:
        return None

    x = str(x).strip()

    if x in ["", "-", "—", "NA", "N/A"]:
        return None

    try:
        x = x.replace(",", "").replace("%", "")
        return float(x)

    except:
        return None


def extract_row(table, label):
    """
    Extracts a row from Screener tables.
    """

    if not table or not isinstance(table, list):
        return []

    row = next((x for x in table if x.get("col_0") == label), None)

    if row is None:
        return []

    values = list(row.values())[1:]

    return [clean_number(v) for v in values]


def safe_last(series):
    """Safely get last element; returns None if empty."""
    if not series:
        return None
    return series[-1]


def calculate_cagr(series, years):

    cleaned = [x for x in series if x is not None]

    if len(cleaned) < years + 1:
        return None

    start = cleaned[-(years + 1)]
    end = cleaned[-1]

    if start is None or end is None or start <= 0 or end <= 0:
        return None

    cagr = ((end / start) ** (1 / years) - 1) * 100

    return round(cagr, 2)


def calculate_average(series):

    cleaned = [x for x in series if x is not None]

    if not cleaned:
        return None

    return round(mean(cleaned), 2)


def calculate_volatility(series):
    """
    Coefficient of variation.
    Lower = more stable.
    """

    cleaned = [x for x in series if x is not None]

    if len(cleaned) < 2:
        return None

    avg = mean(cleaned)

    if avg == 0:
        return None

    return round(stdev(cleaned) / avg, 4)


def calculate_trend(series):
    """
    Trend detector using linear regression.
    """

    cleaned = [x for x in series if x is not None]

    if len(cleaned) < 3:
        return {
            "direction": "unknown",
            "slope": None,
            "r2": None
        }

    y = np.array(cleaned)
    x = np.arange(len(y))

    slope, intercept = np.polyfit(x, y, 1)

    y_pred = slope * x + intercept

    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)

    r2 = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0

    if abs(slope) < 1e-6:
        direction = "stable"

    elif slope > 0:
        if r2 > 0.7:
            direction = "strong increasing"
        else:
            direction = "volatile increasing"

    else:
        if r2 > 0.7:
            direction = "strong decreasing"
        else:
            direction = "volatile decreasing"

    return {
        "direction": direction,
        "slope": round(float(slope), 4),
        "r2": round(float(r2), 4)
    }


def metric(value, unit, description=None):

    return {
        "value": value,
        "unit": unit,
        "description": description
    }