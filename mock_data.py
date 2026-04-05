"""
Mock data for demonstration when real network access is unavailable.
In production with internet access, the real tools in tools.py are used.
Mock data is realistic but for demo purposes only.
"""
from datetime import datetime, timedelta
import random
import math


# ── Mock fundamentals ─────────────────────────────────────────────────────

MOCK_FUNDAMENTALS = {
    "AAPL": {
        "ticker": "AAPL", "currency": "USD",
        "current_price": 211.45, "previous_close": 209.82, "change_percent": 0.78,
        "52_week_high": 237.23, "52_week_low": 164.08, "market_cap": "3.22T",
        "exchange": "NasdaqGS", "pe_ratio_ttm": "33.2", "forward_pe": "28.1",
        "peg_ratio": "2.84", "price_to_book": "52.3", "price_to_sales": "8.4",
        "eps_ttm": "$6.35", "eps_forward": "$7.53", "revenue_ttm": "$385.6B",
        "revenue_growth_yoy": "4.87%", "gross_margin": "46.2%",
        "operating_margin": "30.7%", "profit_margin": "26.4%",
        "return_on_equity": "160.6%", "return_on_assets": "28.3%",
        "debt_to_equity": "196.0", "current_ratio": "1.04", "quick_ratio": "0.99",
        "free_cash_flow": "$93.4B", "dividend_yield": "0.44%",
        "short_ratio": "1.3", "short_float_pct": "0.72%",
        "beta": "1.24", "shares_outstanding": "15.22B", "float_shares": "15.21B",
        "insider_ownership_pct": "0.07%", "institutional_ownership_pct": "60.3%",
        "analyst_recommendation": "buy", "analyst_mean_target": "$242.10",
        "analyst_count": 42,
    },
    "NVDA": {
        "ticker": "NVDA", "currency": "USD",
        "current_price": 875.40, "previous_close": 862.10, "change_percent": 1.54,
        "52_week_high": 974.00, "52_week_low": 462.41, "market_cap": "2.15T",
        "exchange": "NasdaqGS", "pe_ratio_ttm": "73.1", "forward_pe": "38.4",
        "peg_ratio": "1.12", "price_to_book": "38.7", "price_to_sales": "21.8",
        "eps_ttm": "$11.93", "eps_forward": "$22.79", "revenue_ttm": "$96.3B",
        "revenue_growth_yoy": "122.0%", "gross_margin": "74.6%",
        "operating_margin": "61.8%", "profit_margin": "55.0%",
        "return_on_equity": "123.8%", "return_on_assets": "51.5%",
        "debt_to_equity": "42.5", "current_ratio": "4.17", "quick_ratio": "3.86",
        "free_cash_flow": "$46.2B", "dividend_yield": "0.03%",
        "short_ratio": "1.2", "short_float_pct": "2.61%",
        "beta": "1.71", "shares_outstanding": "2.46B", "float_shares": "2.45B",
        "insider_ownership_pct": "4.13%", "institutional_ownership_pct": "65.7%",
        "analyst_recommendation": "strongBuy", "analyst_mean_target": "$1,048.00",
        "analyst_count": 55,
    },
    "TSLA": {
        "ticker": "TSLA", "currency": "USD",
        "current_price": 172.82, "previous_close": 176.50, "change_percent": -2.09,
        "52_week_high": 299.29, "52_week_low": 138.80, "market_cap": "$549.8B",
        "exchange": "NasdaqGS", "pe_ratio_ttm": "47.3", "forward_pe": "63.5",
        "peg_ratio": "3.21", "price_to_book": "8.91", "price_to_sales": "5.63",
        "eps_ttm": "$3.65", "eps_forward": "$2.72", "revenue_ttm": "$97.3B",
        "revenue_growth_yoy": "-8.5%", "gross_margin": "18.2%",
        "operating_margin": "6.4%", "profit_margin": "8.2%",
        "return_on_equity": "14.4%", "return_on_assets": "6.8%",
        "debt_to_equity": "17.7", "current_ratio": "1.84", "quick_ratio": "1.43",
        "free_cash_flow": "$(1.3)B", "dividend_yield": "N/A",
        "short_ratio": "3.3", "short_float_pct": "2.83%",
        "beta": "2.31", "shares_outstanding": "3.19B", "float_shares": "2.71B",
        "insider_ownership_pct": "12.98%", "institutional_ownership_pct": "44.7%",
        "analyst_recommendation": "hold", "analyst_mean_target": "$224.80",
        "analyst_count": 47,
    },
    "MSFT": {
        "ticker": "MSFT", "currency": "USD",
        "current_price": 415.32, "previous_close": 411.22, "change_percent": 1.00,
        "52_week_high": 468.35, "52_week_low": 344.79, "market_cap": "3.08T",
        "exchange": "NasdaqGS", "pe_ratio_ttm": "35.6", "forward_pe": "29.8",
        "peg_ratio": "2.07", "price_to_book": "12.6", "price_to_sales": "12.1",
        "eps_ttm": "$11.45", "eps_forward": "$13.93", "revenue_ttm": "$245.1B",
        "revenue_growth_yoy": "16.0%", "gross_margin": "71.2%",
        "operating_margin": "44.7%", "profit_margin": "37.3%",
        "return_on_equity": "36.1%", "return_on_assets": "18.0%",
        "debt_to_equity": "38.2", "current_ratio": "1.30", "quick_ratio": "1.25",
        "free_cash_flow": "$74.1B", "dividend_yield": "0.71%",
        "short_ratio": "2.0", "short_float_pct": "0.48%",
        "beta": "0.90", "shares_outstanding": "7.43B", "float_shares": "7.42B",
        "insider_ownership_pct": "0.00%", "institutional_ownership_pct": "72.8%",
        "analyst_recommendation": "strongBuy", "analyst_mean_target": "$503.70",
        "analyst_count": 58,
    },
}

DEFAULT_FUNDAMENTALS = {
    "ticker": "DEMO", "currency": "USD",
    "current_price": 150.00, "previous_close": 148.50, "change_percent": 1.01,
    "52_week_high": 190.00, "52_week_low": 110.00, "market_cap": "$50.0B",
    "pe_ratio_ttm": "22.5", "forward_pe": "18.2", "eps_ttm": "$6.67",
    "revenue_growth_yoy": "12.3%", "gross_margin": "45.0%",
    "operating_margin": "18.5%", "profit_margin": "14.2%",
    "return_on_equity": "18.0%", "debt_to_equity": "45.0",
    "analyst_recommendation": "buy", "analyst_mean_target": "$175.00",
    "analyst_count": 22,
}

# ── Mock price history (generates synthetic OHLCV) ────────────────────────

def _generate_price_history(ticker: str, period: str, base_price: float) -> dict:
    period_days = {"1mo": 30, "3mo": 90, "6mo": 180, "1y": 252, "2y": 504, "5y": 1260}
    days = period_days.get(period, 180)
    interval_days = 7 if period in ("2y", "5y") else (5 if period == "1y" else 1)
    n = days // interval_days

    dates, opens, highs, lows, closes, volumes = [], [], [], [], [], []
    price = base_price * 0.75  # start lower to show appreciation
    today = datetime.now()

    for i in range(n):
        dt = today - timedelta(days=(n - i) * interval_days)
        dates.append(dt.strftime("%Y-%m-%d"))
        # Random walk with slight upward drift
        change = random.gauss(0.0008, 0.018)
        price = price * (1 + change)
        daily_range = price * random.uniform(0.008, 0.025)
        o = price + random.gauss(0, daily_range * 0.3)
        c = price
        h = max(o, c) + abs(random.gauss(0, daily_range * 0.5))
        l = min(o, c) - abs(random.gauss(0, daily_range * 0.5))
        opens.append(round(o, 2))
        highs.append(round(h, 2))
        lows.append(round(l, 2))
        closes.append(round(c, 2))
        volumes.append(int(random.uniform(20_000_000, 80_000_000)))

    return {
        "ticker": ticker, "period": period,
        "dates": dates, "open": opens, "high": highs,
        "low": lows, "close": closes, "volume": volumes,
    }


# ── Mock news ─────────────────────────────────────────────────────────────

MOCK_NEWS_TEMPLATES = [
    ("{ticker} Reports Strong Q{q} Earnings, Beats EPS Estimates by 8%",
     "Reuters", "The company reported earnings per share of ${eps}, exceeding analyst expectations. Revenue came in at ${rev}, up {pct}% year-over-year."),
    ("{ticker} Unveils Next-Generation AI Product Line at Annual Conference",
     "Bloomberg", "Management outlined a roadmap for AI-integrated products, targeting a $50B market opportunity over the next five years."),
    ("Analysts Raise {ticker} Price Target to ${target} on Strong Demand",
     "MarketWatch", "Multiple Wall Street firms upgraded their price targets following stronger-than-expected forward guidance from management."),
    ("{ticker} Expands Into New Markets with Strategic Acquisition",
     "CNBC", "The company announced a $3.2B acquisition that is expected to be accretive to earnings within 12 months."),
    ("{ticker} Faces Regulatory Scrutiny Over Market Dominance",
     "Financial Times", "Antitrust regulators have opened an inquiry into the company's practices, though analysts believe any outcome is years away."),
    ("Insider Buying: {ticker} CEO Purchases $15M in Company Stock",
     "Seeking Alpha", "The purchase represents a strong vote of confidence by management at current valuation levels."),
    ("{ticker} Raises Full-Year Guidance; CFO Cites Robust Demand",
     "Wall Street Journal", "Management raised EPS guidance to ${eps}-${eps2} and revenue guidance by 5%, citing strong enterprise demand."),
    ("Short Sellers Increase Bets Against {ticker} Amid Valuation Concerns",
     "Barron's", "Short interest has risen to 4.2% of float as some hedge funds express skepticism about the company's growth premium."),
]


def _generate_news(ticker: str) -> dict:
    today = datetime.now()
    articles = []
    for i, (title_tpl, source, summary) in enumerate(MOCK_NEWS_TEMPLATES):
        dt = today - timedelta(days=i * 3)
        articles.append({
            "source": source,
            "title": title_tpl.format(
                ticker=ticker, q=random.randint(1, 4),
                eps=round(random.uniform(2, 15), 2),
                eps2=round(random.uniform(15, 20), 2),
                rev=f"{random.randint(10, 100)}B",
                pct=random.randint(5, 40),
                target=random.randint(150, 500),
            ),
            "summary": summary,
            "date": dt.strftime("%Y-%m-%d"),
            "url": "",
        })
    return {"ticker": ticker, "article_count": len(articles), "articles": articles}


# ── Mock SEC filings ──────────────────────────────────────────────────────

def _generate_sec_filings(ticker: str) -> dict:
    today = datetime.now()
    q_date = (today - timedelta(days=45)).strftime("%Y-%m-%d")
    k_date = (today - timedelta(days=120)).strftime("%Y-%m-%d")
    return {
        "ticker": ticker,
        "company_name": f"{ticker} Inc.",
        "filings": [
            {
                "form_type": "10-Q",
                "filed_date": q_date,
                "accession_number": "0001234567-24-000123",
                "filing_url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=10-Q",
                "key_highlights": (
                    f"Revenue increased {random.randint(8, 25)}% year-over-year to ${random.randint(10, 90)}B. "
                    f"Net income of ${random.randint(2, 20)}B, up {random.randint(5, 35)}% YoY. "
                    f"Operating cash flow of ${random.randint(5, 30)}B. "
                    f"The company maintained strong gross margins of {random.randint(38, 72)}%. "
                    f"Management expects continued growth driven by AI and cloud initiatives. "
                    f"Free cash flow increased to ${random.randint(3, 25)}B. "
                    f"Balance sheet remains strong with ${random.randint(10, 80)}B in cash and equivalents. "
                    f"Shareholder returns included ${random.randint(2, 15)}B in buybacks and dividends."
                ),
            },
            {
                "form_type": "10-K",
                "filed_date": k_date,
                "accession_number": "0001234567-23-000456",
                "filing_url": f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={ticker}&type=10-K",
                "key_highlights": (
                    f"Full-year revenue of ${random.randint(50, 300)}B, up {random.randint(8, 30)}% YoY. "
                    f"Annual EPS of ${round(random.uniform(3, 15), 2)}. "
                    f"Return on invested capital of {random.randint(15, 45)}%. "
                    f"Significant investments in R&D totaling ${random.randint(5, 40)}B. "
                    f"The company operates in {random.randint(40, 190)} countries. "
                    f"Key risk factors include macroeconomic uncertainty, competition, and regulatory changes. "
                    f"Long-term debt of ${random.randint(5, 60)}B with investment-grade credit rating. "
                    f"The company repurchased ${random.randint(5, 90)}B of common stock during the fiscal year."
                ),
            },
        ],
    }


# ── Mock options data ─────────────────────────────────────────────────────

def _iv_interp(iv: float) -> str:
    if iv > 40:
        return f"IV at {round(iv, 1)}% is elevated — options are expensive; consider spreads over outright buys."
    elif iv > 25:
        return f"IV at {round(iv, 1)}% is moderate — options are fairly priced."
    else:
        return f"IV at {round(iv, 1)}% is low — options are cheap; favorable for buying LEAPS."


def _generate_options(ticker: str, base_price: float) -> dict:
    today = datetime.now()
    expirations = [
        (today + timedelta(weeks=i * 2)).strftime("%Y-%m-%d")
        for i in range(1, 9)
    ]
    iv = random.uniform(18, 65)
    pcr = round(random.uniform(0.7, 1.4), 2)
    return {
        "ticker": ticker,
        "current_price": base_price,
        "expiration_dates": expirations,
        "near_term_call_iv_pct": round(iv, 1),
        "near_term_put_iv_pct": round(iv * 1.05, 1),
        "put_call_oi_ratio": pcr,
        "call_count": random.randint(80, 300),
        "put_count": random.randint(80, 300),
        "total_call_open_interest": random.randint(500_000, 3_000_000),
        "total_put_open_interest": random.randint(400_000, 2_500_000),
        "iv_interpretation": _iv_interp(iv),
    }


# ── Mock technical indicators ─────────────────────────────────────────────

def _generate_technicals(ticker: str, price: float) -> dict:
    rsi = round(random.uniform(35, 72), 1)
    macd = round(random.uniform(-3, 5), 3)
    sig = round(macd - random.uniform(-1, 1.5), 3)
    sma20 = round(price * random.uniform(0.95, 1.02), 2)
    sma50 = round(price * random.uniform(0.88, 1.00), 2)
    sma200 = round(price * random.uniform(0.75, 0.97), 2)
    bb_std = price * 0.03
    trend = (
        "Strong Uptrend (Price > 20 > 50 > 200 SMA)" if price > sma20 > sma50 > sma200
        else "Uptrend (Price > 50 > 200 SMA)" if price > sma50 > sma200
        else "Neutral"
    )
    return {
        "ticker": ticker,
        "current_price": round(price, 2),
        "rsi_14": rsi,
        "rsi_signal": (
            "Overbought (>70)" if rsi > 70
            else "Oversold (<30)" if rsi < 30
            else "Neutral (30-70)"
        ),
        "macd": macd, "macd_signal": sig,
        "macd_histogram": round(macd - sig, 3),
        "macd_trend": "Bullish" if macd > sig else "Bearish",
        "sma_20": sma20, "sma_50": sma50, "sma_200": sma200,
        "bb_upper": round(sma20 + 2 * bb_std, 2),
        "bb_middle": sma20,
        "bb_lower": round(sma20 - 2 * bb_std, 2),
        "bb_position": "Within bands (normal)",
        "atr_14": round(price * 0.018, 2),
        "trend": trend,
    }


# ── Public API ────────────────────────────────────────────────────────────

def get_mock_fundamentals(ticker: str) -> dict:
    data = MOCK_FUNDAMENTALS.get(ticker.upper(), {**DEFAULT_FUNDAMENTALS, "ticker": ticker.upper()})
    return data


def get_mock_price_history(ticker: str, period: str = "6mo") -> dict:
    fund = get_mock_fundamentals(ticker)
    base = fund.get("current_price", 150.0)
    return _generate_price_history(ticker, period, base)


def get_mock_news(ticker: str) -> dict:
    return _generate_news(ticker)


def get_mock_sec_filings(ticker: str) -> dict:
    return _generate_sec_filings(ticker)


def get_mock_options(ticker: str) -> dict:
    fund = get_mock_fundamentals(ticker)
    base = fund.get("current_price", 150.0)
    return _generate_options(ticker, base)


def get_mock_technicals(ticker: str) -> dict:
    fund = get_mock_fundamentals(ticker)
    base = fund.get("current_price", 150.0)
    return _generate_technicals(ticker, base)
