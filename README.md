# MBBar – AI Stock Analysis Agent

An AI-powered stock screener with a real-time dashboard. Analyzes any stock ticker using Claude Opus 4.6, live market data, SEC filings, and news sentiment to deliver actionable trading recommendations.

## Features

- **Swing Trade Analysis** – Short-term (1–8 week) options and shares recommendations with entry/target/stop levels
- **LEAPS Analysis** – 1–2 year options strategy with strike and delta guidance
- **Long-Term Hold Analysis** – 3+ year investment thesis with moat and valuation assessment
- **Live Data Sources**:
  - Stock price, fundamentals, and technicals via Yahoo Finance
  - Latest news from Reuters, Bloomberg, MarketWatch, CNBC, Seeking Alpha, WSJ
  - SEC EDGAR 10-K and 10-Q filings (official API, free)
  - Options chain data (IV, put/call ratio, open interest)
- **Technical Indicators**: RSI(14), MACD, SMA(20/50/200), Bollinger Bands, ATR(14)
- **Interactive candlestick chart** with volume (1M–5Y periods)
- **Real-time SSE streaming** progress updates during analysis

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set your Anthropic API key
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY

# 3. Run the app
python app.py

# 4. Open http://localhost:5000 in your browser
```

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `ANTHROPIC_API_KEY` | **Yes** | Get at https://console.anthropic.com |
| `NEWS_API_KEY` | No | Optional, from https://newsapi.org (100 req/day free) |
| `MBBAR_MOCK` | No | Set to `1` to use demo/mock data (no internet needed) |

## Architecture

```
app.py          Flask server with SSE streaming
agent.py        Claude Opus 4.6 multi-tool agent
tools.py        Data fetching: Yahoo Finance, SEC EDGAR, NewsAPI
mock_data.py    Realistic demo data fallback (auto-enabled if network unavailable)
templates/      HTML dashboard (single-page)
static/css/     Dark theme CSS
static/js/      Dashboard JS (Plotly charts, SSE, rendering)
```

## How It Works

1. User enters a ticker symbol
2. Flask starts an async analysis job
3. Claude agent calls 6 tools in sequence:
   - `get_stock_fundamentals` – P/E, EPS, revenue, margins, analyst ratings
   - `get_technical_indicators` – RSI, MACD, moving averages, Bollinger Bands
   - `get_company_news` – News from Yahoo Finance + NewsAPI
   - `get_sec_filings` – Latest 10-K and 10-Q from SEC EDGAR
   - `get_options_overview` – IV, put/call ratio, expiration dates
   - `get_price_history` – OHLCV data for charting
4. Claude synthesizes all data and returns structured JSON with:
   - Swing trade recommendation (rating, entry/target/stop, options strategy)
   - LEAPS recommendation (strike/expiry/delta guidance)
   - Long-term hold recommendation (thesis, catalysts, risks)
5. Dashboard renders results with interactive chart and tabbed data views

## Disclaimer

This tool is for **informational and educational purposes only**. It does not constitute financial advice. Always do your own due diligence and consult a qualified financial advisor before investing.
