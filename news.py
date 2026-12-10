"""Step 3: news and sentiment for the crypto research bot.

Fetches recent BTC headlines from free public RSS feeds (no API key,
no account, no trading) and scores each headline with a simple
keyword lexicon — transparent and rule-based, not a black box.

Sources:
  * CoinDesk RSS — crypto-native headlines
  * Google News RSS search for "bitcoin" — broader coverage

Sentiment is a headline-level signal only. It does NOT decide to
buy or sell — scoring and buy/sell rules come in Step 4.
"""

import re
import xml.etree.ElementTree as ET

import requests

COINDESK_RSS = "https://www.coindesk.com/arc/outboundfeeds/rss/"
GOOGLE_NEWS_RSS = "https://news.google.com/rss/search?q=bitcoin&hl=en-US&gl=US&ceid=US:en"

POSITIVE_WORDS = {
    "surge", "surges", "surging", "rally", "rallies", "gain", "gains",
    "gaining", "bull", "bullish", "breakout", "record", "high", "soar",
    "soars", "soaring", "jump", "jumps", "climb", "climbs", "rise",
    "rises", "rising", "adoption", "approve", "approves", "approval",
    "inflow", "inflows", "buy", "buying", "optimism",
    "optimistic", "recovery", "recover", "rebound", "strong", "growth",
    "milestone", "launch", "partnership",
}

NEGATIVE_WORDS = {
    "crash", "crashes", "plunge", "plunges", "drop", "drops", "fall",
    "falls", "falling", "bear", "bearish", "sell-off", "selloff", "sell",
    "selling", "dump", "hack", "hacked", "fraud", "scam", "ban", "bans",
    "banned", "lawsuit", "sue", "fear", "panic", "decline", "declines",
    "slump", "slumps", "tumble", "tumbles", "loss", "losses", "weak",
    "outflow", "outflows", "liquidation", "liquidations", "crisis",
    "warning", "warns", "probe", "investigation", "low", "lows",
    "dip", "dips", "correction", "volatile", "volatility", "uncertainty",
}


def fetch_rss(url, timeout=15):
    """Return (title, link) pairs from an RSS feed, or [] on failure."""
    try:
        resp = requests.get(
            url, timeout=timeout, headers={"User-Agent": "crypto-research-bot/0.1"}
        )
        resp.raise_for_status()
        root = ET.fromstring(resp.content)
    except Exception:
        return []
    items = []
    for item in root.iter("item"):
        title = item.findtext("title")
        link = item.findtext("link")
        if title:
            items.append({"title": title.strip(), "link": (link or "").strip()})
    return items


def sentiment_score(text):
    """Score one headline: +1 per positive word, -1 per negative word."""
    words = re.findall(r"[a-z]+", text.lower())
    pos = sum(
        1
        for w in words
        if w in POSITIVE_WORDS or w.startswith("accumulat")
    )
    neg = sum(1 for w in words if w in NEGATIVE_WORDS)
    return pos - neg


def get_news_sentiment(coin="bitcoin", limit=10):
    """Return recent headlines with per-headline scores and an overall label."""
    seen = set()
    headlines = []
    for url in (COINDESK_RSS, GOOGLE_NEWS_RSS):
        for item in fetch_rss(url):
            title = item["title"]
            if title.lower() in seen:
                continue
            seen.add(title.lower())
            headlines.append(
                {"title": title, "link": item["link"], "score": sentiment_score(title)}
            )
            if len(headlines) >= limit:
                break
        if len(headlines) >= limit:
            break
    if not headlines:
        return {"coin": coin, "headlines": [], "average_score": None,
                "label": "no data", "positive": 0, "negative": 0, "neutral": 0}
    scores = [h["score"] for h in headlines]
    avg = sum(scores) / len(scores)
    if avg >= 0.5:
        label = "bullish"
    elif avg <= -0.5:
        label = "bearish"
    else:
        label = "neutral"
    return {
        "coin": coin,
        "headlines": headlines,
        "average_score": round(avg, 2),
        "label": label,
        "positive": sum(1 for s in scores if s > 0),
        "negative": sum(1 for s in scores if s < 0),
        "neutral": sum(1 for s in scores if s == 0),
    }


if __name__ == "__main__":
    info = get_news_sentiment("bitcoin", limit=10)
    print(f"BTC news sentiment: {info['label']} (avg score {info['average_score']})")
    print(f"  positive: {info['positive']}  negative: {info['negative']}  "
          f"neutral: {info['neutral']}")
    for h in info["headlines"]:
        sign = "+" if h["score"] > 0 else ""
        print(f"  [{sign}{h['score']}] {h['title']}")
