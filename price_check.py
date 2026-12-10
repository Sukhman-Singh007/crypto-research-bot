"""Step 1: live price check for the crypto research bot.

Fetches the live BTC price from CoinGecko's free public API.
No API key, no account, no trading — just read-only market data.
This is the foundation the research, scoring, and paper-trading
stages will build on.
"""

import requests

COINGECKO_PRICE_URL = "https://api.coingecko.com/api/v3/simple/price"


def get_price(coin_id="bitcoin"):
    """Return live price info for a coin (CoinGecko id, e.g. bitcoin)."""
    params = {
        "ids": coin_id,
        "vs_currencies": "usd",
        "include_24hr_change": "true",
        "include_24hr_vol": "true",
    }
    resp = requests.get(COINGECKO_PRICE_URL, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()[coin_id]
    return {
        "coin": coin_id,
        "price": float(data["usd"]),
        "change_24h_pct": float(data["usd_24h_change"]),
        "volume_24h_usd": float(data["usd_24h_vol"]),
    }


if __name__ == "__main__":
    info = get_price("bitcoin")
    print(f"BTC: ${info['price']:,.2f}")
    print(f"24h change: {info['change_24h_pct']:+.2f}%")
    print(f"24h volume: ${info['volume_24h_usd']:,.0f}")
