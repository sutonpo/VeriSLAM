# VeriSLAM

**Would your revised scoring script give the same path the same score?**

VeriSLAM is a CPU-only Python prototype for checking camera trajectory evaluation code. It tests small Python functions against known answers and compares TUM-format trajectory exports under one declared scoring protocol.

![Measured TUM ground-truth camera path and two depth timestamps with matching errors](figures/timing.png)

## TUM RGB-D replay

On **freiburg1_desk**, two AI-written matchers each made four decisions that differed from an integer reference. A rejected boundary pair accounts for one. An incorrect choice between equally close poses accounts for three because the same tie appears at three tolerances. The exact matcher agreed on all 9,105 decisions. This experiment checks the scoring code, without estimating a trajectory from images.

![Per original matcher, only depth to ground truth differs, once each at 1, 5, 10 and 20 ms. The exact matcher has zero differences.](figures/decisions.png)

[Protocol and limitations](ROUND2.md) · [Measurements](results/tum_desk.json) · [Linux replay](https://github.com/sutonpo/VeriSLAM/actions/runs/51977817423) · [Local Qwen review](ROUND2.md#optional-local-qwen-review)

The trajectory is an XY projection of the recorded camera positions in the [TUM RGB-D benchmark](https://doi.org/10.1109/IROS.2012.6385773), J. Sturm et al. (2012). Row numbers start at zero. To redraw both figures after fetching the text files below, install Matplotlib 3.8 or later and run `python -m validation.figures local/fr1_desk`.

## Why a missed pair matters

In a six-pose **synthetic** example, two AI-written timestamp matchers dropped the only inaccurate pose. Their five remaining pairs gave 0.000 m position RMSE. Honoring the inclusive time limit retained all six and gave 0.134 m. [Inspect the recorded pairs](results/impact.json) or replay them below.

## Quick start

Use Python 3.11 or 3.12. From the repository root, preferably in a virtual environment, run

```sh
python -m pip install -r requirements.txt
python -m pilot.run --verify
python -m pilot.impact
python -m pilot.repair
python -m unittest discover -s tests -v
```

Only NumPy is needed. Once installed, the commands work offline without model weights, credentials, network services or a GPU. The replay imports stored AI-generated code. No model is called. See [generation record](pilot/TASKS.md) and [study design](EXPERIMENT.md). The expected four disagreements belong to the original candidates. A successful replay means the record was reproduced.

## Reproduce the TUM test

From the checkout, install requirements as above. Use the three text files from the official sequence or run the optional mirror download below. The download checks hashes and requires a new destination. Skip it if you already have the files.

```sh
python -m validation.fetch local/fr1_desk
python -m validation.tum local/fr1_desk --verify
```

This experiment uses real frame times and true positions. It does not process image pixels or estimate a new camera trajectory. See [round two](ROUND2.md) for the optional local model review.

## Check your own code

```sh
python -m verislam audit match verislam.core:match
python -m verislam audit match pilot.candidates:match_linear
```

The first command should return 0. The second intentionally runs the original failing implementation and returns 1. To test a new implementation, place a Python module in the current directory and use its import path and function name, for example `python -m verislam audit match my_module:associate`. **Only import trusted code.** The audit command executes the module in your Python process and provides no sandbox. To use the package from elsewhere, install with `python -m pip install .` and run `verislam`. Keep the checkout for the separate pilot scripts and example data.

| Task | Callable | Required result |
| --- | --- | --- |
| rigid | fn(estimate_xyz, reference_xyz) | Scalar RMSE after proper rigid alignment, no scale fitting |
| center | fn(q_xyzw, translation) | World camera center for world-to-camera pose |
| match | fn(reference_times, estimate_times, tolerance) | List of zero-based (reference, estimate) pairs in estimate order |
| error | fn(xyz_a, xyz_b) | Scalar unaligned position RMSE, one distance per pair |

Inputs are Python lists. Return numeric arrays, lists or scalars as appropriate. Shape must match. Pair indices must match exactly. Other checks use absolute and relative tolerance 1e-9. An exception or nonfinite value is inconclusive. [Edit the case catalog](verislam/checks.py) to extend a task. Preserve the archived version for reproducibility.

## Compare two exports

```sh
python -m verislam compare examples/reference.txt examples/baseline.txt examples/candidate.txt --mode se3 --tolerance 0.01
```

This outputs a JSON report with the matched times, counts, position RMSE and fitted scale. Positive delta means the candidate has higher error. Add `--max-increase 0.05` to flag an increase over 5 cm in CI. On these example files the threshold should trigger exit 1. Without a threshold, comparable outputs return 0 even if the score increased.

* Input is TUM text in seconds and metres, one pose per row in the order `timestamp tx ty tz qx qy qz qw`. Timestamps must strictly increase. Blank lines and # comments are accepted. Only translations enter the score. Supply camera centers in a consistent convention. At least three non-collinear matched poses are required.
* Each estimate takes the nearest unused reference within the inclusive tolerance. Equal distances favor the earlier time. The matcher reads decimal text exactly. If using floats, it compares their shortest round-trip decimal representations. It cannot recover digits previously lost to rounding. This greedy protocol does not maximize global matches.
* SE(3) preserves scale. Sim(3) additionally fits a positive scale. The other fit is shown only as a sensitivity check. The two input exports are aligned separately to the same reference. A changed list of paired times yields `review_pairing` and a null delta. Check coverage even when the lists agree.
* Exit codes are 0 for a pass or comparable data, 1 for a mismatch, regression or changed pairing, and 2 for inconclusive or invalid input. Command-line syntax errors use standard argparse output.
* v0.2 is aimed at small review fixtures. Deleting elements from the sorted list can take quadratic time on long streams. The tool has no built-in model agent, full repository runner or live SLAM adapters.

## Development

The included GitHub Actions workflow runs the replay and tests on Linux when enabled in a repository. The initial local runs were on Windows. Please describe any new convention, include a minimal example with an independently derived expected value and run the test suite before proposing a change. Do not attach private trajectories.

Code is available under the [MIT License](LICENSE). Original documentation and example data, including the recorded results, are available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Attribute the VeriSLAM contributors and indicate modifications.
