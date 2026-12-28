"""Build docs/data.json, the data behind the interactive page (docs/index.html), from a benchmark log and this folder's CSV files.

  python3 progress/build_site.py --from runs.jsonl

Each timing is one warm prediction beside December 8 stock with its default settings on the same card, by the same person, at the same
recycles, steps and samples. Stock ESMFold2 folds one sample, so its five-sample time is its own plus four more samplers and confidences."""
import csv, json, os, re, sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__)); STOCK = "28175e1d"
CARDS = {"NVIDIA H100 80GB HBM3": "H100 SXM", "NVIDIA H200": "H200", "NVIDIA B200": "B200", "NVIDIA A100-SXM4-40GB": "A100", "NVIDIA A40": "A40",
         "NVIDIA RTX PRO 6000 Blackwell Server Edition": "RTX PRO 6000 Server", "NVIDIA RTX PRO 6000 Blackwell": "RTX PRO 6000",
         "NVIDIA GeForce RTX 5090": "RTX 5090", "NVIDIA L40S": "L40S", "NVIDIA L40": "L40", "NVIDIA RTX 5000 Ada Generation": "RTX 5000 Ada",
         "NVIDIA RTX 4500 Ada Generation": "RTX 4500 Ada", "NVIDIA GeForce RTX 4070 Ti": "RTX 4070 Ti", "NVIDIA GeForce RTX 3090": "RTX 3090", "NVIDIA GeForce RTX 4090": "RTX 4090",
         "NVIDIA A10G": "A10G", "Tesla T4": "T4"}
MODELS = {"openbind0": "OpenBind-0", "boltz2": "Boltz-2", "chai1": "Chai-1", "mol1": "Mol-1", "opendde": "OpenDDE", "protenix2": "Protenix-2",
          "rosettafold3": "RosettaFold3", "intellifold2": "IntelliFold-2", "af2": "ColabFold (AlphaFold 2)", "ef2": "ESMFold2", "ef2-fast": "ESMFold2-Fast"}
SIXTEEN = re.compile("H[12]00|A100|A10G|A40|T4|3090")        # (cards that run in 16-bit unless asked: on the others the default is 8-bit)

def mode(r):
    f = r["flags"].split(); eight = "--fp8" in f or ("--no-fp8" not in f and not SIXTEEN.search(r["gpu"]))
    return ("8-bit" if eight else "16-bit") + (" approx" if "--approx" in f else "")
stages = lambda r: [r["trunk_ms"], r["diffusion_ms"], r["confidence_ms"]]

def timings(path):
    runs = [r for r in map(json.loads, open(path)) if r["warm"] and not r.get("defines")]
    for g in sorted({r["gpu"] for r in runs} - set(CARDS)): print("no name for card", g, file=sys.stderr)
    runs = [r for r in runs if r["gpu"] in CARDS and r["model"] in MODELS]
    base, new = {}, {}
    key = lambda r, samples: (r["gpu"], r["who"], r["model"], r["tokens"], r["recycles"], r["steps"], samples)
    for r in runs:
        if r["commit"].startswith(STOCK) and not r["flags"]: base.setdefault(key(r, r["samples"]), []).append(r)
    for r in runs:
        if r["commit"].startswith(STOCK): continue
        s = r["samples"]; b = base.get(key(r, s)); more = 0
        if not b and r["model"].startswith("ef2") and s > 1: b, more = base.get(key(r, 1)), s - 1
        if not b: continue
        b = next((x for x in b if x["ts"] == r["ts"]), max(b, key=lambda x: x["ts"]))        # (the stock run of the same session, else the newest)
        bs = stages(b); bt = b["total_ms"]
        if more: bt += more * (bs[1] + bs[2]); bs = [bs[0], bs[1] * s, bs[2] * s]
        k = (CARDS[r["gpu"]], r["who"], r["model"], r["tokens"], mode(r), r["commit"][:8], r["recycles"], r["steps"])
        if k in new and (new[k][0], bool(new[k][1]["flags"])) >= (r["ts"], bool(r["flags"])): continue      # (default and --fp8 are one mode on some cards)
        new[k] = (r["ts"], r, bt, bs, bool(more))
    sec = lambda v: None if v is None else round(v / 1e3, 3)
    out = []
    for (card, who, model, n, m, commit, rec, steps), (ts, r, bt, bs, est) in new.items():
        out.append(dict(time=ts[:16] + "Z", commit=commit, card=card, model=MODELS[model], tokens=n, mode=m, flags=r["flags"] or "default", seconds=sec(r["total_ms"]),
                        stock=sec(bt), speedup=round(bt / r["total_ms"], 3), stages=[sec(x) for x in stages(r)], stock_stages=[sec(x) for x in bs],
                        recycles=rec, steps=steps, samples=r["samples"], by=who, estimated=est))
    return sorted(out, key=lambda r: (r["time"], r["commit"], r["card"], r["model"], r["tokens"], r["mode"]))

table = lambda f: list(csv.DictReader(open(os.path.join(HERE, f))))
when = {r["commit"]: r["commit_time_utc"] for r in table("faster-commits.csv")}
history = [dict(time=when[r["commit"]], commit=r["commit"], model=r["model"], precision=r["precision"], flags=r["setting"], speedup=float(r["speedup"]),
                paper=float(r["paper"]) if r["paper"] else None, accuracy=r["accuracy"]) for r in table("faster-all-models.csv")]
warp = [dict(time=r["commit_time_utc"], commit=r["sha"][:8], name=r["commit"], precision=r["precision_bits"] + "-bit",
             source=(r.get("series_source") or "").strip(), speedup=round(float(r["speedup"]), 3))
        for r in table("af3-ob0-speedup-best.csv") if r["phase"] == "OpenBind-0 · 10 recycles" and r["speedup"]]
if "--from" not in sys.argv: raise SystemExit(__doc__)
rows = timings(sys.argv[sys.argv.index("--from") + 1])
data = dict(updated=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), stock=STOCK, models=[m for m in MODELS.values() if any(r["model"] == m for r in rows)],
            cards=[c for c in CARDS.values() if any(r["card"] == c for r in rows)], timings=rows, history=history, warp=warp)
dest = os.path.join(HERE, "..", "docs", "data.json")
if os.path.exists(dest):
    with open(dest) as f: old = json.load(f)
    if {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in data.items() if k != "updated"}: print("nothing new"); raise SystemExit
with open(dest, "w") as f: json.dump(data, f, separators=(",", ":"), ensure_ascii=False)
print(len(rows), "timings,", len(history), "points over time,", len(warp), "of WARP's branch,", os.path.getsize(dest) >> 10, "KB")
