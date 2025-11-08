import os, logging
from typing import Optional, Dict, Any, Literal
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("betting")

API_URL = "https://api.manifold.markets"
API_KEY = "YOUR API KEY"
AUTH_HEADERS = {"Authorization": f"Key {API_KEY}"} if API_KEY else {}
DEFAULT_HEADERS = {"User-Agent": "isaac-mcp/1.0 (+betting)", **AUTH_HEADERS}

username = "YOUR USERNAME"

async def _get_user_id(client: httpx.AsyncClient, username: str = "YOUR USERNAME") -> str:
    resp = await client.get(f"{API_URL}/v0/user/{username}")
    resp.raise_for_status()
    return resp.json()["id"]

async def _json_or_error(resp: httpx.Response) -> Dict[str, Any]:
    try:
        data = resp.json()
    except Exception:
        data = {"non_json": resp.text[:500]}
    if resp.is_success:
        return data
    return {"status": resp.status_code, "error": data}

def _http() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(15.0, connect=10.0, read=10.0),
        follow_redirects=True,
        headers=DEFAULT_HEADERS
    )

@mcp.tool()
async def get_user_portfolio(username: str = "ahhhh") -> Dict[str, Any]:
    try:
        async with _http() as client:
            user_id = await _get_user_id(client, username)
            resp = await client.get(f"{API_URL}/v0/get-user-portfolio", params={"userId": user_id})
            return await _json_or_error(resp)
    except httpx.HTTPStatusError as e:
        return {"error": "http_status", "status": e.response.status_code, "body": e.response.text[:500]}
    except Exception as e:
        return {"error": type(e).__name__, "detail": str(e)}

Sort = Literal[
    "most-popular","newest","score","daily-score","freshness-score","24-hour-vol",
    "liquidity","subsidy","last-updated","close-date","start-time","resolve-date",
    "random","bounty-amount","prob-descending","prob-ascending"
]
Filter = Literal[
    "all","open","closed","resolved","news","closing-90-days","closing-week","closing-month","closing-day"
]

@mcp.tool()
async def get_market_info(term: str = " ", sort: Sort = "most-popular", filter_by: Filter = "open", limit: int = 10) -> Dict[str, Any]:
    params = {"term": term, "sort": sort, "filter": filter_by, "limit": limit}
    try:
        async with _http() as client:
            resp = await client.get(f"{API_URL}/v0/search-markets", params=params)
            data = await _json_or_error(resp)

            if isinstance(data, list):
                return {"results": data, "count": len(data), "params": params}

            if isinstance(data, dict):
                return {**data, "params": params}
            return {"error": "UnexpectedResponse", "detail": str(type(data)), "params": params}

    except httpx.ConnectError as e:
        return {"error": "ConnectError", "detail": repr(e), "params": params}
    except httpx.HTTPStatusError as e:
        return {
            "error": "http_status",
            "status": e.response.status_code,
            "body": e.response.text[:500],
            "params": params,
        }
    except Exception as e:
        return {"error": type(e).__name__, "detail": str(e), "params": params}

@mcp.tool()
async def buy(market_id: str, amount: float, outcome: Literal["YES","NO"]="YES",
              limitProb: Optional[float]=None) -> Dict[str, Any]:
    """Place a play-money bet on a binary market. Requires MANIFOLD_API_KEY."""
    if not API_KEY:
        return {"error": "Missing MANIFOLD_API_KEY env var."}
    payload: Dict[str, Any] = {"contractId": market_id, "amount": amount, "outcome": outcome}
    if limitProb is not None:
        payload["limitProb"] = limitProb
    try:
        async with _http() as client:
            resp = await client.post(f"{API_URL}/v0/bet", json=payload)
            return await _json_or_error(resp)
    except Exception as e:
        return {"error": type(e).__name__, "detail": str(e), "payload": payload}

@mcp.tool()
async def sell(market_id: str, outcome: Literal["YES","NO"]="YES",
               shares: Optional[float]=None, answerId: Optional[str]=None) -> Dict[str, Any]:
    """Sell shares in a market. For multiple-choice, provide answerId. Requires MANIFOLD_API_KEY."""
    if not API_KEY:
        return {"error": "Missing MANIFOLD_API_KEY env var."}
    payload: Dict[str, Any] = {"outcome": outcome}
    if shares is not None:
        payload["shares"] = shares
    if answerId is not None:
        payload["answerId"] = answerId
    try:
        async with _http() as client:
            resp = await client.post(f"{API_URL}/v0/market/{market_id}/sell", json=payload)
            return await _json_or_error(resp)
    except Exception as e:
        return {"error": type(e).__name__, "detail": str(e), "payload": payload}

def main():
    logging.basicConfig(level=logging.INFO)
    mcp.run(transport="stdio")

if __name__ == "__main__":
    main()
