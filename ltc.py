import asyncio
import aiohttp
from config import BlockInfo

ESPLORA = "https://litecoinspace.org/api"

async def _esplora_get(session: aiohttp.ClientSession, path: str, as_json=True):
    for attempt in range(5):
        async with session.get(f"{ESPLORA}{path}") as resp:
            if resp.status in (429, 503):
                await asyncio.sleep(2 * (attempt + 1))
                continue
            resp.raise_for_status()
            return await resp.json(content_type=None) if as_json else await resp.text()
    raise Exception(f"esplora exhausted retries on {path}")


async def find_block(session: aiohttp.ClientSession, target_ts: int) -> BlockInfo:
    print("ltc finding block")

    tip_hash   = await _esplora_get(session, "/blocks/tip/hash", as_json=False)
    tip        = await _esplora_get(session, f"/block/{tip_hash}")
    tip_height = tip["height"]
    tip_ts     = tip["timestamp"]

    estimated   = tip_height - ((tip_ts - target_ts) // 150)
    low         = max(1, estimated - 200)
    high        = min(tip_height, estimated + 200)
    best_height = low
    best_ts     = 0

    while low <= high:
        mid        = (low + high) // 2
        block_hash = await _esplora_get(session, f"/block-height/{mid}", as_json=False)
        block      = await _esplora_get(session, f"/block/{block_hash}")
        ts         = block["timestamp"]
        if ts <= target_ts:
            best_height = mid
            best_ts     = ts
            low         = mid + 1
        else:
            high = mid - 1

    print(f"  [ltc] block {best_height} (ts={best_ts})")
    return BlockInfo(chain="ltc", block_number=best_height, timestamp=best_ts)


async def get_balance(session: aiohttp.ClientSession, address: str, _, block: BlockInfo) -> int:
    snapshot_height = block.block_number
    print(f"ltc reconstructing balance at block {snapshot_height}...")

    inflow    = 0
    outflow   = 0
    last_txid = None

    while True:
        path = f"/address/{address}/txs"
        if last_txid:
            path += f"/chain/{last_txid}"

        txs = await _esplora_get(session, path)
        if not txs:
            break

        for tx in txs:
            height = tx.get("status", {}).get("block_height", 0)
            if not height or height > snapshot_height:
                continue

            for vout in tx.get("vout", []):
                if vout.get("scriptpubkey_address") == address:
                    inflow += vout["value"]

            for vin in tx.get("vin", []):
                prevout = vin.get("prevout")
                if prevout and prevout.get("scriptpubkey_address") == address:
                    outflow += prevout["value"]

        if len(txs) < 25:
            break
        last_txid = txs[-1]["txid"]

    snapshot_balance = inflow - outflow
    print(f"ltc snapshot balance = {snapshot_balance} sat ({snapshot_balance / 1e8:.8f} LTC)")
    return snapshot_balance
