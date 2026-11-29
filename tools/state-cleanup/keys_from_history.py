"""Rebuild an account's current storage keys from history, for accounts too large for
view_state. Lists every receipt the account executed (nearblocks), then replays each
block's data_changes from an archival RPC in order. Read-only.
Usage: python3 keys_from_history.py <account> <out.json>"""
import base64, json, sys, time, urllib.request

acct, out = sys.argv[1:3]
ARCH = "https://archival-rpc.mainnet.fastnear.com"

def get(url, body=None):
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={"content-type": "application/json", "user-agent": "state-cleanup"})
            return json.load(urllib.request.urlopen(req, timeout=60))
        except Exception as e:
            time.sleep(3 + attempt * 3)
    raise SystemExit(f"failed: {url}")

blocks, cursor = {}, None
while True:
    url = f"https://api.nearblocks.io/v1/account/{acct}/receipts?per_page=250" + (f"&cursor={cursor}" if cursor else "")
    r = get(url)
    for t in r.get("txns", []):
        if t["receiver_account_id"] == acct:
            b = t["receipt_block"]; blocks[b["block_hash"]] = b["block_height"]
    cursor = r.get("cursor")
    if not cursor or not r.get("txns"): break
    time.sleep(1.2)
print(f"{len(blocks)} blocks with receipts on {acct}", file=sys.stderr)

state = {}
for h, height in sorted(blocks.items(), key=lambda x: x[1]):
    r = get(ARCH, {"jsonrpc": "2.0", "id": 1, "method": "EXPERIMENTAL_changes", "params": {"changes_type": "data_changes", "account_ids": [acct], "key_prefix_base64": "", "block_id": h}})
    if "result" not in r: raise SystemExit(f"changes failed at {height}: {r.get('error')}")
    for c in r["result"]["changes"]:
        ch = c["change"]
        if c["type"] == "data_update": state[ch["key_base64"]] = ch["value_base64"]
        elif c["type"] == "data_deletion": state.pop(ch["key_base64"], None)
keys = sorted(state)
data_bytes = sum(len(base64.b64decode(k)) + len(base64.b64decode(state[k])) + 40 for k in keys)
json.dump({"keys": keys, "values": state, "storage_bytes": data_bytes, "blocks": len(blocks)}, open(out, "w"))
print(f"{len(keys)} keys, state storage {data_bytes} bytes (key + value + 40 each) -> {out}")
