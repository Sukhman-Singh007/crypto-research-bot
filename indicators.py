"""Step 2: trend indicators for the crypto research bot.

Fetches recent daily BTC prices from CoinGecko's free public API
(no key, no account, no trading) and computes:
  * SMA-7 and SMA-30 — short vs long trend
  * RSI-14 (Wilder's smoothing) — overbought (>70) / oversold (<30)

This is research only. It does NOT decide to buy or sell — scoring
and buy/sell rules come in Step 4.
"""

import requests

COINGECKO_CHART_URL = "https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"


def get_daily_closes(coin_id="bitcoin", days=60):
    """Return a list of daily closing prices (oldest first)."""
    params = {"vs_currency": "usd", "days": days, "interval": "daily"}
    resp = requests.get(
        COINGECKO_CHART_URL.format(coin_id=coin_id), params=params, timeout=15
    )
    resp.raise_for_status()
    return [float(price) for _, price in resp.json()["prices"]]


def sma(prices, period):
    """Simple moving average of the last `period` prices."""
    if len(prices) < period:
        raise ValueError(f"need {period} prices, got {len(prices)}")
    return sum(prices[-period:]) / period


def rsi(prices, period=14):
    """RSI (Wilder's smoothing). Returns 0-100, or None if not enough data."""
    if len(prices) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, period + 1):
        change = prices[i] - prices[i - 1]
        gains.append(max(change, 0.0))
        losses.append(max(-change, 0.0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    for i in range(period + 1, len(prices)):
        change = prices[i] - prices[i - 1]
        avg_gain = (avg_gain * (period - 1) + max(change, 0.0)) / period
        avg_loss = (avg_loss * (period - 1) + max(-change, 0.0)) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def get_indicators(coin_id="bitcoin", days=60):
    """Return price, SMA-7, SMA-30, RSI-14 and plain-language signals."""
    closes = get_daily_closes(coin_id, days)
    price = closes[-1]
    sma7 = sma(closes, 7)
    sma30 = sma(closes, 30)
    rsi14 = rsi(closes, 14)
    if rsi14 is None:
        rsi_label = "not enough data"
    elif rsi14 > 70:
        rsi_label = "overbought"
    elif rsi14 < 30:
        rsi_label = "oversold"
    else:
        rsi_label = "neutral"
    return {
        "coin": coin_id,
        "price": price,
        "sma_7": sma7,
        "sma_30": sma30,
        "trend": "uptrend" if sma7 > sma30 else "downtrend",
        "rsi_14": rsi14,
        "rsi_label": rsi_label,
        "days_used": len(closes),
    }


if __name__ == "__main__":
    info = get_indicators("bitcoin")
    print(f"BTC: ${info['price']:,.2f}  ({info['days_used']} daily closes)")
    print(f"SMA-7:  ${info['sma_7']:,.2f}")
    print(f"SMA-30: ${info['sma_30']:,.2f}  -> {info['trend']}")
    print(f"RSI-14: {info['rsi_14']:.1f}  -> {info['rsi_label']}")
