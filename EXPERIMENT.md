# Development pilot, v0.1.0

## Scope and provenance

One ChatGPT coding session produced eight Python functions and companion tests for four tasks, then wrote the evaluation checks. The assistant generated two approaches per task with the goal of solving it correctly. The original four manually seeded proposal examples are excluded from this sample. There were no eight independent model calls, independent human labels or blind review. This is an exploratory demonstration of a workflow.

[Task specification](pilot/TASKS.md), [frozen candidates](pilot/candidates.py), [SHA-256 record](pilot/snapshot.json) and [additional cases](verislam/checks.py) are included. The digest normalizes CRLF to LF. It guards against file drift, not edits to the manifest itself. Reproduction here means running fixed code. A new generation could differ.

## Results

Each companion input was shared by both functions for its task. The same is true of the four extra inputs per task. The unit of observation is a function on one input. Thirty-two additional checks use sixteen distinct inputs.

| Task | Companion passes | Extra passes | Extra mismatches |
| --- | ---: | ---: | ---: |
| Rigid alignment | 2/2 | 8/8 | 0 |
| World camera center | 2/2 | 8/8 | 0 |
| Timestamp matching | 2/2 | 4/8 | 4 |
| Position error | 2/2 | 8/8 | 0 |
| Total | 8/8 | 28/32 | 4 |

No inconclusive results occurred. Both matchers shared both failures. The four mismatches are repeated observations of two edge cases with a common numerical cause. They do not measure the prevalence of AI errors or the effectiveness of an AI review agent. See [full record](results/pilot.json).

1. The decimal difference between 1.01 and 1.00 is exactly 0.01 seconds. Binary subtraction produced 0.010000000000000009. A direct comparison to the inclusive limit omitted the pair.
2. An estimate at 0.20 is equidistant from 0.10 and 0.30. Binary subtraction made the later time appear closer. Both functions picked reference index 1 instead of 0.

## Follow-up designed after observing the failures

The [replacement](verislam/core.py) uses exact fractions of decimal values. For a finite check, we used all 31 nonempty subsets of 0, 0.1, 0.2, 0.3 and 0.4 seconds for each side, with 0, 0.1 or 0.2 seconds of tolerance. The [oracle](pilot/repair.py) scans unused integer ticks in estimate order. Each mismatch counts once per complete input, even if several pairs differ.

Each original function disagreed with the oracle on 230 of 2,883 configurations. The replacement agreed on all 2,883 and passed the four matching probes. These configurations overlap and are specific to the chosen protocol. [Repair record](results/repair.json).

The [impact script](pilot/impact.py) holds the rigid solver fixed. The six reference positions are the positive and negative coordinate unit vectors. The first estimated position has a 0.36 m x displacement and a 0.01 s time offset. The other five are exact. Dropping the first pair gives zero error. With all six, the optimal rotation is identity by symmetry and the best translation removes 0.06 m from each x coordinate. The residuals are 0.30 m once and 0.06 m five times. Their RMS is 0.134164079 m. This deliberately sensitive example illustrates a consequence, not a field measurement. [Impact record](results/impact.json) and [example comparison](results/compare.json).

## Replay and limits

Local validation used CPython 3.11.4 with NumPy 1.26.4 and CPython 3.12.16 with NumPy 2.3.5 on Windows. Both produced the same pilot outcomes. Unit tests compare the grid and six-position calculation to archived JSON. A matching replay includes the expected failures. No external benchmark sequences, upstream repository fixes or user studies were performed.

A future evaluation should use independently authored hidden tests, fresh model sessions, a fixed comparison budget and separate labels for valid edits and defects. These development cases should remain outside that evaluation.
