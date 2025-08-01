import re
import pandas as pd
import pdfplumber
import yfinance as yf
from datetime import datetime


# ======================
# UNIVERSAL REGEX PARSER
# ======================
def parse_pdf_statement(pdf_file) -> pd.DataFrame:
    """
    Extracts transactions from raw PDF text using regex.
    Returns DataFrame with columns: date, ticker, quantity, price, action, value.
    """

    text = ""
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text += page.extract_text() + "\n"

    if not text.strip():
        raise ValueError("Could not extract any text from PDF.")

    # Debug: print the text for inspection if parsing fails
    print("DEBUG RAW TEXT:\n", text[:2000])

    # Regex pattern for transaction lines:
    pattern = re.compile(
        r"(?P<date>\d{1,2}/\d{1,2}/\d{4})\s+"  # Date MM/DD/YYYY
        r"(?P<ticker>[A-Z]{1,5})\s+"  # Ticker
        r"(?P<action>BUY|SELL)\s+"  # Action
        r"(?P<quantity>\d+(?:\.\d+)?)\s+"  # Quantity
        r"(?P<price>\d+(?:\.\d+)?)\s+"  # Price
        r"(?P<value>-?\d+(?:,\d{3})*(?:\.\d+)?)"  # Value (with commas allowed)
    )

    matches = pattern.finditer(text)
    data = []
    for match in matches:
        data.append(match.groupdict())

    if not data:
        raise ValueError("No valid transactions parsed from PDF.")

    df = pd.DataFrame(data)
    # Clean numeric fields
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["value"] = df["value"].str.replace(",", "").astype(float)
    df["action"] = df["action"].str.upper()
    return df.dropna()


# ======================
# METRICS
# ======================
def compute_quant_metrics(df: pd.DataFrame) -> dict:
    df = df.sort_values("date")
    df["cash_flow"] = df.apply(
        lambda r: -r["value"] if r["action"] == "BUY" else r["value"], axis=1
    )
    nav = df["cash_flow"].cumsum() * -1
    returns = nav.pct_change().dropna()
    total_return = nav.iloc[-1] / nav.iloc[0] - 1
    volatility = returns.std() * (252**0.5)
    sharpe = (returns.mean() / returns.std()) * (252**0.5)
    drawdown = (nav / nav.cummax() - 1).min()

    return {
        "as_of": df["date"].iloc[-1].strftime("%Y-%m-%d"),
        "total_value": nav.iloc[-1],
        "return_since_inception": total_return,
        "volatility": volatility,
        "sharpe_ratio": sharpe,
        "max_drawdown": drawdown,
    }


def compute_position_metrics(df: pd.DataFrame) -> pd.DataFrame:
    positions = []
    for ticker, group in df.groupby("ticker"):
        g = group.sort_values("date")
        buys = g[g["action"] == "BUY"]
        sells = g[g["action"] == "SELL"]

        total_qty = buys["quantity"].sum()
        total_cost = (buys["quantity"] * buys["price"]).sum()
        avg_cost = total_cost / total_qty if total_qty else 0
        last_price = g["price"].iloc[-1]
        unrealized = total_qty * (last_price - avg_cost)
        realized = (sells["quantity"] * (sells["price"] - avg_cost)).sum()
        days_held = (g["date"].iloc[-1] - g["date"].iloc[0]).days

        positions.append(
            {
                "ticker": ticker,
                "total_quantity": total_qty,
                "avg_cost_basis": round(avg_cost, 2),
                "last_price": last_price,
                "unrealized_pl": round(unrealized, 2),
                "realized_pl": round(realized, 2),
                "days_held": days_held,
            }
        )

    return pd.DataFrame(positions)


def get_sp500_metrics(start_date, end_date):
    sp500 = yf.download("^GSPC", start=start_date, end=end_date)
    sp500["Return"] = sp500["Adj Close"].pct_change()
    total_return = (sp500["Adj Close"].iloc[-1] / sp500["Adj Close"].iloc[0]) - 1
    volatility = sp500["Return"].std() * (252**0.5)
    sharpe = (sp500["Return"].mean() / sp500["Return"].std()) * (252**0.5)
    return {"return": total_return, "volatility": volatility, "sharpe_ratio": sharpe}
