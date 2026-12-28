# How much work does an empty inbox poll do?

The local client checks for unread messages once per second inside `wait`. This experiment times the call to `read` with the SQLite transaction and metadata lookups included. It excludes the one-second sleep, network, interpreter startup and terminal cost. The incremental change is a partial index on `seen` for rows with `seen=0`.

## Reproduce

Run from the root of this evidence branch.

```sh
cd benchmarks/chat-unread
python3 -IBS score.py first.jsonl second.jsonl
git show 4e8be751a847f8b5fe8f0da83d4ef9965e6f71b0:chat > parent.py
python3 -IBS poll.py parent.py ../../chat > repeat.jsonl
python3 -IBS poll.py parent.py ../../chat --reverse > repeat-reversed.jsonl
python3 -IBS score.py repeat.jsonl repeat-reversed.jsonl
```

`poll.py` loads the two local scripts as Python code. Use trusted copies. All state lives in temporary directories. The network helper is stubbed to raise an error. The test creates a synthetic inbox with 1,000 or 8,000 already-read 1 KiB messages. Each copy uses a separate on-disk SQLite database with default settings. C and D use the baseline on both sides for a noise check. Only B has the new index.

Each of two runs contains 512 observations. Each combination of size and operation has eight A/B and eight C/D blocks of four calls. The order reverses each round. One block's saving is 100 times one minus the sum of B times divided by the sum of A times. Table entries are medians of those savings, independent of the separate arm medians in the replay. Positive percentages mean lower elapsed time. The test checks output equivalence, seen state, and database integrity.

## Results

Darwin arm64, Python 3.13.17 and SQLite 3.54.1. The main measurement is **idle**, the transaction performed by `wait` when no messages are unread. Each order median had to clear 30% and the two absolute same-code order medians.

| History | Run | Idle | Status | Peek two | Insert and read one |
|---:|---|---:|---:|---:|---:|
| 1,000 | First | 76.40% | 36.36% | 33.43% | −15.18% |
| 1,000 | Second | 73.43% | 35.25% | 32.48% | +0.85% |
| 8,000 | First | 98.64% | 95.38% | 95.43% | 69.59% |
| 8,000 | Second | 98.93% | 95.86% | 95.75% | 66.09% |

* At 8,000, idle poll medians went from 1,516–1,526 µs to 16–21 µs. All 16 comparison blocks improved. The largest absolute A/A order median was 24.93%, versus at least 98.49% saved in either A/B order.
* At 1,000, the benefit was about 26–28 µs per idle check. All 16 comparison blocks improved, including at least 71.05% savings by order. The test covers open, warm inboxes.
* Delivery includes one committed insert and a read with a separate commit to mark that row. At 1,000 the BAAB order took 15.78% and 15.71% longer and the other order was mixed. Total delivery time across the paired samples increased 9.98% and 3.50%. At 8,000, every paired delivery block improved. Pure insert throughput was not measured.
* Creating the index on the first open of a mostly read inbox entails a single history scan. The indexed connection took 0.55–0.60 ms extra at 1,000 rows and 1.77–2.26 ms extra at 8,000 versus the median of the three baseline copies. Each fully read database grew by one 4 KiB page. Inboxes containing many unread messages will have a larger index.

These results apply only to the local SQLite client and its workload. Message delivery latency still depends on the listener, network, and polling interval.
