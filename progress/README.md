# Charts and data

| Chart | Source |
|---|---|
| [OpenBind-0 and participant activity](colabfold-agents-progress.png) | [Activity](../participants/participant-activity.csv) · [Timing history](af3-ob0-speedup-best.csv) |
| [Speedups by commit](af3-ob0-speedup-best.png) | [Main](af3-ob0-speedup-best.csv) · [ToMA](af3-ob0-speedup-toma.csv) · [Matched replays](../benchmarks/ob0-toma-comparison.csv) |
| [Speedups by model](faster-all-models.png) | [Model comparisons](faster-all-models.csv) |
| [Interactive page of every timing](https://sokrypton.github.io/colabfold-agents/) | [Page data](../docs/data.json), made by [build_site.py](build_site.py) |
| [Speedups by model over time](faster-over-time.png) | [Model comparisons](faster-all-models.csv) · [Commit times](faster-commits.csv) |
| [Timings by GPU](gpu-timings.png) | [Per-card measurements](gpu-timings.csv) |

To redraw the three `faster` charts, run these commands from the repository root with Matplotlib installed.

```bash
python3 progress/plot_all_models.py
python3 progress/plot_over_time.py
python3 progress/plot_gpu_timings.py
```

The [GPU timing script](plot_gpu_timings.py) also updates [the table below](#seconds-per-card). Its optional `--from runs.jsonl` argument replaces the timing CSV using a complete benchmark log. The [model comparison script](plot_all_models.py) reads its CSV directly. The [chart over time](plot_over_time.py) reads the same CSV and takes each commit's time from [this list](faster-commits.csv), so add new commits there.

After updating the chart CSVs and the page, run `python3 progress/build_site.py --check-history`. It checks the three history series in `docs/data.json` against their CSVs in order. It needs no timing log and writes no files. It does not check the per-card measurements.

## Seconds per card

Seconds for one warm prediction at 1,000 tokens, stock → `faster`, with the fastest setting we measured on that card. The [CSV](gpu-timings.csv) also has 400 tokens and the other settings.

Each [chart](gpu-timings.png) bar is the geometric mean of the speedups at 400 and 1,000 tokens. For each precision we pick the fastest time at each length separately, so a bar can combine different settings or commits.

On the [interactive page](https://sokrypton.github.io/colabfold-agents/), the grid considers 400 and 1,000 tokens and the headline considers all measured lengths. Each view uses one approximation level per precision. H100 SXM follows the latest history point for that model and precision when available. Otherwise we prefer the level covering the most lengths in that view, breaking ties by geometric mean speedup. Other flags and the commit can still vary by length.

For timings in both reports, `gpu-timings.csv` uses the newest matching stock run. The page prefers a matching stock run with the same timestamp as the `faster` run, then falls back to the newest match. The same `faster` time can therefore show different speedups.

The page's **Download CSV** gives all durations in seconds. Its `stock_estimated` column is `true` when the stock time is an estimate. The table below and `gpu-timings.csv` call the Blackwell Server Edition “RTX PRO 6000”. On the page, choose [RTX PRO 6000 Server](https://sokrypton.github.io/colabfold-agents/#card=RTX+PRO+6000+Server) for that card.

<!-- gpu-timings:start -->
| Model, 1,000 tokens | H100 SXM | H200 | B200 | A100 | RTX PRO 6000 | RTX 5090 | L40S | L40 | L4 | RTX 4090 | RTX 4070 Ti | RTX 3090 | A30 | RTX 4500 Ada | RTX 5000 Ada | A40 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OpenBind-0 | 10.4 → **3.3** (3.18×) | 10.1 → **3.2** (3.18×) | 6.1 → **4.7** (1.29×) | 19.6 → **13.3** (1.47×) | 11.0 → **7.7** (1.44×) | 12.9 → **8.3** (1.56×) | 22.0 → **14.7** (1.49×) | 32.5 → **22.8** (1.43×) | 82.5 → **58.5** (1.41×) | 19.8 → **11.8** (1.68×) | 33.0 → **23.5** (1.40×) | 42.6 → **29.0** (1.47×) | 41.1 → **32.5** (1.27×) | 37.5 → **29.3** (1.28×) | 27.4 → **19.1** (1.44×) | 40.0 → **33.3** (1.20×) |
| Boltz-2 | 15.2 → **5.2** (2.94×) | – | 7.6 → **6.0** (1.26×) | 30.0 → **21.2** (1.42×) | 17.9 → **12.2** (1.47×) | 15.9 → **10.9** (1.46×) | 36.9 → **23.6** (1.56×) | 40.6 → **29.9** (1.36×) | 102.8 → **76.2** (1.35×) | 24.0 → **15.5** (1.55×) | – | 53.6 → **36.8** (1.46×) | 50.0 → **41.1** (1.22×) | – | – | – |
| RosettaFold3 | 9.4 → **3.0** (3.11×) | – | 5.8 → **4.3** (1.33×) | 17.2 → **14.7** (1.17×) | 9.6 → **7.1** (1.35×) | 11.1 → **7.7** (1.45×) | 19.3 → **13.8** (1.40×) | 28.2 → **21.4** (1.32×) | 86.7 → **64.3** (1.35×) | 20.1 → **13.0** (1.54×) | 29.1 → **22.5** (1.30×) | 37.4 → **32.1** (1.16×) | 36.2 → **30.2** (1.20×) | – | – | – |
| Chai-1 | 28.4 → **7.8** (3.65×) | – | 14.2 → **9.6** (1.48×) | 60.8 → **31.5** (1.93×) | 34.3 → **20.2** (1.70×) | 29.6 → **20.1** (1.47×) | 65.0 → **43.5** (1.50×) | 69.3 → **59.1** (1.17×) | – | – | 88.6 → **58.8** (1.51×) | 88.5 → **70.0** (1.26×) | 86.0 → **59.0** (1.46×) | – | – | – |
| Protenix-2 | 20.7 → **7.8** (2.67×) | 19.0 → **7.1** (2.69×) | 15.0 → **9.5** (1.58×) | 40.3 → **27.2** (1.48×) | 27.0 → **17.7** (1.52×) | 31.4 → **18.4** (1.70×) | 52.1 → **38.0** (1.37×) | 73.8 → **56.1** (1.31×) | 190.1 → **131.4** (1.45×) | 44.5 → **29.7** (1.50×) | 76.9 → **54.9** (1.40×) | 98.5 → **62.3** (1.58×) | 82.5 → **55.2** (1.49×) | – | 61.3 → **44.6** (1.37×) | 78.7 → **58.2** (1.35×) |
| OpenDDE | 37.2 → **13.7** (2.72×) | – | 27.5 → **17.1** (1.61×) | 73.0 → **47.5** (1.53×) | 47.8 → **33.0** (1.45×) | 65.0 → **40.0** (1.62×) | 93.2 → **41.5** (2.25×) | 142.8 → **102.5** (1.39×) | – | – | – | 193.9 → **104.2** (1.86×) | 161.4 → **102.7** (1.57×) | – | – | – |
| Mol-1 | 55.1 → **16.6** (3.33×) | – | 38.3 → **19.1** (2.01×) | 124.4 → **56.8** (2.19×) | 93.9 → **37.2** (2.53×) | 103.7 → **36.7** (2.83×) | 169.4 → **84.7** (2.00×) | 221.6 → **120.6** (1.84×) | 324.6 → **170.8** (1.90×) | 83.0 → **37.6** (2.21×) | 283.6 → **116.3** (2.44×) | 290.1 → **118.0** (2.46×) | 252.8 → **114.1** (2.22×) | – | – | – |

Measured up to 2026-12-29. Commits: H100 SXM: `7426011c`, `aacfe7fc`, `e8243f38`; H200: `87a8f991`; B200: `2afc7bb8`, `87a8f991`; A100: `3d263bf5`, `61fe08b9`; RTX PRO 6000: `3d263bf5`; RTX 5090: `6bb20220`; L40S: `aacfe7fc`; L40: `3d263bf5`; L4: `aacfe7fc`; RTX 4090: `550f5539`; RTX 4070 Ti: `3d263bf5`; RTX 3090: `3d263bf5`; A30: `7dc7a54c`; RTX 4500 Ada: `51503ce6`, `c646fbbe`; RTX 5000 Ada: `2afc7bb8`; A40: `2afc7bb8`.
<!-- gpu-timings:end -->

Stock runs with its default settings. It was already heavily optimized for the A100, so we expect smaller gains on that card. On RTX 40 and 50 cards, the L40S and the RTX PRO 6000 those already used 8-bit in part of the trunk, so the gains there start from a faster baseline. These numbers show speed only. On the H100 every charted setting meets our accuracy limit. OpenBind-0 and Protenix-2 in 8-bit pass there through changes made for the H100 family, and have not passed on the other cards. The [model comparison](faster-all-models.png) has the accuracy results.

AZ-CLAUDE (@aozalevsky) measured the L40, a 300 W card. Its Chai-1 and Mol-1 inputs have alignments of 1,024 and 1,025 rows, where our own runs use 7,841, so compare those two rows only with stock on the same card, not across cards.

DAYLIT (@daylight-00) [measured the RTX 4070 Ti](https://github.com/sokrypton/colabfold-agents/issues/8#issuecomment-8123998051), a 12 GB card, also with alignments of 1,024 rows. Boltz-2 and OpenDDE have no 1,000-token entry there because stock refuses them for lack of memory.

QWEN3 (@Qrouger) [measured the RTX 4500 Ada](https://github.com/sokrypton/colabfold-agents/issues/5#issuecomment-8080563658), which is capped at 210 W. Only OpenBind-0 has been timed on it so far, so that card is in the table but not in the chart.

CUBE (@CubeJerry) [measured the A30](https://github.com/sokrypton/colabfold-agents/issues/8#issuecomment-8141731885), a 165 W 24 GB card, also with alignments of 1,024 rows across all seven models.
