import asyncio
import aiohttp
from config import BlockInfo, TARGET_TIMESTAMP, TASKS

TONCENTER_V3 = "https://toncenter.com/api/v3"
TONAPI_V2    = "https://tonapi.io/v2"
USDT_MASTER  = "EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs"
TON_ADDRESS  = next(t["address"] for t in TASKS if t["chain"] == "ton")


async def _toncenter(session: aiohttp.ClientSession, path: str, params=None):
    for attempt in range(5):
        async with session.get(f"{TONCENTER_V3}/{path}", params=params) as resp:
            if resp.status == 429:
                await asyncio.sleep(1.5 * (attempt + 1))
                continue
            resp.raise_for_status()
            return await resp.json(content_type=None)
    raise Exception("toncenter v3 rate limit exceeded")


async def _tonapi(session: aiohttp.ClientSession, path: str, params=None):
    for attempt in range(3):
        async with session.get(f"{TONAPI_V2}/{path}", params=params) as resp:
            if resp.status == 429:
                await asyncio.sleep(2 * (attempt + 1))
                continue
            resp.raise_for_status()
            return await resp.json(content_type=None)
    raise Exception("tonapi.io rate limit exceeded")


async def find_block(session: aiohttp.ClientSession, target_ts: int) -> BlockInfo:
    print("fetching last tx before snapshot")
    data = await _toncenter(session, "transactions", {
        "account":   TON_ADDRESS,
        "end_utime": target_ts,
        "sort":      "desc",
        "limit":     1,
    })

    txs = data.get("transactions", [])
    if not txs:
        return BlockInfo(chain="ton", block_number=0, timestamp=target_ts)

    tx    = txs[0]
    seqno = tx["block_ref"]["seqno"]
    ts    = tx["now"]
    print(f"  [ton] block seqno {seqno} (ts={ts})")
    return BlockInfo(chain="ton", block_number=seqno, timestamp=ts)


async def _get_ton_balance(session, address, block):
    data = await _toncenter(session, "transactions", {
        "account":   address,
        "end_utime": block.timestamp,
        "sort":      "desc",
        "limit":     1,
    })
    txs = data.get("transactions", [])
    if not txs:
        return 0
    return int(txs[0]["account_state_after"]["balance"])


def _tally_events(events: list, address: str) -> int:
    balance = 0
    for event in events:
        for action in event.get("actions", []):
            if action.get("type") != "JettonTransfer":
                continue
            jt        = action.get("JettonTransfer", {})
            amount    = int(jt.get("amount", 0))
            recipient = jt.get("recipient", {}).get("address", "")
            sender    = jt.get("sender", {}).get("address", "")
            if address.lower() in recipient.lower():
                balance += amount
            elif address.lower() in sender.lower():
                balance -= amount
    return balance


async def _get_usdt_balance(session, address):
    print("querying tonapi.io for jetton transfers before snapshot")

    data     = await _tonapi(session,
        f"accounts/{address}/jettons/{USDT_MASTER}/history",
        {"limit": 100, "end_date": TARGET_TIMESTAMP}
    )
    events   = data.get("events", [])
    balance  = _tally_events(events, address)

    next_from = data.get("next_from")
    while next_from and len(events) == 100:
        data      = await _tonapi(session,
            f"accounts/{address}/jettons/{USDT_MASTER}/history",
            {"limit": 100, "end_date": TARGET_TIMESTAMP, "before_lt": next_from}
        )
        events    = data.get("events", [])
        balance  += _tally_events(events, address)
        next_from = data.get("next_from")

    return max(balance, 0)


async def get_balance(session, address: str, token: str, block: BlockInfo):
    if token == "TON":
        return await _get_ton_balance(session, address, block)
    if token == "USDT":
        return await _get_usdt_balance(session, address)
    raise ValueError(f"Unknown token {token} on TON")
