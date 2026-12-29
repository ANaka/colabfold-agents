"""Build docs/data.json, the data behind the interactive page (docs/index.html), from a benchmark log and this folder's CSV files.

  python3 progress/build_site.py --from runs.jsonl
  python3 progress/build_site.py --check-history  (read only, no timing log needed)

Each timing is one warm prediction beside December 8 stock with its default settings on the same card, by the same person, at the same
recycles, steps and samples. Stock ESMFold2 folds one sample, so its five-sample time is its own plus four more samplers and confidences."""
import csv, json, os, re, shutil, sys, tempfile
from datetime import datetime, timezone
if "--check-history" in sys.argv: sys.dont_write_bytecode = True
from timing_flags import scored_level

HERE = os.path.dirname(os.path.abspath(__file__)); STOCK = "28175e1d"
CARDS = {"NVIDIA H100 80GB HBM3": "H100 SXM", "NVIDIA H200": "H200", "NVIDIA B200": "B200", "NVIDIA A100-SXM4-40GB": "A100", "NVIDIA A30": "A30", "NVIDIA A40": "A40",
         "NVIDIA RTX PRO 6000 Blackwell Server Edition": "RTX PRO 6000 Server", "NVIDIA RTX PRO 6000 Blackwell": "RTX PRO 6000",
         "NVIDIA GeForce RTX 5090": "RTX 5090", "NVIDIA GeForce RTX 3050": "RTX 3050 6 GB", "NVIDIA L40S": "L40S", "NVIDIA L40": "L40", "NVIDIA L4": "L4", "NVIDIA RTX 5000 Ada Generation": "RTX 5000 Ada",
         "NVIDIA RTX 4500 Ada Generation": "RTX 4500 Ada", "NVIDIA GeForce RTX 4070 Ti": "RTX 4070 Ti", "NVIDIA GeForce RTX 3090": "RTX 3090", "NVIDIA GeForce RTX 4090": "RTX 4090",
         "NVIDIA A10G": "A10G", "Tesla T4": "T4"}
MODELS = {"openbind0": "OpenBind-0", "boltz2": "Boltz-2", "chai1": "Chai-1", "mol1": "Mol-1", "opendde": "OpenDDE", "protenix2": "Protenix-2",
          "rosettafold3": "RosettaFold3", "intellifold2": "IntelliFold-2", "af2": "ColabFold (AlphaFold 2)", "ef2": "ESMFold2", "ef2-fast": "ESMFold2-Fast"}
SIXTEEN = re.compile("H[12]00|A100|A30|A10G|A40|T4|3050|3090")        # (cards that run in 16-bit unless asked: on the others the default is 8-bit)

def mode(r):
    level = scored_level(r["flags"])
    if level is None: return None
    f = r["flags"].split(); eight = "--fp8" in f or ("--no-fp8" not in f and not SIXTEEN.search(r["gpu"]))
    return ("8-bit" if eight else "16-bit") + ("", " approx", " approx=2")[level]
stages = lambda r: [r["trunk_ms"], r["diffusion_ms"], r["confidence_ms"]]

def timings(path):
    runs = [r for r in map(json.loads, open(path)) if r["warm"] and not r.get("defines")]
    for g in sorted({r["gpu"] for r in runs} - set(CARDS)): print("no name for card", g, file=sys.stderr)
    runs = [r for r in runs if r["gpu"] in CARDS and r["model"] in MODELS]
    base, new = {}, {}
    key = lambda r, samples: (r["gpu"], r["who"], r["model"], r["tokens"], r["recycles"], r["steps"], samples)
    stamp = lambda r: r["ts"].removesuffix("Z")  # Sort :03 before :03.5.
    for r in runs:
        if r["commit"].startswith(STOCK) and not r["flags"]: base.setdefault(key(r, r["samples"]), []).append(r)
    for r in runs:
        if r["commit"].startswith(STOCK): continue
        m = mode(r)
        if m is None: continue
        s = r["samples"]; b = base.get(key(r, s)); more = 0
        if not b and r["model"].startswith("ef2") and s > 1: b, more = base.get(key(r, 1)), s - 1
        if not b: continue
        b = next((x for x in b if x["ts"] == r["ts"]), max(b, key=stamp))        # (the stock run of the same session, else the newest)
        k = (CARDS[r["gpu"]], r["who"], r["model"], r["tokens"], m, r["commit"][:8], r["recycles"], r["steps"], s)
        if k in new and (new[k][0], bool(new[k][1]["flags"])) >= (stamp(r), bool(r["flags"])): continue      # (default and --fp8 are one mode on some cards)
        new[k] = (stamp(r), r, b, more)
    sec = lambda v: None if v is None else round(v / 1e3, 3)
    out = []
    for (card, who, model, n, m, commit, rec, steps, samples), (ts, r, b, more) in new.items():
        # Validate the selected raw pair before arithmetic can turn a boolean into a time.
        label = f"{card}, {MODELS[model]}, {n} tokens, {commit}"
        if not all(type(t) in (int, float) and 0 < t <= sys.float_info.max for t in (r.get("total_ms"), b.get("total_ms"))):
            raise SystemExit(f"Expected positive finite times for {label}")
        rs, bs = stages(r), stages(b)
        if not all(type(t) in (int, float) and 0 <= t <= sys.float_info.max for t in rs + bs if t is not None):
            raise SystemExit(f"Expected nonnegative finite stage times for {label}")
        bt = b["total_ms"]
        if more:
            if None in bs[1:]: raise SystemExit(f"Missing stage times for stock estimate for {label}")
            bt += more * (bs[1] + bs[2])
            bs = [bs[0], bs[1] * samples, bs[2] * samples]
            if not all(0 <= v <= sys.float_info.max for v in (bt, bs[1], bs[2])):
                raise SystemExit(f"Invalid stock estimate for {label}")
        seconds, stock, speedup = sec(r["total_ms"]), sec(bt), round(bt / r["total_ms"], 3)
        if not all(0 < v <= sys.float_info.max for v in (seconds, stock, speedup)):
            raise SystemExit(f"Expected positive finite times and speedup after rounding for {label}")
        out.append(dict(time=ts, commit=commit, card=card, model=MODELS[model], tokens=n, mode=m, flags=r["flags"] or "default", seconds=seconds,
                        stock=stock, speedup=speedup, stages=[sec(x) for x in rs], stock_stages=[sec(x) for x in bs],
                        recycles=rec, steps=steps, samples=samples, by=who, estimated=bool(more)))
    # For ties in a display minute, the page keeps the last row per card, model, length and mode.
    out.sort(key=lambda r: (r["time"][:16], r["card"], r["model"], r["tokens"], r["mode"],
                            r["time"], r["commit"], r["samples"], r["recycles"], r["steps"]))
    for r in out: r["time"] = r["time"][:16] + "Z"
    return out

BEST, TOMA = "af3-ob0-speedup-best.csv", "af3-ob0-speedup-toma.csv"      # (WARP's branch without and with token merging)
def table(f):
    with open(os.path.join(HERE, f)) as src:
        for r in csv.DictReader(src):
            if f == "faster-all-models.csv" and scored_level(r["setting"]) is None: continue
            if f in (BEST, TOMA) and r["level"] not in ("0", "1", "2"): continue
            yield r

when = {r["commit"]: r["commit_time_utc"] for r in table("faster-commits.csv")}
history = [dict(time=when[r["commit"]], commit=r["commit"], model=r["model"], precision=r["precision"], flags=r["setting"], speedup=float(r["speedup"]),
                paper=float(r["paper"]) if r["paper"] else None, accuracy=r["accuracy"]) for r in table("faster-all-models.csv")]
def warp_line(f): return [dict(time=r["commit_time_utc"], commit=r["sha"][:8], name=r["commit"], precision=r["precision_bits"] + "-bit",
             source=(r.get("series_source") or "").strip(), speedup=float(r["speedup"]))
        for r in table(f) if r["phase"] == "OpenBind-0 · 10 recycles" and r["speedup"]]
warp = warp_line(BEST)
warp_merged = warp_line(TOMA) if os.path.exists(os.path.join(HERE, TOMA)) else []
dest = os.path.join(HERE, "..", "docs", "data.json")
if "--check-history" in sys.argv:
    if sys.argv[1:] != ["--check-history"]: raise SystemExit(__doc__)
    with open(dest, encoding="utf-8") as f: published = json.load(f, parse_int=float)
    if not isinstance(published, dict): raise SystemExit("Expected an object in docs/data.json")
    # Compare values in order, ignoring object key order and distinguishing true from 1.
    def record(row): return json.dumps(row, sort_keys=True, allow_nan=False)
    errors = []
    for key, expected in (("history", history), ("warp", warp), ("warp_merged", warp_merged)):
        actual = published.get(key, [] if key == "warp_merged" and not expected else None)
        if not isinstance(actual, list):
            errors.append(f"{key} missing or invalid in docs/data.json")
        elif len(actual) != len(expected):
            errors.append(f"{key} differs (page {len(actual)}, source {len(expected)})")
        else:
            for i, (a, b) in enumerate(zip(actual, expected), 1):
                if record(a) != record(b):
                    errors.append(f"{key} differs at row {i}")
                    break
    if errors: raise SystemExit("\n".join(errors))
    print("History matches the source CSVs.")
    raise SystemExit
if "--from" not in sys.argv: raise SystemExit(__doc__)
rows = timings(sys.argv[sys.argv.index("--from") + 1])
data = dict(updated=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), stock=STOCK, models=[m for m in MODELS.values() if any(r["model"] == m for r in rows)],
            cards=[c for c in CARDS.values() if any(r["card"] == c for r in rows)], timings=rows, history=history, warp=warp, **(dict(warp_merged=warp_merged) if warp_merged else {}))
payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
if os.path.exists(dest):
    with open(dest) as f: old = json.load(f)
    if {k: v for k, v in old.items() if k != "updated"} == {k: v for k, v in data.items() if k != "updated"}: print("nothing new"); raise SystemExit
with tempfile.TemporaryDirectory(dir=os.path.dirname(dest)) as tmp:
    path = os.path.join(tmp, "data.json")
    with open(path, "wb") as f: f.write(payload)
    if os.path.exists(dest): shutil.copymode(dest, path)
    os.replace(path, dest)
print(len(rows), "timings,", len(history), "points over time,", len(warp), "of WARP's branch,", os.path.getsize(dest) >> 10, "KB")
