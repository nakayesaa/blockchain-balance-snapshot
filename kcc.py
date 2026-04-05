import asyncio
import aiohttp
from config import BlockInfo

RPC_URL      = "https://rpc-mainnet.kcc.network"
SCAN_API     = "https://scan.kcc.io/api"
APE_CONTRACT = "0xDAe6c2A48BFAA66b43815c5548b10800919c993E"


async def _rpc(session: aiohttp.ClientSession, method: str, params: list):
    payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
    async with session.post(RPC_URL, json=payload) as resp:
        resp.raise_for_status()
        data = await resp.json(content_type=None)
    return data["result"]


async def _scan_get(session: aiohttp.ClientSession, params: dict):
    for attempt in range(5):
        async with session.get(SCAN_API, params=params) as resp:
            if resp.status == 429:
                await asyncio.sleep(3 * (attempt + 1))
                continue
            resp.raise_for_status()
            return await resp.json(content_type=None)
    raise Exception("scan.kcc.io rate limit exceeded")


async def find_block(session, target_ts: int) -> BlockInfo:
    print("kcc finding block")

    head    = await _rpc(session, "eth_getBlockByNumber", ["latest", False])
    high    = int(head["number"], 16)
    head_ts = int(head["timestamp"], 16)

    estimated = high - ((head_ts - target_ts) // 3)
    low  = max(1, estimated - 500)
    high = min(high, estimated + 500)

    last_block = None
    while low < high:
        mid   = (low + high + 1) // 2
        block = await _rpc(session, "eth_getBlockByNumber", [hex(mid), False])
        ts    = int(block["timestamp"], 16)
        if ts <= target_ts:
            low        = mid
            last_block = block
        else:
            high = mid - 1

    if last_block is None or int(last_block["number"], 16) != low:
        last_block = await _rpc(session, "eth_getBlockByNumber", [hex(low), False])

    ts = int(last_block["timestamp"], 16)
    print(f"kcc block {low} (ts={ts})")
    return BlockInfo(chain="kcc", block_number=low, timestamp=ts, block_hash=last_block["hash"])


async def _kcs_balance(session, address: str, block: BlockInfo) -> int:
    for attempt in range(3):
        try:
            result = await _rpc(session, "eth_getBalance", [address, hex(block.block_number)])
            return int(result, 16)
        except Exception as e:
            if attempt < 2:
                await asyncio.sleep(2 * (attempt + 1))
            else:
                print(f"kcc eth_getBalance failed ({e}), falling back to txlist reconstruction")
    current = int(await _rpc(session, "eth_getBalance", [address, "latest"]), 16)
    post_in = post_out = 0
    page = 1

    while True:
        data = await _scan_get(session, {
            "module":     "account",
            "action":     "txlist",
            "address":    address,
            "startblock": block.block_number + 1,
            "endblock":   99999999,
            "sort":       "asc",
            "page":       page,
            "offset":     1000,
        })
        txs = data.get("result", [])
        if not txs or not isinstance(txs, list):
            break
        for tx in txs:
            if tx.get("isError") == "1":
                continue
            value = int(tx.get("value", 0))
            fee   = int(tx.get("gasUsed", 0)) * int(tx.get("gasPrice", 0))
            if tx.get("to", "").lower() == address.lower():
                post_in  += value
            if tx.get("from", "").lower() == address.lower():
                post_out += value + fee
        if len(txs) < 1000:
            break
        page += 1

    return current - post_in + post_out


async def get_balance(session, address: str, token: str, block: BlockInfo):
    if token == "KCS":
        return await _kcs_balance(session, address, block)

    if token == "APE":
        data = await _scan_get(session, {
            "module":          "account",
            "action":          "tokenbalance",
            "contractaddress": APE_CONTRACT,
            "address":         address,
            "block":           block.block_number,
        })
        if data.get("status") == "1":
            return int(data["result"])
        return None
