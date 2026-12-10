# Crypto Research Bot

A bot that researches a coin, scores it, and decides when to buy and sell — all by itself.

**Paper trading only.** It trades with fake money against real market data. No real money, no live exchange account, no API keys with trading permission. Real-money trading only comes after weeks of paper testing, and only if you decide to.

## How it works

1. **Research** — live price and volume, trend indicators (moving averages, RSI), and recent news/headlines.
2. **Decide** — a score built from those signals. Buy when the score says the trend is strong and the coin isn't overbought; sell when the trend flips or a stop-loss hits. It follows rules, not guesses.
3. **Trade** — paper trades logged to a file, so you can see every decision it made and why.

## Stages

- **Step 1 (done):** Live price check. `price_check.py` fetches the live BTC price from CoinGecko's free public API. No API key, no account, no trading.
- **Step 2 (done):** Indicators — RSI-14 and SMA-7/SMA-30 in `indicators.py`, tested live 2026-11-13: BTC $69,155, SMA-7 $73,421, SMA-30 $78,420 (downtrend), RSI-14 26.2 (oversold). Research only — no buy/sell decisions yet.
- **Step 3 (done):** News — recent headlines and a simple sentiment check in `news.py` (CoinDesk + Google News RSS, no key). Keyword-lexicon scoring, headline-level only. Tested live 2026-11-13: 10 headlines, avg score -0.7 (bearish), 0 positive / 7 negative / 3 neutral. Same run: BTC $68,993, RSI-14 26.0 (oversold), downtrend — price, indicators and news all agree, but this is still research only, no buy/sell decisions yet. Known limit: keyword scoring can't tell *whose* price a word refers to (e.g. "dollar rallies" in a BTC headline), so treat the label as a rough signal.
- **Step 4 (done):** Scoring + buy/sell rules in `scoring.py` — combines Steps 1–3 into a transparent 0–100 score (trend 40 pts from SMA-7 vs SMA-30, RSI 30 pts with mid-range scoring best, news 30 pts from avg headline sentiment). Rules: BUY only if score ≥ 65 AND uptrend AND RSI ≤ 70; SELL if score ≤ 35 OR downtrend with score < 50; otherwise HOLD. Paper-trade risk rules set for Step 5: stop-loss −5%, take-profit +10%. Verified with synthetic cases (uptrend 92.5 → BUY, downtrend 19.8 → SELL, flat 65.0 with downtrend → HOLD) and live 2026-11-14 ~07:00 CST: BTC $66,949, score 20.5/100 → SELL signal (downtrend, RSI-14 23.4 oversold, news bearish avg −0.6). Research only — no position exists yet and nothing trades until Step 5 paper trading.
- **Step 5 (done):** Paper trading in `paper_trading.py` — a simulated wallet ($10,000 fake cash, 0 BTC to start) that acts on the Stage 4 decision: BUY invests 25% of cash, only when not already holding; SELL sells the whole position; HOLD does nothing. Stop-loss −5% and take-profit +10% from entry are checked before each new decision and always win. Every trade is appended to `paper_trades.jsonl` and the wallet saved to `paper_wallet.json`. Verified with synthetic cases (BUY 25 BTC at $100, no second BUY while holding, stop-loss at $94 → $9,850 cash, take-profit at $110 → $10,250 cash, exact ±5%/+10% boundaries fire) and live 2026-11-14 ~11:05 CST: BTC $65,162, score 22.8/100 → SELL, no trade (no position to sell), wallet still $10,000 fake. Research only — no real money, no exchange account.
- **Step 6 (done):** Backtest in `backtest.py` — replays the Stage 4 score and Stage 5 paper-trading rules day by day over 90 days of CoinGecko daily closes, with a $10,000 fake wallet held only in memory (it never touches `paper_wallet.json` / `paper_trades.jsonl` — verified unchanged by checksum). News is scored neutral every day because no per-day historical headline feed exists in the free RSS sources, so the backtest tests the price/indicator rules only — a live run can still score differently on strong-news days. Verified with synthetic cases (BUY only when score ≥ 65 + uptrend + RSI ≤ 70, stop-loss fires at −5%, take-profit at +10%, falling market loses less than buy-and-hold) and live 2026-11-14: 62 scored days (~Sep 14–Nov 14, 2026), BTC $78,173 → $65,807. Bot: $10,000 → $9,997.48 fake (−0.03%), 4 trades (2 buys, 2 sells: one +$86 win, one −$89 loss), max drawdown 1.50%. Buy-and-hold over the same window: $8,418.11 (−15.82%). Read honestly: the rules mostly kept the bot in cash and dodged the fall, but they did not make money — a good backtest is not proof the rules will work next week. All six stages are now done; the code is ready to push once you create the repo.

## Run step 1

```bash
pip install -r requirements.txt
python3 price_check.py
python3 indicators.py
python3 news.py
```

## Honest limits

No bot can know for sure whether a coin is "good" or where the price goes next. The research makes its decisions rule-based instead of random, but it can still lose money — especially in a crash. That's why this stays paper-only until the paper record proves the rules work.

## Note

This project was built with AI assistance (Muse). The code was reviewed
and tested before publishing.
