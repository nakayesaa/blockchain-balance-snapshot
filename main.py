import asyncio
import aiohttp
from config import TASKS, TARGET_TIMESTAMP, BalanceResult, raw_to_human
import avail
import kcc
import ton_chain
import ltc

CHAINS = {
    "avail":  avail,
    "kcc":    kcc,
    "ton":    ton_chain,
    "ltc":    ltc,
}


async def _find_block(session, name):
    blk = await CHAINS[name].find_block(session, TARGET_TIMESTAMP)
    if blk:
        print(f"  {name}: block {blk.block_number} (ts={blk.timestamp})")
    return name, blk


async def _get_balance(session, task, block):
    chain, address, token = task["chain"], task["address"], task["token"]
    print(f"  [balance] {chain}/{token}...")
    if not block:
        return BalanceResult(chain=chain, address=address, token=token,
                             balance_raw=0, balance_human=0.0, block=None,
                             note="Chain not implemented yet")
    try:
        result = await CHAINS[chain].get_balance(session, address, token, block)
        if result is None:
            return BalanceResult(chain=chain, address=address, token=token,
                                 balance_raw=0, balance_human=0.0, block=block,
                                 note=f"{token} does not exist on {chain.upper()}")
        human = raw_to_human(result, token)
        return BalanceResult(chain=chain, address=address, token=token,
                             balance_raw=result, balance_human=human, block=block)
    except Exception as e:
        return BalanceResult(chain=chain, address=address, token=token,
                             balance_raw=0, balance_human=0.0, block=block,
                             note=f"Error: {e}")


async def fetch_all() -> list[BalanceResult]:
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        # all find_block in parallel
        print("Finding target blocks")
        pairs = await asyncio.gather(*[_find_block(session, name) for name in CHAINS])
        blocks = dict(pairs)

        #all balance queries in parallel
        print("\nFetching balances")
        results = await asyncio.gather(*[
            _get_balance(session, task, blocks.get(task["chain"]))
            for task in TASKS
        ])

    return list(results)


def print_results(results: list[BalanceResult]):
    print(f"{'Chain':<8} {'Token':<8} {'Balance':<28} {'Block #':<15} {'Note'}")
    for r in results:
        block_num = r.block.block_number if r.block else "-"
        note = r.note or ""
        bal = f"{r.balance_human:,.6f}" if r.balance_human else "0"
        print(f"{r.chain:<8} {r.token:<8} {bal:<28} {str(block_num):<15} {note}")


if __name__ == "__main__":
    import time as _time
    _start = _time.time()
    results = asyncio.run(fetch_all())
    print_results(results)
    print(f"\nTotal time: {_time.time() - _start:.1f}s")
