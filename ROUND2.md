# Round two · TUM RGB-D timestamp association

## Data and scope

We used [TUM RGB-D, freiburg1_desk](https://webshare.cvg.cit.tum.de/g/rgbd/dataset/) from a [public mirror](https://huggingface.co/datasets/voviktyl/TUM_RGBD-SLAM/tree/main/rgbd_dataset_freiburg1_desk). Credit to J. Sturm and colleagues, [A Benchmark for the Evaluation of RGB-D SLAM Systems](https://doi.org/10.1109/IROS.2012.6385773), IROS 2012.

The run used 2,335 motion-capture poses, 613 RGB frame times and 595 depth frame times. Numeric hashes in [the archive](results/tum_desk.json) omit comments, filenames and redundant whitespace. We reconstructed the numeric rows from the mirror's public text views, checked row counts and monotonicity, and did not redistribute dataset files. To replay using downloaded text files, see [the README](README.md).

The unit is one query timestamp under one stream and tolerance setting. This is a test of the evaluation software. There is no image inference, training, proprietary SLAM code or new estimate of a robot path.

## Protocol

The fixed functions in [the pilot](pilot/candidates.py) used binary floating-point arithmetic. The production matcher uses exact rational differences. For this follow-up Codex implemented a separate exhaustive NumPy scan in integer microseconds without calling the production matcher. The same assistant knew the pilot results. This checks implementation agreement, not independence of investigators or models.

Process queries in time order. Use the nearest unused reference within the inclusive limit. Prefer the earlier reference on ties. These are explicit study choices. Other benchmarks can use different rules. The reference is not an assertion that any other pairing convention is invalid.

## Recorded times, without injected perturbations

Each cell gives the number of different decisions per original matcher. Both original functions had the same counts. The fixed matcher had zero differences in every cell.

| Query to reference | 1 ms | 2 ms | 5 ms | 10 ms | 20 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| RGB to ground truth | 0 | 0 | 0 | 0 | 0 |
| Depth to ground truth | 1 | 0 | 1 | 1 | 1 |
| RGB to depth | 0 | 0 | 0 | 0 | 0 |

* Depth row 44 (zero-based) is exactly 1,000 microseconds from reference row 503. Both original functions excluded it at the 1 ms limit.
* Depth row 402 is exactly 5,000 microseconds from both rows 1697 and 1698. Both functions selected the later pose at 5, 10 and 20 ms. The number of matches stayed the same. Checking only coverage would miss the discrepancy.

These are four disagreements per original implementation among 9,105 query decisions, involving two distinct depth rows. Repeating a frame at several tolerances does not give independent observations. No downstream SLAM accuracy improvement was measured.

## Additional prefiltered TUM subsets

We also separated the RGB and depth columns of eleven local ORB-SLAM3 example association lists, sorted both streams, then reran the same protocol at 20 ms. All three implementations agreed with the integer oracle across 18,520 RGB queries. The inputs are already filtered, include desk and other related sequences and cannot stand in for eleven independent raw-data runs. We did not compare against the original choice of pairs in these lists.

To replicate, point the following command at an [ORB-SLAM3 associations directory](https://github.com/UZ-SLAMLab/ORB_SLAM3/tree/master/Examples/RGB-D/associations). The local checkout used commit b4651408841d1b3e7cbbc19298c992615e983690 of an ORB-SLAM3 Windows fork. The [recorded subset hashes and counts](results/tum_subsets.json) identify the exact timestamp lists. Other distributions may have different files.

```sh
python -m validation.subsets PATH_TO_ASSOCIATIONS --verify
```

## Controlled checks on recorded data

* Subsample every tenth ground-truth pose starting at row 0, then add exactly 10 ms to each query and use a 10 ms limit. Of 234 expected pairs each original matcher retained 224. The exact matcher retained 234. This is a constructed boundary stress test.
* Multiply all recorded xyz values by 1.1. Under optimal rigid alignment the expected position RMSE is 0.1 times the RMS radius about the centroid. Both pilot implementations and the fixed solver returned 0.085594251 m at nine decimal places. A similarity fit removed the known scaling, giving 0 m to the displayed precision. This is a calibration check, not estimate-versus-ground-truth performance.

Both local replays used Windows with Python 3.11 / NumPy 1.26.4 and Python 3.12 / NumPy 2.3.5. The second environment reproduced the saved numeric report.

## Optional local Qwen review

No Qwen result is included. An optional data-only runner asks a locally installed Qwen model to choose a neighbor from four reference times in 12 separate requests. Two items intentionally target the observed failures and ten are fixed comparison items. No answer labels, pilot code or reports enter the prompt. This is a targeted adjudication exercise, not a representative accuracy estimate or a new code generation study.

### Packaged run for an independent model

Use a fresh, clean checkout on the Ollama host. Keep the virtual environment under `.venv` and the data under `local/`. Install the requirements and run the tests as shown in [Quick start](README.md#quick-start). Use the recorded inputs if already present, or fetch them once.

```sh
python -m validation.fetch local/fr1_desk
python -m validation.review local/fr1_desk
```

The runner prefers `qwen38-codex:latest`, then `qwen3.8:27b-q4_K_M`, then a single available local Qwen. Use `--model TAG` to pin another exact installed tag. It verifies the full TUM replay, checks the 12 answers using decimal arithmetic, then sends 12 separate prompts to loopback Ollama. Only the question and response schema reach the model. The first answer counts, including invalid JSON as incorrect. A failed request stops the run. Preserve partial records and report interrupted attempts. The runner refuses to overwrite an existing review directory.

The private file `local/qwen-review/VeriSLAM_Qwen.zip` contains `summary.json`, `responses.jsonl` and `tum_replay.json`. Report the two groups separately and retain the printed ZIP checksum. Do not commit the ZIP. A different model answers the questions, but the items were selected after seeing the errors. The review does not assess whether Qwen can generate a correct matcher.

### Raw JSONL only

For a separate raw run, use your installed local tag and a new output file. Skip this if you used the packaged run.

```sh
python -m validation.qwen local/fr1_desk --model qwen38-codex:latest --output local/qwen.jsonl
```

The script uses the loopback service only, defaults to no publication of outputs, rejects cloud tags and never runs generated code. It records the model digest, first responses and per-item decisions, then prints separate scores for the two groups. Ignore incomplete runs. Keep private files under the ignored local directory.
