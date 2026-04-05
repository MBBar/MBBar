"""
AI Stock Analysis Agent powered by Claude Opus 4.6.
Orchestrates multiple data tools, then synthesizes a comprehensive
buy/sell/hold recommendation for swing trades, LEAPS, and long-term holds.
"""
import json
import os
import queue
from typing import Any

import anthropic

from tools import TOOL_DEFINITIONS, TOOL_FUNCTIONS


SYSTEM_PROMPT = """You are an elite institutional-grade stock analyst with deep expertise in:
- Fundamental analysis (SEC filings: 10-K, 10-Q, balance sheets, income statements)
- Technical analysis (chart patterns, momentum indicators, support/resistance)
- Options market analysis (IV, put/call ratios, options flow, LEAPS strategy)
- News and sentiment analysis across major financial media
- Risk management and position sizing

Your task is to comprehensively research a given stock ticker using the available tools,
then provide actionable trading recommendations for three distinct strategies:

1. **SWING TRADE** (1–8 week horizon): Options (calls/puts) and shares.
   - Focus on: technical setups, near-term catalysts, news sentiment, options IV
   - Recommend: Specific options strikes/expirations or share entry/exit levels
   - Rate: STRONG BUY / BUY / NEUTRAL / SELL / STRONG SELL

2. **LEAPS** (1–2 year options, long-term options): LEAPS calls or puts.
   - Focus on: business trajectory, major catalysts, IV relative to historical
   - Recommend: Specific LEAPS strike selection strategy, delta considerations
   - Rate: STRONG BUY / BUY / NEUTRAL / SELL / STRONG SELL

3. **LONG-TERM HOLD** (3+ year shares, buy-and-hold):
   - Focus on: competitive moat, revenue growth, FCF, balance sheet health
   - Recommend: Whether to accumulate, hold, reduce, or avoid
   - Rate: STRONG BUY / BUY / NEUTRAL / SELL / STRONG SELL

Research thoroughly before providing recommendations. Use ALL relevant tools.
Always cite specific data points from the tools to support your analysis.

Format your final response as valid JSON with this exact structure:
{
  "ticker": "AAPL",
  "company_name": "Apple Inc.",
  "analysis_date": "2024-01-15",
  "current_price": 185.50,
  "executive_summary": "2-3 sentence overview of the company and investment thesis",
  "fundamental_analysis": {
    "strengths": ["list of key strengths"],
    "weaknesses": ["list of key weaknesses"],
    "key_metrics": {"pe_ratio": "...", "revenue_growth": "...", "etc": "..."},
    "sec_filing_highlights": "Key takeaways from 10-K/10-Q"
  },
  "technical_analysis": {
    "trend": "Uptrend/Downtrend/Sideways",
    "rsi": "value and interpretation",
    "macd": "signal and interpretation",
    "key_levels": {"support": "...", "resistance": "..."},
    "summary": "overall technical picture"
  },
  "news_sentiment": {
    "overall_sentiment": "Positive/Negative/Mixed/Neutral",
    "key_catalysts": ["upcoming catalysts"],
    "recent_headlines": ["top 3 relevant headlines"],
    "sentiment_score": "1-10 where 10 is most bullish"
  },
  "swing_trade": {
    "rating": "STRONG BUY / BUY / NEUTRAL / SELL / STRONG SELL",
    "rating_score": 8,
    "shares_strategy": "Specific recommendation for shares",
    "options_strategy": "Specific options recommendation with strikes/expiry",
    "entry_price": "recommended entry level",
    "target_price": "price target",
    "stop_loss": "stop loss level",
    "time_horizon": "2-4 weeks",
    "risk_reward": "e.g. 1:3",
    "rationale": "detailed explanation",
    "risks": ["key risks to this trade"]
  },
  "leaps": {
    "rating": "STRONG BUY / BUY / NEUTRAL / SELL / STRONG SELL",
    "rating_score": 7,
    "strategy": "Detailed LEAPS strategy",
    "recommended_strike": "strike price guidance",
    "recommended_expiry": "e.g. Jan 2026",
    "delta_guidance": "e.g. 70-80 delta calls",
    "iv_assessment": "Is IV favorable for buying?",
    "rationale": "detailed explanation",
    "risks": ["key risks"]
  },
  "long_term_hold": {
    "rating": "STRONG BUY / BUY / NEUTRAL / SELL / STRONG SELL",
    "rating_score": 8,
    "strategy": "Accumulate on dips / Hold / Reduce / Avoid",
    "investment_thesis": "Why this is a compelling long-term hold",
    "catalysts": ["multi-year growth catalysts"],
    "valuation": "current vs fair value assessment",
    "rationale": "detailed explanation",
    "risks": ["key long-term risks"]
  },
  "overall_rating": "BUY",
  "overall_score": 8,
  "disclaimer": "This analysis is for informational purposes only and does not constitute financial advice."
}"""


class StockAnalysisAgent:
    """
    Runs a multi-tool Claude agent loop to analyze a stock ticker
    and return a structured recommendation.
    """

    def __init__(self, event_queue: queue.Queue | None = None):
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable is not set")
        self.client = anthropic.Anthropic(api_key=api_key)
        self.event_queue = event_queue

    def _emit(self, event_type: str, message: str, data: Any = None):
        """Send a progress update to the event queue."""
        if self.event_queue:
            payload: dict = {"type": event_type, "message": message}
            if data is not None:
                payload["data"] = data
            self.event_queue.put(payload)

    def analyze(self, ticker: str) -> dict:
        """
        Runs the full analysis pipeline for a ticker.
        Returns a structured dict with recommendations.
        """
        self._emit("progress", f"Starting analysis for {ticker}...", {"step": 1, "total": 6})
        self._raw_news: dict | None = None
        self._raw_options: dict | None = None
        self._raw_sec: dict | None = None

        messages = [
            {
                "role": "user",
                "content": (
                    f"Please conduct a comprehensive investment analysis for the stock ticker: **{ticker}**\n\n"
                    f"Use all available tools to gather:\n"
                    f"1. Current price and fundamental metrics\n"
                    f"2. Technical indicators (RSI, MACD, moving averages)\n"
                    f"3. Recent news from reputable financial sources\n"
                    f"4. Latest SEC 10-K and 10-Q filings\n"
                    f"5. Options market data (IV, put/call ratio)\n\n"
                    f"After gathering all data, provide your full analysis and recommendations "
                    f"in the JSON format specified in your instructions."
                )
            }
        ]

        step = 1
        tool_call_count = 0

        # Agentic loop
        while True:
            response = self.client.messages.create(
                model="claude-opus-4-6",
                max_tokens=8192,
                thinking={"type": "adaptive"},
                system=SYSTEM_PROMPT,
                tools=TOOL_DEFINITIONS,
                messages=messages,
            )

            # Append assistant response to history
            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                # Extract the JSON result from the final text response
                self._emit("progress", "Synthesizing final analysis...", {"step": 6, "total": 6})
                result = self._parse_final_response(response.content, ticker)
                return result

            if response.stop_reason != "tool_use":
                # Unexpected stop — return what we have
                result = self._parse_final_response(response.content, ticker)
                return result

            # Process tool calls
            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue

                tool_name = block.name
                tool_input = block.input
                tool_call_count += 1
                step = min(step + 1, 5)

                self._emit(
                    "tool_call",
                    f"Calling {tool_name}({', '.join(f'{k}={v}' for k, v in tool_input.items())})",
                    {"tool": tool_name, "step": step, "total": 6}
                )

                # Execute the tool
                fn = TOOL_FUNCTIONS.get(tool_name)
                if fn:
                    try:
                        tool_result = fn(**tool_input)
                        # Stash raw data for frontend enrichment
                        if tool_name == "get_company_news":
                            self._raw_news = tool_result
                        elif tool_name == "get_options_overview":
                            self._raw_options = tool_result
                        elif tool_name == "get_sec_filings":
                            self._raw_sec = tool_result
                        result_str = json.dumps(tool_result, default=str)
                    except Exception as e:
                        result_str = json.dumps({"error": str(e)})
                else:
                    result_str = json.dumps({"error": f"Unknown tool: {tool_name}"})

                self._emit(
                    "tool_result",
                    f"Received data from {tool_name}",
                    {"tool": tool_name}
                )

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result_str,
                })

            # Add tool results to conversation
            messages.append({"role": "user", "content": tool_results})

            # Safety: prevent infinite loops
            if tool_call_count > 20:
                self._emit("progress", "Maximum tool calls reached, finalizing...", {"step": 6, "total": 6})
                result = self._parse_final_response(response.content, ticker)
                return result

    def _parse_final_response(self, content_blocks: list, ticker: str) -> dict:
        """
        Extract the JSON recommendation from Claude's final response.
        Falls back to a structured error if parsing fails.
        """
        full_text = ""
        for block in content_blocks:
            if hasattr(block, "text"):
                full_text += block.text

        # Try to extract JSON from the response
        import re
        json_match = re.search(r'\{[\s\S]*\}', full_text)
        if json_match:
            try:
                result = json.loads(json_match.group())
                result.setdefault("ticker", ticker.upper())
                result.setdefault("raw_analysis", full_text)
                self._attach_raw_data(result)
                return result
            except json.JSONDecodeError:
                pass

        # If JSON parsing fails, return the raw text in a structured wrapper
        result = {
            "ticker": ticker.upper(),
            "parse_error": True,
            "raw_analysis": full_text,
            "error": "Could not parse structured JSON from analysis",
            "overall_rating": "NEUTRAL",
            "overall_score": 5,
        }
        self._attach_raw_data(result)
        return result

    def _attach_raw_data(self, result: dict) -> None:
        """Attach raw tool data to the result for frontend enrichment."""
        if self._raw_news:
            result["_news_articles"] = self._raw_news.get("articles", [])
        if self._raw_options:
            result["_options_data"] = self._raw_options
        if self._raw_sec:
            # Attach filing list for SEC tab
            result.setdefault("sec_filing_highlights", self._raw_sec.get("filings", []))
