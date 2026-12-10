"""Step 5: paper trading for the crypto research bot.

A simulated wallet that acts on the Stage 4 score/decision with
FAKE money against real market data. No real money, no exchange
account, no API keys, no orders — every "trade" is just a line
appended to paper_trades.jsonl and a state update in
paper_wallet.json, so the full record can be audited later.

Rules (from scoring.py):
  * BUY  — invest 25% of available fake cash, only when not already
           holding (one position at a time, no averaging in).
  * SELL — sell the whole position.
  * HOLD — do nothing.
  * Stop-loss — sell everything if price falls 5% below entry.
  * Take-profit — sell everything if price rises 10% above entry.
  Exits are checked before the new decision on every run, so a
  stop-loss / take-profit always wins over a fresh BUY/HOLD.

Starting wallet: $10,000 fake cash, 0 BTC.
"""

import json
import os
from datetime import datetime, timezone

from scoring import STOP_LOSS_PCT, TAKE_PROFIT_PCT, get_score

STARTING_CASH_USD = 10_000.0
BUY_FRACTION_OF_CASH = 0.25

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(BASE_DIR, "paper_wallet.json")
TRADES_FILE = os.path.join(BASE_DIR, "paper_trades.jsonl")


def new_wallet():
    """A fresh simulated wallet: $10,000 fake cash, no position."""
    return {"cash_usd": STARTING_CASH_USD, "btc": 0.0, "entry_price": None}


def load_wallet(path=STATE_FILE):
    """Load the wallet from disk, or start fresh if there is none."""
    if not os.path.exists(path):
        return new_wallet()
    with open(path, "r", encoding="utf-8") as f:
        state = json.load(f)
    return {
        "cash_usd": float(state["cash_usd"]),
        "btc": float(state["btc"]),
        "entry_price": (
            float(state["entry_price"]) if state.get("entry_price") else None
        ),
    }


def save_wallet(wallet, path=STATE_FILE):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(wallet, f, indent=2)


def log_trade(record, path=TRADES_FILE):
    """Append one trade (or decision) record as a JSON line."""
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def _record(action, price, btc_amount, usd_amount, wallet, score, decision, reason):
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "coin": "bitcoin",
        "price_usd": round(price, 2),
        "btc_amount": round(btc_amount, 8),
        "usd_amount": round(usd_amount, 2),
        "cash_after_usd": round(wallet["cash_usd"], 2),
        "btc_after": round(wallet["btc"], 8),
        "score": score,
        "decision": decision,
        "reason": reason,
    }


def check_exits(wallet, price, score, decision):
    """Sell the whole position on stop-loss / take-profit. Returns a
    trade record, or None if no exit fired (including no position)."""
    if wallet["btc"] <= 0 or wallet["entry_price"] is None:
        return None
    entry = wallet["entry_price"]
    # Thresholds rounded to cents so an exact +/-5% / +10% move fires
    # (float arithmetic alone makes 100 * 1.10 == 110.00000000000001).
    stop_price = round(entry * (1 - STOP_LOSS_PCT / 100.0), 2)
    take_price = round(entry * (1 + TAKE_PROFIT_PCT / 100.0), 2)
    if price <= stop_price:
        reason = f"stop-loss: price fell {STOP_LOSS_PCT}% below entry ${entry:,.2f}"
    elif price >= take_price:
        reason = f"take-profit: price rose {TAKE_PROFIT_PCT}% above entry ${entry:,.2f}"
    else:
        return None
    btc_amount = wallet["btc"]
    usd_amount = btc_amount * price
    wallet["cash_usd"] += usd_amount
    wallet["btc"] = 0.0
    wallet["entry_price"] = None
    return _record("SELL", price, btc_amount, usd_amount, wallet,
                   score, decision, reason)


def apply_decision(wallet, price, score, decision):
    """Act on a Stage 4 decision. Returns a trade record, or None
    when the decision means doing nothing (HOLD, SELL with no
    position, BUY while already holding)."""
    if decision == "BUY" and wallet["btc"] <= 0:
        usd_amount = wallet["cash_usd"] * BUY_FRACTION_OF_CASH
        btc_amount = usd_amount / price
        wallet["cash_usd"] -= usd_amount
        wallet["btc"] = btc_amount
        wallet["entry_price"] = price
        return _record("BUY", price, btc_amount, usd_amount, wallet,
                       score, decision,
                       f"score {score}/100, investing "
                       f"{int(BUY_FRACTION_OF_CASH * 100)}% of cash")
    if decision == "SELL" and wallet["btc"] > 0:
        btc_amount = wallet["btc"]
        usd_amount = btc_amount * price
        wallet["cash_usd"] += usd_amount
        wallet["btc"] = 0.0
        wallet["entry_price"] = None
        return _record("SELL", price, btc_amount, usd_amount, wallet,
                       score, decision, f"score {score}/100")
    return None


def wallet_value_usd(wallet, price):
    return wallet["cash_usd"] + wallet["btc"] * price


def run_once(coin_id="bitcoin"):
    """One paper-trading run: score the coin live, check exits, then
    act on the decision. Returns (result, trade_record_or_None)."""
    result = get_score(coin_id)
    price = result["price"]
    wallet = load_wallet()
    trade = check_exits(wallet, price, result["score"], result["decision"])
    if trade is None:
        trade = apply_decision(wallet, price, result["score"], result["decision"])
    save_wallet(wallet)
    if trade is not None:
        log_trade(trade)
    return result, trade, wallet


if __name__ == "__main__":
    result, trade, wallet = run_once("bitcoin")
    value = wallet_value_usd(wallet, result["price"])
    print(f"BTC: ${result['price']:,.2f}  score {result['score']}/100 "
          f"-> {result['decision']}")
    if trade is not None:
        print(f"PAPER TRADE: {trade['action']} {trade['btc_amount']} BTC "
              f"for ${trade['usd_amount']:,.2f} — {trade['reason']}")
    else:
        print("PAPER TRADE: no trade — "
              f"{'no position to sell' if result['decision'] == 'SELL' else 'holding'}")
    print(f"Wallet (fake money): ${wallet['cash_usd']:,.2f} cash + "
          f"{wallet['btc']} BTC = ${value:,.2f} total")
