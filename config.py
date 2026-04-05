
from dataclasses import dataclass
from typing import Optional

TARGET_TIMESTAMP = 0 

TASKS = [
    {"chain": "avail", "address": "<AVAIL_ADDRESS>", "token": "AVAIL"},
    {"chain": "kcc",   "address": "<KCC_ADDRESS>",   "token": "KCS"},
    {"chain": "kcc",   "address": "<KCC_ADDRESS>",   "token": "APE"},
    {"chain": "ton",   "address": "<TON_ADDRESS>",   "token": "TON"},
    {"chain": "ton",   "address": "<TON_ADDRESS>",   "token": "USDT"},
    {"chain": "ltc",   "address": "<LTC_ADDRESS>",   "token": "LTC"},
]

DECIMALS = {
    "AVAIL": 18,
    "KCS": 18,
    "APE": 18,
    "TON": 9,
    "USDT": 6,
    "LTC": 8,
}


@dataclass
class BlockInfo:
    chain: str
    block_number: int
    timestamp: int
    block_hash: Optional[str] = None


@dataclass
class BalanceResult:
    chain: str
    address: str
    token: str
    balance_raw: int
    balance_human: float
    block: Optional[BlockInfo]
    note: Optional[str] = None


def raw_to_human(raw: int, token: str) -> float:
    return raw / (10 ** DECIMALS[token])
