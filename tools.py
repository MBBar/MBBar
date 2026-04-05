"""
Tool implementations for the stock analysis agent.
All data fetched from free/public APIs with no authentication required
(except NewsAPI which has a generous free tier).
"""
import json
import os
import re
import time
from datetime import datetime, timedelta
from typing import Any

import requests
from bs4 import BeautifulSoup

# Flag: if True, skip live fetches and return mock data (auto-detected)
_USE_MOCK = os.environ.get("MBBAR_MOCK", "").lower() in ("1", "true", "yes")


def _is_network_available() -> bool:
    """Quick connectivity check - cache the result."""
    global _USE_MOCK
    if _USE_MOCK:
        return False
    try:
        r = requests.get("https://query1.finance.yahoo.com", timeout=3, stream=True)
        r.close()
        return True
    except Exception:
        _USE_MOCK = True
        return False


# Check connectivity once at import time (non-blocking with short timeout)
try:
    import threading
    def _check():
        _is_network_available()
    threading.Thread(target=_check, daemon=True).start()
except Exception:
    pass

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
}

# SEC EDGAR requires a proper User-Agent with contact info
SEC_HEADERS = {
    "User-Agent": "StockAnalysisAgent contact@example.com",
    "Accept": "application/json",
}


def _get(url: str, params: dict | None = None, headers: dict | None = None,
         timeout: int = 15) -> requests.Response:
    h = {**HEADERS, **(headers or {})}
    return requests.get(url, params=params, headers=h, timeout=timeout)


# ---------------------------------------------------------------------------
# Tool 1: Stock fundamentals + price via Yahoo Finance (unofficial JSON API)
# ---------------------------------------------------------------------------

def get_stock_fundamentals(ticker: str) -> dict[str, Any]:
    """
    Fetches price, key statistics, and fundamental metrics from Yahoo Finance.
    Returns a dict with current price, market cap, P/E, EPS, revenue, etc.
    """
    if _USE_MOCK:
        from mock_data import get_mock_fundamentals
        return get_mock_fundamentals(ticker)

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
    params = {"interval": "1d", "range": "1d"}
    try:
        r = _get(url, params=params)
        r.raise_for_status()
        data = r.json()
        result = data.get("chart", {}).get("result", [{}])[0]
        meta = result.get("meta", {})

        price = meta.get("regularMarketPrice", "N/A")
        prev_close = meta.get("previousClose", "N/A")
        change_pct = (
            round(((price - prev_close) / prev_close) * 100, 2)
            if isinstance(price, (int, float)) and isinstance(prev_close, (int, float)) and prev_close
            else "N/A"
        )

        fundamentals: dict[str, Any] = {
            "ticker": ticker.upper(),
            "currency": meta.get("currency", "USD"),
            "current_price": price,
            "previous_close": prev_close,
            "change_percent": change_pct,
            "52_week_high": meta.get("fiftyTwoWeekHigh", "N/A"),
            "52_week_low": meta.get("fiftyTwoWeekLow", "N/A"),
            "market_cap": meta.get("marketCap", "N/A"),
            "exchange": meta.get("exchangeName", "N/A"),
        }
    except Exception as e:
        fundamentals = {"ticker": ticker, "error": f"Price fetch failed: {e}"}

    # Supplement with Yahoo Finance v10 quoteSummary for deeper fundamentals
    try:
        modules = (
            "defaultKeyStatistics,financialData,summaryDetail,"
            "incomeStatementHistory,balanceSheetHistory,earningsHistory"
        )
        url2 = (
            f"https://query1.finance.yahoo.com/v10/finance/quoteSummary/{ticker}"
            f"?modules={modules}"
        )
        r2 = _get(url2)
        r2.raise_for_status()
        qs = r2.json().get("quoteSummary", {}).get("result", [{}])[0]

        ks = qs.get("defaultKeyStatistics", {})
        fd = qs.get("financialData", {})
        sd = qs.get("summaryDetail", {})

        def _val(d: dict, key: str):
            v = d.get(key, {})
            return v.get("fmt") or v.get("raw", "N/A")

        fundamentals.update({
            "pe_ratio_ttm": _val(sd, "trailingPE"),
            "forward_pe": _val(sd, "forwardPE"),
            "peg_ratio": _val(ks, "pegRatio"),
            "price_to_book": _val(ks, "priceToBook"),
            "price_to_sales": _val(sd, "priceToSalesTrailing12Months"),
            "eps_ttm": _val(ks, "trailingEps"),
            "eps_forward": _val(ks, "forwardEps"),
            "revenue_ttm": _val(fd, "totalRevenue"),
            "revenue_growth_yoy": _val(fd, "revenueGrowth"),
            "gross_margin": _val(fd, "grossMargins"),
            "operating_margin": _val(fd, "operatingMargins"),
            "profit_margin": _val(fd, "profitMargins"),
            "return_on_equity": _val(fd, "returnOnEquity"),
            "return_on_assets": _val(fd, "returnOnAssets"),
            "debt_to_equity": _val(ks, "debtToEquity"),
            "current_ratio": _val(fd, "currentRatio"),
            "quick_ratio": _val(fd, "quickRatio"),
            "free_cash_flow": _val(fd, "freeCashflow"),
            "dividend_yield": _val(sd, "dividendYield"),
            "short_ratio": _val(ks, "shortRatio"),
            "short_float_pct": _val(ks, "shortPercentOfFloat"),
            "beta": _val(ks, "beta"),
            "shares_outstanding": _val(ks, "sharesOutstanding"),
            "float_shares": _val(ks, "floatShares"),
            "insider_ownership_pct": _val(ks, "heldPercentInsiders"),
            "institutional_ownership_pct": _val(ks, "heldPercentInstitutions"),
            "analyst_recommendation": fd.get("recommendationKey", "N/A"),
            "analyst_mean_target": _val(fd, "targetMeanPrice"),
            "analyst_count": fd.get("numberOfAnalystOpinions", {}).get("raw", "N/A"),
        })
    except Exception as e:
        fundamentals["fundamentals_note"] = f"Extended fundamentals partial: {e}"

    return fundamentals


# ---------------------------------------------------------------------------
# Tool 2: Historical price data for charting
# ---------------------------------------------------------------------------

def get_price_history(ticker: str, period: str = "6mo") -> dict[str, Any]:
    """
    Returns daily OHLCV data for the given period.
    period: 1mo, 3mo, 6mo, 1y, 2y, 5y
    """
    if _USE_MOCK:
        from mock_data import get_mock_price_history
        return get_mock_price_history(ticker, period)

    interval_map = {
        "1mo": "1d", "3mo": "1d", "6mo": "1d",
        "1y": "1wk", "2y": "1wk", "5y": "1mo"
    }
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
    params = {"interval": interval_map.get(period, "1d"), "range": period}
    try:
        r = _get(url, params=params)
        r.raise_for_status()
        data = r.json()
        result = data.get("chart", {}).get("result", [{}])[0]
        timestamps = result.get("timestamp", [])
        quotes = result.get("indicators", {}).get("quote", [{}])[0]

        dates = [datetime.utcfromtimestamp(t).strftime("%Y-%m-%d") for t in timestamps]
        return {
            "ticker": ticker,
            "period": period,
            "dates": dates,
            "open": quotes.get("open", []),
            "high": quotes.get("high", []),
            "low": quotes.get("low", []),
            "close": quotes.get("close", []),
            "volume": quotes.get("volume", []),
        }
    except Exception as e:
        return {"ticker": ticker, "error": str(e)}


# ---------------------------------------------------------------------------
# Tool 3: News from multiple reputable sources
# ---------------------------------------------------------------------------

def get_company_news(ticker: str, company_name: str = "") -> dict[str, Any]:
    """
    Fetches recent news from Yahoo Finance RSS and NewsAPI (if key available).
    Returns top articles with title, source, date, summary, and sentiment hint.
    """
    if _USE_MOCK:
        from mock_data import get_mock_news
        return get_mock_news(ticker)

    articles = []

    # Source 1: Yahoo Finance RSS news feed
    try:
        rss_url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"
        r = _get(rss_url, headers={"User-Agent": HEADERS["User-Agent"], "Accept": "application/xml"})
        soup = BeautifulSoup(r.text, "xml")
        for item in soup.find_all("item")[:8]:
            title = item.find("title")
            desc = item.find("description")
            pub = item.find("pubDate")
            link = item.find("link")
            if title:
                articles.append({
                    "source": "Yahoo Finance",
                    "title": title.get_text(strip=True),
                    "summary": desc.get_text(strip=True)[:300] if desc else "",
                    "date": pub.get_text(strip=True)[:16] if pub else "",
                    "url": link.get_text(strip=True) if link else "",
                })
    except Exception:
        pass

    # Source 2: Seeking Alpha news via Yahoo Finance search API
    try:
        search_query = company_name or ticker
        url = (
            "https://query1.finance.yahoo.com/v1/finance/search"
            f"?q={search_query}&quotesCount=0&newsCount=6&enableFuzzyQuery=false"
        )
        r = _get(url)
        r.raise_for_status()
        news_items = r.json().get("news", [])
        for item in news_items:
            articles.append({
                "source": item.get("publisher", "Unknown"),
                "title": item.get("title", ""),
                "summary": item.get("summary", ""),
                "date": datetime.utcfromtimestamp(
                    item.get("providerPublishTime", 0)
                ).strftime("%Y-%m-%d") if item.get("providerPublishTime") else "",
                "url": item.get("link", ""),
            })
    except Exception:
        pass

    # Source 3: NewsAPI (if key configured)
    news_api_key = os.environ.get("NEWS_API_KEY", "")
    if news_api_key:
        try:
            query = company_name or ticker
            r = _get(
                "https://newsapi.org/v2/everything",
                params={
                    "q": f'"{query}" OR "{ticker}" stock',
                    "sortBy": "publishedAt",
                    "language": "en",
                    "pageSize": 10,
                    "from": (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"),
                    "sources": (
                        "reuters,bloomberg,financial-times,the-wall-street-journal,"
                        "cnbc,marketwatch,seeking-alpha,business-insider,fortune"
                    ),
                },
                headers={**HEADERS, "X-Api-Key": news_api_key},
            )
            r.raise_for_status()
            for a in r.json().get("articles", []):
                articles.append({
                    "source": a.get("source", {}).get("name", "NewsAPI"),
                    "title": a.get("title", ""),
                    "summary": a.get("description", "") or a.get("content", "")[:300],
                    "date": (a.get("publishedAt", "") or "")[:10],
                    "url": a.get("url", ""),
                })
        except Exception:
            pass

    # Deduplicate by title
    seen_titles: set[str] = set()
    unique_articles = []
    for a in articles:
        norm = a["title"].lower()[:60]
        if norm not in seen_titles and a["title"]:
            seen_titles.add(norm)
            unique_articles.append(a)

    return {
        "ticker": ticker,
        "article_count": len(unique_articles),
        "articles": unique_articles[:15],
    }


# ---------------------------------------------------------------------------
# Tool 4: SEC EDGAR 10-K and 10-Q filings
# ---------------------------------------------------------------------------

def get_sec_filings(ticker: str) -> dict[str, Any]:
    """
    Fetches the latest 10-K and 10-Q filings from SEC EDGAR.
    Returns filing metadata plus key financial highlights from the filing.
    """
    if _USE_MOCK:
        from mock_data import get_mock_sec_filings
        return get_mock_sec_filings(ticker)

    result: dict[str, Any] = {"ticker": ticker, "filings": []}

    # Step 1: resolve ticker -> CIK
    try:
        r = _get(
            "https://efts.sec.gov/LATEST/search-index?q=%22"
            + ticker
            + "%22&dateRange=custom&startdt=2020-01-01&forms=10-K,10-Q",
            headers=SEC_HEADERS,
        )
        # Better: use the company_tickers.json lookup
        r2 = _get(
            "https://www.sec.gov/files/company_tickers.json",
            headers=SEC_HEADERS,
        )
        r2.raise_for_status()
        tickers_map = r2.json()
        cik = None
        for key, info in tickers_map.items():
            if info.get("ticker", "").upper() == ticker.upper():
                cik = str(info["cik_str"]).zfill(10)
                result["company_name"] = info.get("title", "")
                break

        if not cik:
            result["error"] = f"CIK not found for ticker {ticker}"
            return result

        result["cik"] = cik

    except Exception as e:
        result["error"] = f"CIK lookup failed: {e}"
        return result

    # Step 2: fetch recent filings
    try:
        filings_url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        r3 = _get(filings_url, headers=SEC_HEADERS)
        r3.raise_for_status()
        sub_data = r3.json()

        recent = sub_data.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        filed_dates = recent.get("filingDate", [])
        accession_nums = recent.get("accessionNumber", [])
        primary_docs = recent.get("primaryDocument", [])
        descriptions = recent.get("primaryDocDescription", [])

        # Get the most recent 10-K and 10-Q
        collected = {"10-K": None, "10-Q": None}
        for i, form in enumerate(forms):
            if form in collected and collected[form] is None:
                acc = accession_nums[i].replace("-", "")
                collected[form] = {
                    "form_type": form,
                    "filed_date": filed_dates[i],
                    "accession_number": accession_nums[i],
                    "primary_doc": primary_docs[i] if i < len(primary_docs) else "",
                    "description": descriptions[i] if i < len(descriptions) else "",
                    "filing_url": (
                        f"https://www.sec.gov/Archives/edgar/data/"
                        f"{int(cik)}/{acc}/{primary_docs[i]}"
                        if i < len(primary_docs) else ""
                    ),
                    "index_url": (
                        f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
                        f"&CIK={cik}&type={form}&dateb=&owner=include&count=5"
                    ),
                }
            if all(v is not None for v in collected.values()):
                break

        for form_type, filing in collected.items():
            if filing:
                # Attempt to fetch a brief text excerpt from the filing
                filing["key_highlights"] = _extract_filing_highlights(
                    filing, cik, form_type
                )
                result["filings"].append(filing)

    except Exception as e:
        result["error"] = f"Filings fetch failed: {e}"

    return result


def _extract_filing_highlights(filing: dict, cik: str, form_type: str) -> str:
    """
    Attempts to extract a summary of key financial data from the filing.
    Falls back to a description if the full document can't be fetched.
    """
    try:
        acc_clean = filing["accession_number"].replace("-", "")
        idx_json_url = (
            f"https://data.sec.gov/Archives/edgar/data/"
            f"{int(cik)}/{acc_clean}/index.json"
        )
        r = _get(idx_json_url, headers=SEC_HEADERS)
        r.raise_for_status()
        index_data = r.json()
        files = index_data.get("directory", {}).get("item", [])

        # Prefer the HTM/HTML filing document
        htm_file = None
        for f in files:
            name = f.get("name", "").lower()
            if name.endswith(".htm") and "exhibit" not in name and len(name) < 30:
                htm_file = f.get("name")
                break

        if not htm_file:
            return "Filing document located - see URL for full details."

        doc_url = (
            f"https://www.sec.gov/Archives/edgar/data/"
            f"{int(cik)}/{acc_clean}/{htm_file}"
        )
        r2 = _get(doc_url, headers=SEC_HEADERS, timeout=20)
        r2.raise_for_status()
        soup = BeautifulSoup(r2.text, "html.parser")

        # Extract text, focus on financial highlights
        text = soup.get_text(separator=" ", strip=True)
        # Find sections with financial keywords
        keywords = [
            "revenue", "net income", "earnings per share", "operating income",
            "total assets", "cash", "guidance", "outlook", "risk factor",
            "highlights", "results of operations"
        ]
        segments = []
        sentences = re.split(r"(?<=[.!?])\s+", text)
        for sent in sentences:
            lower = sent.lower()
            if any(kw in lower for kw in keywords) and len(sent) > 30:
                segments.append(sent.strip())
            if len(segments) >= 20:
                break

        if segments:
            return " ".join(segments[:20])[:3000]
        return text[:2000]

    except Exception as e:
        return f"Filing available at {filing.get('filing_url', 'SEC EDGAR')}. Fetch error: {e}"


# ---------------------------------------------------------------------------
# Tool 5: Options market data (implied volatility, put/call ratio)
# ---------------------------------------------------------------------------

def get_options_overview(ticker: str) -> dict[str, Any]:
    """
    Fetches options expiration dates, current IV, and put/call ratio
    from Yahoo Finance options API.
    """
    if _USE_MOCK:
        from mock_data import get_mock_options
        return get_mock_options(ticker)

    try:
        url = f"https://query1.finance.yahoo.com/v7/finance/options/{ticker}"
        r = _get(url)
        r.raise_for_status()
        data = r.json()

        opt_chain = data.get("optionChain", {}).get("result", [{}])[0]
        expirations = opt_chain.get("expirationDates", [])
        meta = opt_chain.get("quote", {})

        exp_dates = [
            datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d") for ts in expirations[:8]
        ]

        # Near-term options for IV calculation
        near_options = opt_chain.get("options", [{}])[0]
        calls = near_options.get("calls", [])
        puts = near_options.get("puts", [])

        # Compute average IV from near-the-money options
        current_price = meta.get("regularMarketPrice", 0)

        def _avg_iv(options_list: list) -> float | str:
            ivs = []
            for opt in options_list:
                strike = opt.get("strike", 0)
                iv = opt.get("impliedVolatility", 0)
                # Only use near-the-money (within 10%)
                if current_price and abs(strike - current_price) / current_price < 0.10 and iv:
                    ivs.append(iv)
            return round(sum(ivs) / len(ivs) * 100, 1) if ivs else "N/A"

        call_iv = _avg_iv(calls)
        put_iv = _avg_iv(puts)

        # Put/call open interest ratio
        total_put_oi = sum(p.get("openInterest", 0) for p in puts)
        total_call_oi = sum(c.get("openInterest", 0) for c in calls)
        pcr = (
            round(total_put_oi / total_call_oi, 2)
            if total_call_oi > 0 else "N/A"
        )

        return {
            "ticker": ticker,
            "current_price": current_price,
            "expiration_dates": exp_dates,
            "near_term_call_iv_pct": call_iv,
            "near_term_put_iv_pct": put_iv,
            "put_call_oi_ratio": pcr,
            "call_count": len(calls),
            "put_count": len(puts),
            "total_call_open_interest": total_call_oi,
            "total_put_open_interest": total_put_oi,
            "iv_interpretation": (
                "High IV (>50%): Options are expensive; consider selling premium. "
                "Low IV (<20%): Options are cheap; consider buying."
                if isinstance(call_iv, (int, float)) else ""
            )
        }
    except Exception as e:
        return {"ticker": ticker, "error": str(e)}


# ---------------------------------------------------------------------------
# Tool 6: Technical indicators
# ---------------------------------------------------------------------------

def get_technical_indicators(ticker: str) -> dict[str, Any]:
    """
    Computes key technical indicators from recent price history:
    RSI(14), MACD, SMA(20/50/200), Bollinger Bands, ATR.
    """
    if _USE_MOCK:
        from mock_data import get_mock_technicals
        return get_mock_technicals(ticker)

    try:
        # Fetch 1 year of daily data for indicator calculation
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
        params = {"interval": "1d", "range": "1y"}
        r = _get(url, params=params)
        r.raise_for_status()
        data = r.json()
        result = data.get("chart", {}).get("result", [{}])[0]
        quotes = result.get("indicators", {}).get("quote", [{}])[0]

        closes = [c for c in quotes.get("close", []) if c is not None]
        highs = [h for h in quotes.get("high", []) if h is not None]
        lows = [lo for lo in quotes.get("low", []) if lo is not None]

        if len(closes) < 30:
            return {"ticker": ticker, "error": "Insufficient data for indicators"}

        import numpy as np

        closes_arr = np.array(closes)

        # RSI(14)
        delta = np.diff(closes_arr)
        gain = np.where(delta > 0, delta, 0)
        loss = np.where(delta < 0, -delta, 0)
        avg_gain = np.mean(gain[-14:])
        avg_loss = np.mean(loss[-14:])
        rs = avg_gain / avg_loss if avg_loss != 0 else 100
        rsi = round(100 - (100 / (1 + rs)), 2)

        # SMAs
        sma_20 = round(float(np.mean(closes_arr[-20:])), 2) if len(closes_arr) >= 20 else None
        sma_50 = round(float(np.mean(closes_arr[-50:])), 2) if len(closes_arr) >= 50 else None
        sma_200 = round(float(np.mean(closes_arr[-200:])), 2) if len(closes_arr) >= 200 else None

        # MACD (12, 26, 9)
        def ema(arr: np.ndarray, period: int) -> np.ndarray:
            k = 2 / (period + 1)
            ema_arr = np.zeros(len(arr))
            ema_arr[0] = arr[0]
            for i in range(1, len(arr)):
                ema_arr[i] = arr[i] * k + ema_arr[i - 1] * (1 - k)
            return ema_arr

        ema12 = ema(closes_arr, 12)
        ema26 = ema(closes_arr, 26)
        macd_line = ema12 - ema26
        signal_line = ema(macd_line, 9)
        macd_hist = macd_line - signal_line

        # Bollinger Bands (20, 2)
        bb_mid = sma_20
        bb_std = float(np.std(closes_arr[-20:]))
        bb_upper = round(bb_mid + 2 * bb_std, 2) if bb_mid else None
        bb_lower = round(bb_mid - 2 * bb_std, 2) if bb_mid else None

        # ATR(14)
        if len(highs) >= 14 and len(lows) >= 14:
            tr_values = []
            for i in range(1, 15):
                tr = max(
                    highs[-i] - lows[-i],
                    abs(highs[-i] - closes[-i - 1]),
                    abs(lows[-i] - closes[-i - 1]),
                )
                tr_values.append(tr)
            atr = round(float(np.mean(tr_values)), 2)
        else:
            atr = None

        current_price = float(closes_arr[-1])

        # Trend analysis
        trend = "Neutral"
        if sma_20 and sma_50 and sma_200:
            if current_price > sma_20 > sma_50 > sma_200:
                trend = "Strong Uptrend (Price > 20 > 50 > 200 SMA)"
            elif current_price > sma_50 > sma_200:
                trend = "Uptrend (Price > 50 > 200 SMA)"
            elif current_price < sma_20 < sma_50 < sma_200:
                trend = "Strong Downtrend (Price < 20 < 50 < 200 SMA)"
            elif current_price < sma_50 < sma_200:
                trend = "Downtrend (Price < 50 < 200 SMA)"

        return {
            "ticker": ticker,
            "current_price": round(current_price, 2),
            "rsi_14": rsi,
            "rsi_signal": (
                "Overbought (>70)" if rsi > 70 else
                "Oversold (<30)" if rsi < 30 else
                "Neutral (30-70)"
            ),
            "macd": round(float(macd_line[-1]), 4),
            "macd_signal": round(float(signal_line[-1]), 4),
            "macd_histogram": round(float(macd_hist[-1]), 4),
            "macd_trend": "Bullish" if macd_hist[-1] > 0 else "Bearish",
            "sma_20": sma_20,
            "sma_50": sma_50,
            "sma_200": sma_200,
            "bb_upper": bb_upper,
            "bb_middle": bb_mid,
            "bb_lower": bb_lower,
            "bb_position": (
                "Above upper band (overbought)" if current_price > (bb_upper or 0) else
                "Below lower band (oversold)" if current_price < (bb_lower or 0) else
                "Within bands (normal)"
            ),
            "atr_14": atr,
            "trend": trend,
        }
    except Exception as e:
        return {"ticker": ticker, "error": str(e)}


# ---------------------------------------------------------------------------
# Tool registry for the Claude agent
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS = [
    {
        "name": "get_stock_fundamentals",
        "description": (
            "Fetches current stock price, market cap, P/E ratio, EPS, revenue, "
            "margins, debt metrics, analyst ratings, short interest, and other key "
            "fundamental metrics for the given ticker from Yahoo Finance."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticker": {
                    "type": "string",
                    "description": "The stock ticker symbol (e.g. AAPL, MSFT, TSLA)"
                }
            },
            "required": ["ticker"]
        }
    },
    {
        "name": "get_price_history",
        "description": (
            "Retrieves historical daily OHLCV (open/high/low/close/volume) price data "
            "for charting and trend analysis."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticker": {"type": "string"},
                "period": {
                    "type": "string",
                    "enum": ["1mo", "3mo", "6mo", "1y", "2y", "5y"],
                    "description": "Time period for history"
                }
            },
            "required": ["ticker"]
        }
    },
    {
        "name": "get_company_news",
        "description": (
            "Fetches the latest 10-15 news articles about the company from Yahoo Finance, "
            "Reuters, Bloomberg, MarketWatch, and other reputable financial news sources. "
            "Use this to assess news sentiment and identify upcoming catalysts."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticker": {"type": "string"},
                "company_name": {
                    "type": "string",
                    "description": "Full company name to improve news search (optional)"
                }
            },
            "required": ["ticker"]
        }
    },
    {
        "name": "get_sec_filings",
        "description": (
            "Retrieves the most recent 10-K (annual report) and 10-Q (quarterly report) "
            "from SEC EDGAR. Returns filing dates, key financial highlights, risk factors, "
            "and management discussion. Essential for fundamental analysis."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticker": {"type": "string"}
            },
            "required": ["ticker"]
        }
    },
    {
        "name": "get_options_overview",
        "description": (
            "Fetches options market data including implied volatility (IV), put/call ratio, "
            "open interest, and upcoming expiration dates. Critical for options strategy "
            "recommendations (swing trade options, LEAPS)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticker": {"type": "string"}
            },
            "required": ["ticker"]
        }
    },
    {
        "name": "get_technical_indicators",
        "description": (
            "Computes RSI(14), MACD, SMA(20/50/200), Bollinger Bands, and ATR from "
            "recent price data. Use for swing trade entry/exit timing and trend assessment."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ticker": {"type": "string"}
            },
            "required": ["ticker"]
        }
    },
]

TOOL_FUNCTIONS = {
    "get_stock_fundamentals": get_stock_fundamentals,
    "get_price_history": get_price_history,
    "get_company_news": get_company_news,
    "get_sec_filings": get_sec_filings,
    "get_options_overview": get_options_overview,
    "get_technical_indicators": get_technical_indicators,
}
