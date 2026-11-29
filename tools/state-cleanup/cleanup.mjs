// Wind-down step (D-K-3): in ONE transaction, replace the account's code with cleanup.wasm
// and remove the given storage keys, so the account fits NEAR's delete-account limit.
// The account signs for itself (full-access key in ~/.near-credentials/<network>/).
//   node cleanup.mjs <testnet|mainnet> <account> <keys.json> [--send]
// Without --send it prints the plan only. keys.json: {"keys": [base64...]} or [base64...].
import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { connect, keyStores, transactions } from "/Users/ay/silent-partner/operator/node_modules/near-api-js/lib/index.js";

const [net, acct, file, send] = process.argv.slice(2);
const rpc = net === "mainnet" ? "https://rpc.mainnet.fastnear.com" : "https://rpc.testnet.fastnear.com";
const wasm = readFileSync(new URL("./cleanup.wasm", import.meta.url));
const j = JSON.parse(readFileSync(file, "utf8"));
const keys = (Array.isArray(j) ? j : j.keys).map((k) => Buffer.from(k, "base64"));
const input = Buffer.concat(keys.flatMap((k) => { const l = Buffer.alloc(4); l.writeUInt32LE(k.length); return [l, k]; }));
const near = await connect({ networkId: net, nodeUrl: rpc, keyStore: new keyStores.UnencryptedFileSystemKeyStore(process.env.HOME + "/.near-credentials") });
const a = await near.account(acct);
const before = await a.state();
console.log(JSON.stringify({ net, acct, storage_before: before.storage_usage, code_hash_before: before.code_hash, keys: keys.length, input_bytes: input.length, cleanup_sha256: createHash("sha256").update(wasm).digest("hex"), cleanup_bytes: wasm.length }));
if (send !== "--send") { console.log("plan only; add --send"); process.exit(0); }
const r = await a.signAndSendTransaction({ receiverId: acct, actions: [transactions.deployContract(wasm), transactions.functionCall("clean", input, 300_000_000_000_000n, 0n)] });
const ok = r.status && "SuccessValue" in r.status && r.receipts_outcome.every((o) => !("Failure" in o.outcome.status));
const after = await a.state();
console.log(JSON.stringify({ tx: r.transaction.hash, ok, storage_after: after.storage_usage, code_hash_after: after.code_hash }));
if (!ok) process.exit(1);
