import hashlib
import base58
import aiohttp
from config import BlockInfo

RPC_URL = "https://rpc.ankr.com/avail"

TIMESTAMP_NOW_KEY     = "0xf0c365c3cf59d671eb72da0e7a4113c49f1f0515f462cdcf84e0f1d6045dfcbb"
SYSTEM_ACCOUNT_PREFIX = "26aa394eea5630e07c48ae0c9558cef7b99d880ec681799c0cf30e8886371da9"


async def _rpc(session: aiohttp.ClientSession, method: str, params: list):
    payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": 1}
    async with session.post(RPC_URL, json=payload) as resp:
        resp.raise_for_status()
        data = await resp.json(content_type=None)
    if "error" in data:
        raise Exception(f"Avail RPC error: {data['error']}")
    return data["result"]


async def _timestamp_at(session, block_number: int) -> tuple[str, int]:
    block_hash = await _rpc(session, "chain_getBlockHash", [block_number])
    raw        = await _rpc(session, "state_getStorage", [TIMESTAMP_NOW_KEY, block_hash])
    ts         = int.from_bytes(bytes.fromhex(raw[2:]), "little") // 1000
    return block_hash, ts


async def find_block(session, target_ts: int) -> BlockInfo:
    print("finding block for avail")

    header = await _rpc(session, "chain_getHeader", [])
    head   = int(header["number"], 16) - 5

    _, head_ts = await _timestamp_at(session, head)
    estimated  = head - ((head_ts - target_ts) // 20)
    low  = max(1, estimated - 1000)
    high = min(head, estimated + 1000)

    while low < high:
        mid = (low + high + 1) // 2
        _, ts = await _timestamp_at(session, mid)
        if ts <= target_ts:
            low = mid
        else:
            high = mid - 1

    block_hash, ts = await _timestamp_at(session, low)
    print(f"block {low} at timestamp={ts})")
    return BlockInfo(chain="avail", block_number=low, timestamp=ts, block_hash=block_hash)


async def get_balance(session, address: str, _, block: BlockInfo) -> int:
    print("query state_getstorage")

    account_id  = base58.b58decode(address)[1:33]
    key_suffix  = hashlib.blake2b(account_id, digest_size=16).digest() + account_id
    storage_key = "0x" + SYSTEM_ACCOUNT_PREFIX + key_suffix.hex()

    result = await _rpc(session, "state_getStorage", [storage_key, block.block_hash])
    if not result:
        return 0
    
    data = bytes.fromhex(result[2:])
    return int.from_bytes(data[16:32], "little")
