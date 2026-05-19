from .utils import clean_number, metric, safe_last

def build_valuation(data):
    if not isinstance(data, dict):
        return {}

    metrics_raw = data.get("metrics") or {}
    peers_table = data.get("peers") or []

    pe = clean_number(metrics_raw.get("Stock P/E"))
    current_price = clean_number(metrics_raw.get("Current Price"))
    book_value = clean_number(metrics_raw.get("Book Value"))
    roce = clean_number(metrics_raw.get("ROCE"))
    roe = clean_number(metrics_raw.get("ROE"))

    pb = None
    if current_price and book_value and book_value != 0:
        pb = round(current_price / book_value, 2)

    peer_median_pe = None
    peer_median_roce = None

    # Safely get median peer (last row) only if table is valid and has rows
    if peers_table and isinstance(peers_table, list) and "_error" not in peers_table[0]:
        median_peer = peers_table[-1]
        peer_median_pe = clean_number(median_peer.get("P/E"))
        peer_median_roce = clean_number(median_peer.get("ROCE%"))

    pe_premium = None
    if pe is not None and peer_median_pe and peer_median_pe != 0:
        pe_premium = round(pe / peer_median_pe, 2)

    roce_relative = None
    if roce is not None and peer_median_roce and peer_median_roce != 0:
        roce_relative = round(roce / peer_median_roce, 2)

    return {
        "current_price": metric(current_price, "INR", "Current Stock Price"),
        "Book value": metric(book_value, "INR", "Book Value per Share"),

        "pe": metric(pe, "x", "Price to Earnings Ratio"),
        "pb": metric(pb, "x", "Price to Book Ratio"),

        "peer_median_pe": metric(peer_median_pe, "x", "Median Peer P/E Ratio"),
        "peer_median_roce": metric(peer_median_roce, "%", "Median Peer ROCE"),

        "pe_premium": pe_premium,
        "roce_relative": roce_relative,

        "high_pb_low_roe":
            pb is not None and
            roe is not None and
            pb > 3 and
            roe < 10
    }