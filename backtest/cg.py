"""CoinGecko API client — two tiers, one interface.

Tier 1 "legacy-public" (no key): https://api.coingecko.com/api/v3
  Token-level price/volume history (/coins/{id}/market_chart, /search).
  Used for keyless demo runs.

Tier 2 "pro" (key required): https://pro-api.coingecko.com/api/v3
  Auth header: x-cg-pro-api-key. Onchain pool data for Solana, including
  pools/tokens that have since died — the raw material for
  survivorship-bias-free backtesting.

The API key is read from the COINGECKO_API_KEY environment variable or a
local .env file (gitignored). It is never committed and never printed.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

LEGACY_BASE = "https://api.coingecko.com/api/v3"
PRO_BASE = "https://pro-api.coingecko.com/api/v3"
NETWORK = "solana"  # network id for every /onchain/networks/{network}/... path


class CGError(RuntimeError):
    pass


def _load_env_file(path: str = ".env") -> dict:
    """Minimal KEY=*** reader. Values are never logged."""
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return out


def _request(url: str, headers: dict | None = None, retries: int = 4, timeout: int = 30):
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "longtail-backtester/0.1 (Long Tail hackathon entry)",
                "Accept": "application/json",
                **(headers or {}),
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            snippet = ""
            try:
                snippet = e.read()[:300].decode(errors="replace")
            except Exception:
                pass
            if e.code == 429:
                last = CGError(f"rate limited (429): {snippet}")
                time.sleep(min(60, 5 * 2**attempt))
                continue
            if e.code >= 500:
                last = CGError(f"server error {e.code}: {snippet}")
                time.sleep(2**attempt)
                continue
            raise CGError(f"HTTP {e.code} for {url}: {snippet}")
        except Exception as e:  # network hiccups, DNS, timeouts
            last = e
            time.sleep(2**attempt)
    raise CGError(f"request failed after {retries} attempts: {last}")


class Client:
    def __init__(self, api_key: str | None = None):
        self.api_key = (
            api_key
            or os.environ.get("COINGECKO_API_KEY")
            or _load_env_file().get("COINGECKO_API_KEY")
        )
        self.tier = "pro" if self.api_key else "legacy-public"

    # ---------- internals ----------

    def _pro(self, path: str, params: dict | None = None):
        if not self.api_key:
            raise CGError(
                "this endpoint requires COINGECKO_API_KEY (Pro/Analyst plan). "
                "Keyless runs are limited to the legacy token-level tier."
            )
        url = PRO_BASE + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        return _request(url, headers={"x-cg-pro-api-key": self.api_key})

    # ---------- legacy public tier (no key) ----------

    def market_chart(self, coin_id: str, vs: str = "usd", days: int = 90, interval: str | None = None):
        params = {"vs_currency": vs, "days": days}
        if interval:
            params["interval"] = interval
        return _request(f"{LEGACY_BASE}/coins/{coin_id}/market_chart?" + urllib.parse.urlencode(params))

    def search(self, query: str):
        return _request(f"{LEGACY_BASE}/search?" + urllib.parse.urlencode({"query": query}))

    def coin(self, coin_id: str):
        return _request(
            f"{LEGACY_BASE}/coins/{coin_id}?"
            + urllib.parse.urlencode(
                {
                    "localization": "false",
                    "tickers": "false",
                    "market_data": "true",
                    "community_data": "false",
                    "developer_data": "false",
                    "sparkline": "false",
                }
            )
        )

    # ---------- pro onchain tier (key required) ----------

    def token_price(self, mint: str, include_change: bool = True, network: str = NETWORK):
        params = {"include_24hr_price_change": "true"} if include_change else None
        return self._pro(f"/onchain/simple/networks/{network}/token_price/{mint}", params)

    def token_pools(self, mint: str, network: str = NETWORK, params: dict | None = None):
        """Top pools for a token contract — includes pools that later died."""
        return self._pro(f"/onchain/networks/{network}/tokens/{mint}/pools", params)

    def pool(self, pool_address: str, network: str = NETWORK):
        return self._pro(f"/onchain/networks/{network}/pools/{pool_address}")

    def pool_ohlcv(self, pool_address: str, timeframe: str = "daily", network: str = NETWORK, params: dict | None = None):
        return self._pro(f"/onchain/networks/{network}/pools/{pool_address}/ohlcv/{timeframe}", params)

    def token_ohlcv(self, mint: str, timeframe: str = "daily", network: str = NETWORK, params: dict | None = None):
        """Analyst+ : token-level OHLCV across pools."""
        return self._pro(f"/onchain/networks/{network}/tokens/{mint}/ohlcv/{timeframe}", params)

    def pool_trades(self, pool_address: str, network: str = NETWORK, params: dict | None = None):
        return self._pro(f"/onchain/networks/{network}/pools/{pool_address}/trades", params)

    def new_pools(self, network: str = NETWORK, params: dict | None = None):
        return self._pro(f"/onchain/networks/{network}/new_pools", params)

    def trending_pools(self, network: str = NETWORK, params: dict | None = None):
        return self._pro(f"/onchain/networks/{network}/trending_pools", params)

    def pools_megafilter(self, network: str = NETWORK, params: dict | None = None):
        """Analyst+ : filter pools across networks (volume/market-cap/age filters)."""
        return self._pro("/onchain/pools/megafilter", {"network_id": network, **(params or {})})

    def wallet_trades(self, address: str, network: str = NETWORK, params: dict | None = None):
        """Analyst+ : trades of a wallet on a network."""
        return self._pro(f"/onchain/networks/{network}/wallets/{address}/trades", params)

    def wallet_pnl(self, address: str):
        """Analyst+ : PnL of a wallet across networks."""
        return self._pro(f"/onchain/wallets/{address}/pnl")
