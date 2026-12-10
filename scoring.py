"""Step 4: scoring + buy/sell rules for the crypto research bot.

Combines the signals from Steps 1-3 into one transparent 0-100 score
and turns it into a rule-based decision. No trading happens here —
this only *decides*; Stage 5 (paper trading) will act on the decision
with fake money.

Score breakdown (100 points total):
  * Trend — 40 pts: SMA-7 vs SMA-30. Uptrend scores high, downtrend low.
  * RSI    — 30 pts: mid-range RSI (40-60) scores highest. Extremes
             (<30 oversold, >70 overbought) score low — an oversold coin
             in a downtrend is falling, not automatically a bargain,
             and an overbought coin is stretched.
  * News   — 30 pts: average headline sentiment score from Step 3,
             mapped linearly (-2 -> 0 pts, 0 -> 15 pts, +2 -> 30 pts).

Decision rules (all must be checked together — no single signal buys):
  * BUY  — score >= 65 AND trend is up AND RSI <= 70 (not overbought)
  * SELL — score <= 35 OR (trend is down AND score < 50)
  * HOLD — everything else

Risk parameters for Stage 5 (paper trading):
  * STOP_LOSS_PCT = 5% below entry price
  * TAKE_PROFIT_PCT = 10% above entry price

This is research only. A high score means the rules agree the setup
looks favourable — it is not a prediction that the price will rise,
and it is not a buy or sell call with real money.
"""

from indicators import get_indicators
from news import get_news_sentiment

BUY_THRESHOLD = 65
SELL_THRESHOLD = 35
STOP_LOSS_PCT = 5.0
TAKE_PROFIT_PCT = 10.0


def trend_points(sma_7, sma_30):
    """0-40 pts from the SMA gap, as a percentage of SMA-30."""
    if sma_30 == 0:
        return 20.0
    gap_pct = (sma_7 - sma_30) / sma_30 * 100.0
    # +2% gap -> 40 pts, -2% gap -> 0 pts, 0% gap -> 20 pts.
    points = 20.0 + gap_pct * 10.0
    return max(0.0, min(40.0, points))


def rsi_points(rsi_14):
    """0-30 pts. Mid-range RSI scores best; extremes score worst."""
    if rsi_14 is None:
        return 15.0
    if 40 <= rsi_14 <= 60:
        return 30.0
    if 30 <= rsi_14 < 40 or 60 < rsi_14 <= 70:
        return 20.0
    return 10.0


def news_points(avg_score):
    """0-30 pts from the average headline sentiment score."""
    if avg_score is None:
        return 15.0
    # avg score of -2 -> 0, 0 -> 15, +2 -> 30.
    points = 15.0 + avg_score * 7.5
    return max(0.0, min(30.0, points))


def score_coin(indicators, sentiment):
    """Return the component points, total score (0-100) and decision."""
    t_pts = trend_points(indicators["sma_7"], indicators["sma_30"])
    r_pts = rsi_points(indicators["rsi_14"])
    n_pts = news_points(sentiment["average_score"])
    total = round(t_pts + r_pts + n_pts, 1)
    trend = indicators["trend"]
    rsi_14 = indicators["rsi_14"]

    if total >= BUY_THRESHOLD and trend == "uptrend" and (rsi_14 is None or rsi_14 <= 70):
        decision = "BUY"
    elif total <= SELL_THRESHOLD or (trend == "downtrend" and total < 50):
        decision = "SELL"
    else:
        decision = "HOLD"

    return {
        "coin": indicators["coin"],
        "price": indicators["price"],
        "trend_points": round(t_pts, 1),
        "rsi_points": round(r_pts, 1),
        "news_points": round(n_pts, 1),
        "score": total,
        "trend": trend,
        "rsi_14": rsi_14,
        "news_label": sentiment["label"],
        "news_avg_score": sentiment["average_score"],
        "decision": decision,
        "stop_loss_pct": STOP_LOSS_PCT,
        "take_profit_pct": TAKE_PROFIT_PCT,
    }


def get_score(coin_id="bitcoin"):
    """Fetch live signals (Steps 2-3) and score the coin."""
    indicators = get_indicators(coin_id)
    sentiment = get_news_sentiment(coin_id, limit=10)
    return score_coin(indicators, sentiment)


if __name__ == "__main__":
    result = get_score("bitcoin")
    print(f"BTC: ${result['price']:,.2f}  score {result['score']}/100 -> {result['decision']}")
    print(f"  trend: {result['trend_points']}/40 ({result['trend']})")
    print(f"  RSI-14 {result['rsi_14']:.1f}: {result['rsi_points']}/30")
    print(f"  news {result['news_label']} (avg {result['news_avg_score']}): "
          f"{result['news_points']}/30")
    print(f"  paper-trade risk rules: stop-loss -{result['stop_loss_pct']}%, "
          f"take-profit +{result['take_profit_pct']}%")
