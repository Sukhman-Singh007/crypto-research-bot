"""Step 6: backtest on historical data for the crypto research bot.

Replays the Stage 4 scoring rules and the Stage 5 paper-trading
rules day by day over past BTC prices, with FAKE money only.

What it reuses, exactly as built:
  * scoring.score_coin — same 0-100 score, same BUY/SELL/HOLD rules
    (BUY >= 65 + uptrend + RSI <= 70; SELL <= 35 or downtrend < 50)
  * paper trading rules — BUY invests 25% of fake cash, only when not
    holding; SELL sells the whole position; stop-loss -5% and
    take-profit +10% from entry, checked before each new decision.

What it does NOT do:
  * It does NOT touch paper_wallet.json or paper_trades.jsonl — the
    backtest wallet lives only in memory, so the live paper-trading
    record is untouched.
  * It does NOT use historical news. There is no per-day historical
    headline feed in the free RSS sources from Step 3, so news is
    scored neutral (15/30 pts, average sentiment 0) on every backtest
    day. That is an honest limit: the backtest tests the price /
    indicator part of the rules, not the news part. A live run can
    still score differently on a day when real news is strongly
    positive or negative.
  * No lookahead: each day's decision uses only closes up to and
    including that day, and the trade is executed at that day's close.

Output: starting vs ending fake value, return %, buy-and-hold
comparison over the same window, trade count, win/loss count and
max drawdown. This is research only — a good backtest does not prove
the rules will work next week, and a bad one does not prove they
never will.
"""

from indicators import get_daily_closes, rsi, sma
from scoring import score_coin

STARTING_CASH_USD = 10_000.0
BUY_FRACTION_OF_CASH = 0.25
STOP_LOSS_PCT = 5.0
TAKE_PROFIT_PCT = 10.0
# First day we can score: need 30 closes for SMA-30 (RSI-14 needs 15).
MIN_HISTORY_DAYS = 30


def backtest(closes, starting_cash=STARTING_CASH_USD):
    """Replay the rules over `closes` (oldest first). Returns a summary."""
    if len(closes) < MIN_HISTORY_DAYS + 1:
        raise ValueError(
            f"need at least {MIN_HISTORY_DAYS + 1} closes, got {len(closes)}"
        )
    cash = starting_cash
    btc = 0.0
    entry_price = None
    trades = []
    peak_value = starting_cash
    max_drawdown_pct = 0.0

    for i in range(MIN_HISTORY_DAYS - 1, len(closes)):
        window = closes[: i + 1]
        price = closes[i]
        indicators = {
            "coin": "bitcoin",
            "price": price,
            "sma_7": sma(window, 7),
            "sma_30": sma(window, 30),
            "trend": "uptrend" if sma(window, 7) > sma(window, 30) else "downtrend",
            "rsi_14": rsi(window, 14),
        }
        # Neutral news (see module docstring): no historical headlines.
        sentiment = {"average_score": 0.0, "label": "neutral (no historical news)"}
        result = score_coin(indicators, sentiment)
        decision = result["decision"]

        # Exits first, exactly as in Stage 5: stop-loss / take-profit
        # always win over a fresh decision.
        if btc > 0 and entry_price is not None:
            stop_price = round(entry_price * (1 - STOP_LOSS_PCT / 100.0), 2)
            take_price = round(entry_price * (1 + TAKE_PROFIT_PCT / 100.0), 2)
            if price <= stop_price:
                reason = "stop-loss"
            elif price >= take_price:
                reason = "take-profit"
            else:
                reason = None
            if reason is not None:
                usd_amount = btc * price
                trades.append(
                    {
                        "day": i,
                        "action": "SELL",
                        "price": price,
                        "btc": btc,
                        "usd": usd_amount,
                        "reason": reason,
                        "score": result["score"],
                    }
                )
                cash += usd_amount
                btc = 0.0
                entry_price = None
                decision = None  # exit already acted; no second trade today

        if decision == "BUY" and btc <= 0:
            usd_amount = cash * BUY_FRACTION_OF_CASH
            btc_amount = usd_amount / price
            trades.append(
                {
                    "day": i,
                    "action": "BUY",
                    "price": price,
                    "btc": btc_amount,
                    "usd": usd_amount,
                    "reason": f"score {result['score']}/100",
                    "score": result["score"],
                }
            )
            cash -= usd_amount
            btc = btc_amount
            entry_price = price
        elif decision == "SELL" and btc > 0:
            usd_amount = btc * price
            trades.append(
                {
                    "day": i,
                    "action": "SELL",
                    "price": price,
                    "btc": btc,
                    "usd": usd_amount,
                    "reason": f"score {result['score']}/100",
                    "score": result["score"],
                }
            )
            cash += usd_amount
            btc = 0.0
            entry_price = None

        value = cash + btc * price
        peak_value = max(peak_value, value)
        drawdown = (peak_value - value) / peak_value * 100.0 if peak_value else 0.0
        max_drawdown_pct = max(max_drawdown_pct, drawdown)

    end_price = closes[-1]
    end_value = cash + btc * end_price
    start_price = closes[MIN_HISTORY_DAYS - 1]
    buy_and_hold = starting_cash / start_price * end_price
    sells = [t for t in trades if t["action"] == "SELL"]
    # A sell is a win if it sold above the entry of the position it closed.
    # Track entries in order: each BUY opens a position, the next SELL closes it.
    wins = 0
    losses = 0
    open_entry = None
    for t in trades:
        if t["action"] == "BUY":
            open_entry = t["price"]
        elif t["action"] == "SELL" and open_entry is not None:
            if t["price"] > open_entry:
                wins += 1
            elif t["price"] < open_entry:
                losses += 1
            open_entry = None

    return {
        "days": len(closes) - (MIN_HISTORY_DAYS - 1),
        "start_price": start_price,
        "end_price": end_price,
        "starting_cash": starting_cash,
        "ending_value": round(end_value, 2),
        "return_pct": round((end_value - starting_cash) / starting_cash * 100.0, 2),
        "buy_and_hold_value": round(buy_and_hold, 2),
        "buy_and_hold_return_pct": round(
            (buy_and_hold - starting_cash) / starting_cash * 100.0, 2
        ),
        "trades": len(trades),
        "buys": sum(1 for t in trades if t["action"] == "BUY"),
        "sells": len(sells),
        "winning_sells": wins,
        "losing_sells": losses,
        "max_drawdown_pct": round(max_drawdown_pct, 2),
        "holding_btc_at_end": round(btc, 8),
        "cash_at_end": round(cash, 2),
        "trade_log": trades,
    }


if __name__ == "__main__":
    closes = get_daily_closes("bitcoin", days=90)
    result = backtest(closes)
    print(f"Backtest: {result['days']} scored days "
          f"(BTC ${result['start_price']:,.2f} -> ${result['end_price']:,.2f})")
    print(f"  bot: ${result['starting_cash']:,.0f} fake -> "
          f"${result['ending_value']:,.2f} fake "
          f"({result['return_pct']:+.2f}%)")
    print(f"  buy-and-hold same window: ${result['buy_and_hold_value']:,.2f} "
          f"({result['buy_and_hold_return_pct']:+.2f}%)")
    print(f"  trades: {result['trades']} "
          f"({result['buys']} buys, {result['sells']} sells; "
          f"{result['winning_sells']} winning sells, "
          f"{result['losing_sells']} losing sells)")
    print(f"  max drawdown: {result['max_drawdown_pct']:.2f}%")
    if result["holding_btc_at_end"]:
        print(f"  still holding {result['holding_btc_at_end']} BTC "
              f"(${result['cash_at_end']:,.2f} cash left)")
    print("  note: news scored neutral every day — no historical headlines "
          "available, so this tests price/indicators only.")
