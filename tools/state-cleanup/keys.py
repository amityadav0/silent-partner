"""List every storage key of an account through view_state, splitting by prefix when a
node refuses a too-large answer. Read-only. Usage: python3 keys.py <rpc> <account> <out.json>"""
import base64, json, sys, time, urllib.request

rpc, acct, out = sys.argv[1:4]

def view(prefix: bytes):
    body = {"jsonrpc": "2.0", "id": 1, "method": "query", "params": {"request_type": "view_state", "finality": "final", "account_id": acct, "prefix_base64": base64.b64encode(prefix).decode()}}
    for attempt in range(5):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(rpc, data=json.dumps(body).encode(), headers={"content-type": "application/json"}), timeout=60))
            break
        except Exception:
            time.sleep(2 + attempt * 2)
    else:
        raise SystemExit(f"rpc failed at prefix {prefix.hex()}")
    if "result" in r:
        return [base64.b64decode(v["key"]) for v in r["result"]["values"]]
    if "TOO_LARGE" in json.dumps(r["error"]):
        return None
    raise SystemExit(f"error at prefix {prefix.hex()}: {r['error']}")

keys = set()
def walk(prefix: bytes):
    got = view(prefix)
    if got is not None:
        keys.update(got); return
    if len(prefix) > 64: raise SystemExit("prefix too deep")
    for b in range(256): walk(prefix + bytes([b]))

walk(b"")
ks = sorted(keys)
json.dump([base64.b64encode(k).decode() for k in ks], open(out, "w"))
print(f"{len(ks)} keys, {sum(len(k) for k in ks)} key bytes -> {out}")
