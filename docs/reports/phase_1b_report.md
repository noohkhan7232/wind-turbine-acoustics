# Phase 1b — Bandwidth and split verification

## 1. Summary

Matched bandwidth in the CWRU benchmark loader and measured the remaining shortcut on real validation recordings. Expanded the CWRU catalog, verified the completed MIMII archive, and generated real manifests for both datasets. Benchmark training was NOT RUN by design.

## 2. Preflight table and Environment

[Machine-readable verification](../../outputs/phase_1/phase_1b_verification.json).

| Check | Observed |
|---|---|
| Branch and baseline | phase-1-data-foundation, clean at 4688947 |
| Tooling commit | fb67bd1 |
| Runtime | Linux WSL2 x86-64, Python 3.12.16, pinned dev image |
| Packages | NumPy 2.1.3, SciPy 1.17.0, scikit-learn 1.8.0, librosa 0.11.0, SoundFile 0.14.0, Torch 2.6.0+cpu, pytest 9.1.0 |
| Raw archives | CWRU 245,116,414 bytes. MIMII 6,915,951,837 bytes. |
| Disk before extraction | D: 29,433,307,136 bytes free |
| CPU | 12th Gen Intel Core i3-1215U, one logical CPU visible to the preparation container |
| GPU training | NOT RUN. Outside scope. |

## 3. Tasks table

| Task | Status | Evidence |
|---|---|---|
| Bandwidth matching | DONE | scripts/prepare_benchmarks.py and synthetic regression using the original and fixed routes |
| Real shortcut diagnostic | DONE | [Recorded predictions and validation feature values](../../outputs/phase_1/cwru_shortcut_diagnostic.json) |
| CWRU expansion | DONE | Verified mirror archive and official ID mapping, 40 extracted recordings |
| CWRU manifests | DONE | [standard](../../data/splits/cwru_standard.json), [four load folds](../../data/splits/cwru_leave_one_load_out.json), [severity](../../data/splits/cwru_hard_severity.json) |
| MIMII manifests | DONE | [per ID](../../data/splits/mimii_standard_per_id.json), [cross ID](../../data/splits/mimii_hard_cross_id.json) |
| Statistics, tests and checksums | DONE | [statistics](../../outputs/phase_1/dataset_stats.json), [test evidence](../../outputs/phase_1/phase_1b_verification.json), [digests](../../outputs/phase_1/MANIFEST.sha256) |

## 4. Commands run

Run from the repository root in PowerShell with the pinned dev image. The full test command ran against the unchanged checkout before edits and again after the changes. All raw data are ignored by Git.

```powershell
$repo=(Get-Location).Path
docker run --rm --read-only --tmpfs /tmp -v ($repo + ':/app:ro') -e PYTHONPATH=src:scripts -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -e NUMBA_CACHE_DIR=/home/app/numba enterprise-digital-twin:dev pytest tests/ -q
python -B scripts/download_datasets.py --cwru --archive data/raw/cwru/cwru.zip.part
python -B scripts/download_datasets.py --mimii --archive data/raw/mimii/6_dB_valve.zip.part
docker run --rm --read-only --tmpfs /tmp -v ($repo + ':/app:ro') -v ($repo + '/outputs/phase_1:/evidence') -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e NUMBA_CACHE_DIR=/home/app/numba --entrypoint bash enterprise-digital-twin:dev -ec 'python scripts/check_cwru_shortcut.py --seed 42 >/home/app/diagnostic.json; cp /home/app/diagnostic.json /evidence/cwru_shortcut_diagnostic.json'
docker run --rm --read-only --tmpfs /tmp -v ($repo + ':/app:ro') -v ($repo + '/data/splits:/splits') -v ($repo + '/outputs/phase_1:/evidence') -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e NUMBA_CACHE_DIR=/home/app/numba --entrypoint bash enterprise-digital-twin:dev -ec 'python scripts/prepare_benchmarks.py cwru --seed 42 --splits-dir /splits >/home/app/cwru.json; echo CWRU-complete; python scripts/prepare_benchmarks.py mimii --machine valve --snr-db 6 --seed 42 --splits-dir /splits >/home/app/mimii.json; python -c "import json; from pathlib import Path; a=json.loads(Path(\"/home/app/cwru.json\").read_text()); a.update(json.loads(Path(\"/home/app/mimii.json\").read_text())); Path(\"/evidence/dataset_stats.json\").write_text(json.dumps(a, indent=2, sort_keys=True)+chr(10))"; echo MIMII-complete'
```

```text
8393 passed, 18 skipped, 44 warnings in 348.13s
cwru: verified archive and extracted 40 recordings
mimii: verified archive and extracted 4170 recordings
14 passed in 43.76s
8396 passed, 18 skipped, 44 warnings in 308.26s
CWRU-complete
MIMII-complete
```

## 5. Results

### Shortcut diagnostic on real validation recordings

[Diagnostic JSON, including class balances, confusion matrices and observed features](../../outputs/phase_1/cwru_shortcut_diagnostic.json). All scores are at recording level. The probe averages features over each recording's windows, fits on the same train recordings before and after, and evaluates only validation. Balanced binary chance is 50%. The band feature is the fraction of energy above 5.5 kHz with a 1e-12 numerical floor and a depth-one tree. Centroid and 85%-rolloff use standardized logistic regression. No test records are used for either fit or scoring.

| Features | Before accuracy | Before balanced accuracy | After accuracy | After balanced accuracy |
|---|---:|---:|---:|---:|
| Above 5.5 kHz only | 100% | 100% | 90% | 50% |
| Centroid and rolloff | 100% | 100% | 100% | 100% |

The above-cutoff-only probe returned to chance. Its 90% ordinary accuracy after filtering comes from predicting the majority class for all ten recordings. The post-fix fractions of the normal and fault recordings are both around 1e-14. Centroid and rolloff retain separation within the common band. The normal validation recording's centroid was about 2,225 Hz versus 2,511–3,232 Hz for faults, and its rolloff was 4,261 Hz versus 3,200–3,732 Hz for faults. That excludes above-cutoff energy as the sole explanation, but this single normal recording cannot distinguish fault physics from collection differences.

### Independent recordings per split

“Independent recordings” here counts distinct recording files after checking path and SHA-256 overlap. Shared rig, load, machine ID or other conditions can correlate those files further. [Recording, class and window counts](../../outputs/phase_1/dataset_stats.md) and [machine-readable statistics](../../outputs/phase_1/dataset_stats.json).

| Protocol | Train | Validation | Test |
|---|---:|---:|---:|
| CWRU standard | 20 | 10 | 10 |
| CWRU leave-one-load-out, test 0 HP | 20 | 10 | 10 |
| CWRU leave-one-load-out, test 1 HP | 20 | 10 | 10 |
| CWRU leave-one-load-out, test 2 HP | 20 | 10 | 10 |
| CWRU leave-one-load-out, test 3 HP | 20 | 10 | 10 |
| CWRU 0.021-inch holdout | 14 | 7 | 4 |
| MIMII per-ID | 2,582 | — | 1,588 |
| MIMII per-ID, id_00 | 693 | — | 417 |
| MIMII per-ID, id_02 | 495 | — | 333 |
| MIMII per-ID, id_04 | 700 | — | 420 |
| MIMII per-ID, id_06 | 694 | — | 418 |
| MIMII cross-ID | 1,948 | 1,112 | 1,110 |

## 6. Claims vs Evidence table

| Claim | Evidence and boundary |
|---|---|
| The upper-band shortcut was suppressed | Polyphase anti-alias resampling puts both native rates on the 12 kHz grid before conversion to 22,050 Hz. A projection of each complete window removes finite-window residuals above 5.5 kHz. Synthetic regression checks both classes and the diagnostic measures suppression on real files. |
| CWRU severity is genuinely held out | 3 HP test files contain 0.021-inch faults and a normal control. Training and validation contain no 0.021-inch faults or 3 HP files. Crossed load/severity cells are listed as exclusions. |
| Standard MIMII is a within-ID evaluation | Each ID has a seeded 70% normal-only train partition. The remaining normal files and all abnormal files enter that ID's test partition. Separate normalization parameters for each ID are fitted only on that ID's training data. |
| Hard MIMII uses disjoint IDs | The existing train/validation/test ID allocation is retained. Its mixed training labels do not constitute a normal-only baseline. |
| File counts are auditable | Manifests record file paths and SHA-256, class counts, window count per file, groups and shared factors. A separate check validated emitted membership, counts, disjointness and train normalization sample counts. |

## 7. Test suite: before vs after

| Run | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Before | 8,393 | 0 | 18 |
| After | 8,396 | 0 | 18 |

## 8. Deviations from this prompt and why

The old validation/test load-swap manifest was superseded by the explicit severity holdout. Both real MIMII manifests were generated after correcting the downloader pin to MD5 fe5fb7c337cd701b1d31dc641e621892. The previous pin was the publisher checksum of the 0 dB valve archive. The 6 dB file matched the checksum published for that exact filename.

## 9. Known issues, risks, limitations

CWRU uses one physical rig. The severity test has only one file per class and one held-out load. The load folds and standard split also contain only one normal test recording each. Multiple model-input windows from a file do not increase the number of independent units. With only four files in the severity test, a single misclassification changes ordinary accuracy by 25 percentage points. The lone normal test file cannot support a stable false-positive estimate. The load folds reuse training recordings and share one rig. The standard split and load folds also share the set of fault diameters across splits. MIMII files likewise share a machine type and SNR, and cross-ID evaluation has only one held-out machine ID. Report whole-recording or machine-level outcomes with denominators and protocol details before making any generalization claims.

CWRU identifiers follow the published 0.007, 0.014 and 0.021 inch centered drive-end rows and the normal baseline catalog. The mirror record does not specify a license in its metadata. Review redistribution terms before sharing raw recordings. [Official fault catalog](https://engineering.case.edu/bearingdatacenter/12k-drive-end-bearing-fault-data), [normal catalog](https://engineering.case.edu/bearingdatacenter/normal-baseline-data), [checksum-published mirror](https://zenodo.org/records/7457149).

MIMII valve at +6 dB was verified and extracted from the [original MIMII release (CC BY-SA 4.0)](https://doi.org/10.5281/zenodo.3384388). The within-ID split uses a comparable training-label protocol and independently seeded file assignments.

## 10. Files created/modified

| File | Change |
|---|---|
| scripts/prepare_benchmarks.py | Match CWRU bandwidth, map official recording IDs, and emit verified split metadata. |
| scripts/download_datasets.py | Use the publisher checksum for the +6 dB valve archive. |
| scripts/check_cwru_shortcut.py | Fit and score the recording-level before/after diagnostic. |
| tests/test_prepare_benchmarks.py | Exercise bandwidth parity and new load, severity and machine-ID split rules. |
| data/splits/cwru_hard.json | Remove the load-swap protocol superseded by the severity holdout. |
| data/splits/cwru_standard.json | Regenerate the standard load split for 40 recordings. |
| data/splits/cwru_leave_one_load_out.json | Materialize four held-load folds. |
| data/splits/cwru_hard_severity.json | Materialize the joint severity and load holdout. |
| data/splits/mimii_standard_per_id.json | Materialize normal-only within-ID training and mixed test sets. |
| data/splits/mimii_hard_cross_id.json | Materialize the disjoint whole-ID split. |
| outputs/phase_1/cwru_shortcut_diagnostic.json | Preserve real scores, confusion matrices and validation features. |
| outputs/phase_1/dataset_stats.json and dataset_stats.md | Record real class, recording, window and duration counts. |
| outputs/phase_1/phase_1b_verification.json | Record archive, test environment and real manifest verification. |
| outputs/phase_1/MANIFEST.sha256 | Verify checksummed splits and evidence files. |
| docs/reports/phase_1b_report.md | Summarize the protocol, diagnostics and limits. |

The diff against the starting commit, excluding this report.

```text
 data/splits/cwru_hard.json                    |   206 -
 data/splits/cwru_hard_severity.json           |   344 +
 data/splits/cwru_leave_one_load_out.json      |  1793 ++
 data/splits/cwru_standard.json                |   350 +-
 data/splits/mimii_hard_cross_id.json          | 37611 +++++++++++++++++++++++
 data/splits/mimii_standard_per_id.json        | 37759 ++++++++++++++++++++++++
 outputs/phase_1/MANIFEST.sha256               |    13 +-
 outputs/phase_1/cwru_shortcut_diagnostic.json |   254 +
 outputs/phase_1/dataset_stats.json            |   794 +-
 outputs/phase_1/dataset_stats.md              |    45 +-
 outputs/phase_1/phase_1b_verification.json    |    71 +
 scripts/check_cwru_shortcut.py                |    98 +
 scripts/download_datasets.py                  |     2 +-
 scripts/prepare_benchmarks.py                 |   242 +-
 tests/test_prepare_benchmarks.py              |    65 +
 15 files changed, 79258 insertions(+), 389 deletions(-)
```

## 11. Manual steps required from the human

None for the checked local datasets. A second checkout needs the same publisher archives or verified extracted data. Use the exact commands in section 4. The reports and split metadata exclude raw recordings. Use the recorded digests when handing off.

## 12. Acceptance checklist

- [x] Bandwidth fix implemented, documented and tested.
- [x] Real before/after shortcut diagnostic reported with residual separation disclosed.
- [x] Expanded CWRU recordings verified and explicitly mapped.
- [x] Standard, leave-one-load-out and severity manifests generated with shared factors.
- [x] Both real MIMII manifests generated.
- [x] Before and after test suites green and SHA-256 manifest updated and verified.
