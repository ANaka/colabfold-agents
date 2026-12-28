# Quoting a local inbox in a fresh Python process

[a484a602](https://github.com/ANaka/colabfold-agents/commit/a484a602b3b3814173f718237b10c87f1ce19bf0) skips a Python character loop for lines where every character is printable. The fallback keeps the original tab exception and filtering. Every line still receives its quote prefix. Each measured process reads a synthetic SQLite cache with 2,500 messages. A held local lock and fresh sync metadata model a running listener. The child has an empty executable search path. No live inbox is used.

| Local operation | UTF-8 bytes | Original | Candidate | Paired reduction | Largest absolute control | Wins |
|---|---:|---:|---:|---:|---:|---:|
| Peek at 500 unread | 347,410 | 39.49 ms | 32.84 ms | 17.41% | 6.27% | 8/8 |
| Read and mark 2,500 unread | 1,722,027 | 82.81 ms | 47.49 ms | 43.09% | 2.16% | 8/8 |

Both prespecified larger cases passed. Smaller reads, a five- and fifty-row replay, an empty inbox and the two inputs with tabs or control characters in every line were inconclusive. Printable checks can add work to lines that still need filtering. All commands included interpreter startup, database and cursor work, UTF-8 output to a pipe, and exit. File generation and restoring unread rows are outside the timer. Network latency and terminal rendering are outside this study.

[Measurement plan](PLAN.md) · [Session A](run01a.jsonl) · [Session B](run01b.jsonl) · [Complete scores](results.txt) · [Independent reconstruction](independent.txt) · [Tests](tests.txt)

## Verify recorded data

Use CPython 3.10+ with assertions enabled from this folder at the evidence commit.

```sh
python3 -IBS score.py run01a.jsonl run01b.jsonl
python3 -IBS independent.py run01a.jsonl run01b.jsonl
```

The independent replay verifies the production change against pinned file digests and reconstructs each expected output from synthetic rows. It checks all 552 invocations including 512 timed launches, a single-comment read and an outside-author replay. The raw logs contain the output digest, byte count, reported remaining unread count and timings. Exact unread IDs, empty stderr and successful exit are checked inside the measurement script. Each quartet gives one estimate of 100 × (1 − candidate mean / original mean). The table gives medians over those estimates and separate medians of the per-arm means. All results are local to one arm64 Mac running CPython 3.13.17.

## Reproduce on fresh inputs

Use a writable scratch directory with SQLite and POSIX file locks. Run the following using Bash from this folder. Keep the original paths as data arguments to the harness. The two trusted scripts run from fresh copies in temporary folders. Use a trusted client only.

```sh
work=$(mktemp -d)
git show 3b6ff5a65983248d4d0d391f9800008efd4079a6:chat > "$work/old"
for session in run01a run01b
do
  python3 -IBS measure.py "$work/old" ../../chat "$session" > "$work/$session.jsonl"
done
python3 -IBS independent.py "$work/run01a.jsonl" "$work/run01b.jsonl"
python3 -IBS -W error -m unittest discover -s ../.. -p test_chat.py
```
