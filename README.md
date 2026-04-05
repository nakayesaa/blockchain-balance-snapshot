## blockchain-balance-snapshot

Code that automates fetching on-chain token balances at a specific point in time across multiple blockchain networks, built for me to explore how different chains handle historical state queries.

Covers 4 chains with different architectures: Avail (Substrate), KCC (EVM), TON, and Litecoin (UTXO).

---

**Setup**

```
pip install -r requirements.txt
```

Set your target addresses and timestamp in `config.py`, then run:

```
python main.py
```

---

**How it works**

Each chain has its own module that handles two things: finding which block corresponds to your target timestamp, and querying the balance at that block. All chains run in parallel.

| Chain | Block discovery | Balance method |
|-------|----------------|----------------|
| Avail | Binary search via Substrate RPC | state_getStorage (System.Account) |
| KCC   | Binary search via eth_getBlockByNumber | eth_getBalance / tokenbalance API |
| TON   | Last tx before timestamp via toncenter | account_state_after from tx object |
| LTC   | Binary search via Esplora API | Full tx reconstruction (inflow - outflow) |
