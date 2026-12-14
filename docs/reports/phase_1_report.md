# Phase 1 — Audit, environment and dataset foundation

## 1. Summary

Audited the repository and verified the pinned dev environment. Prepared two real CWRU load holdouts with recording hashes and train-only normalization. Real MIMII preparation is blocked by an incomplete archive transfer. No benchmark model was trained.

## 2. Preflight table and Environment

[Verification data](../../outputs/phase_1/run_verification.json).

| Check | Observed |
|---|---|
| Git before work | Clean at a8bb3ff, fix/ci-dependencies |
| Working branch and tooling commit | phase-1-data-foundation, d8db951 |
| OS and Python | Windows 11, host Python 3.12.6. Linux dev image Python 3.12.16. |
| Compute | Intel Core i3-1215U, 8 logical CPUs. Host Torch reported CUDA unavailable. Windows CIM GPU inventory was denied and nvidia-smi was unavailable. |
| Free disk | C: 45,321,908,224 bytes. D: 36,664,737,792 bytes. |
| Internet | PyPI, CWRU Data Center and the MIMII Zenodo record each returned HTTP 200. A bounded MIMII archive probe returned HTTP 206. |
| Host imports | Torch 2.5.1+cpu and librosa 0.11.0 |
| Dev image imports | Torch 2.6.0+cpu, NumPy 2.1.3, SciPy 1.17.0, librosa 0.11.0, SoundFile 0.14.0, pytest 9.1.0, PyYAML 6.0.3 |
| Raw data at preflight | Both requested raw directories absent |

Torch-dependent tests cover model forwards, ONNX exports, checkpoints, the training-loop fixture, and data loading. Audio dependencies are exercised by preprocessing and benchmark loader tests. Both suites ran in the pinned environment. The existing suite exercises training-loop unit fixtures; no benchmark training was performed.

## 3. Tasks table

| Task | Status | Evidence |
|---|---|---|
| Repository audit | DONE | [Inventory, claims and broken links](repo_audit.md), within the stated audit scope |
| Environment and baseline | DONE | Existing pinned requirements hierarchy, dev Dockerfile, and baseline results below |
| Acquisition | PARTIAL | CWRU archive verified. MIMII HTTP transfer incomplete. |
| Loaders | PARTIAL | CWRU real-data run completed. MIMII loader verified with synthetic unit fixtures only. |
| Manifests | PARTIAL | [Standard](../../data/splits/cwru_standard.json) and [hard](../../data/splits/cwru_hard.json) produced. MIMII BLOCKED. |
| Protocol tests | DONE | tests/test_prepare_benchmarks.py |
| Real statistics | PARTIAL | [CWRU statistics](../../outputs/phase_1/dataset_stats.md); MIMII BLOCKED |

## 4. Commands run

PowerShell from the repo root. Use the dev image built at baseline revision a8bb3ff from deployment/docker/Dockerfile.dev and the checked-in requirements. To recreate it, run `docker build -f deployment/docker/Dockerfile.dev -t enterprise-digital-twin:dev .` at the baseline revision. The post-change run mounts the current checkout.

```powershell
docker run --rm --name edt-data-baseline --read-only --tmpfs /tmp -e PYTHONPATH=src:scripts -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 enterprise-digital-twin:dev pytest tests/ -q
docker run --rm -e PYTHONPATH=src:scripts enterprise-digital-twin:dev pytest tests/ --collect-only -q
$repo = (Get-Location).Path
docker run --rm --name edt-data-verified --read-only --tmpfs /tmp -v ($repo + ':/app:ro') -e PYTHONPATH=src:scripts -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -e NUMBA_CACHE_DIR=/home/app/numba enterprise-digital-twin:dev pytest tests/ -q
docker run --rm --read-only --tmpfs /tmp -v ($repo + ':/app:ro') -e PYTHONPATH=src:scripts -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 enterprise-digital-twin:dev pytest tests/test_prepare_benchmarks.py -q
```

```powershell
New-Item -ItemType Directory -Force data/raw/cwru | Out-Null
curl.exe --fail --location --silent --show-error --max-time 180 --output 'data/raw/cwru/cwru.zip.part' --write-out 'HTTP %{http_code}; downloaded %{size_download} bytes\n' 'https://zenodo.org/records/7457149/files/cwru.zip?download=1'
Get-FileHash data/raw/cwru/cwru.zip.part -Algorithm MD5
python -B scripts/download_datasets.py --cwru --archive data/raw/cwru/cwru.zip.part
$repo = (Get-Location).Path
$result = docker run --rm --read-only --tmpfs /tmp -v ($repo + ':/app:ro') -v ($repo + '/data/splits:/splits') -e NUMBA_CACHE_DIR=/home/app/numba -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 --entrypoint python enterprise-digital-twin:dev scripts/prepare_benchmarks.py cwru --seed 42 --splits-dir /splits
if ($LASTEXITCODE) { exit $LASTEXITCODE }
[IO.File]::WriteAllText("$repo/outputs/phase_1/dataset_stats.json", ($result -join [char]10) + [char]10)
New-Item -ItemType Directory -Force data/raw/mimii | Out-Null
curl.exe --fail --location --silent --show-error --max-time 420 --output 'data/raw/mimii/6_dB_valve.zip.part' --write-out 'HTTP %{http_code}; downloaded %{size_download} bytes\n' 'https://zenodo.org/records/3384388/files/6_dB_valve.zip?download=1&full=1'
python -B scripts/prepare_benchmarks.py mimii --machine valve --snr-db 6 --seed 42
```

An initial Windows-host CWRU preparation was stopped after the pinned Docker run succeeded. The original Docker stats capture used Set-Content and a subsequent LF conversion. The WriteAllText line above writes the same canonical bytes directly.

```text
8382 passed, 18 skipped, 44 warnings in 172.27s
8400 tests collected in 37.52s
HTTP 200; downloaded 245116414 bytes
cwru: verified archive and extracted 16 recordings
11 passed in 21.51s
curl: (28) Operation timed out after 420001 milliseconds with 1070982412 out of 6915951837 bytes received
Dataset preparation failed: No MIMII WAV files under data\raw\mimii\valve/id_XX/{normal,abnormal}
Both manifests and statistics reproduced byte-for-byte
8393 passed, 18 skipped, 44 warnings in 421.18s (0:07:01)
```

## 5. Results

| Result | Evidence |
|---|---|
| Real CWRU class balance, sample rates, durations and window counts | [Measured table](../../outputs/phase_1/dataset_stats.md) and [JSON](../../outputs/phase_1/dataset_stats.json) |
| Repository counts and test results | [Audit JSON](../../outputs/phase_1/repo_audit.json) and [verification JSON](../../outputs/phase_1/run_verification.json) |
| Real MIMII statistics | NOT RUN. [Transfer evidence](../../outputs/phase_1/run_verification.json) |

## 6. Claims vs Evidence table

| Claim | Evidence |
|---|---|
| The capability layers have source implementations | The [audit](repo_audit.md) identifies implementation modules and corresponding tests. |
| CWRU files and loads are disjoint within each protocol | Validated during real manifest generation, then regenerated and byte-compared. |
| Normalization is fit on train only | Recorded training sample counts and population moments. A synthetic test changes the held-out waveform and verifies unchanged moments. |
| MIMII holding out complete machine IDs works | Verified on synthetic fixtures. Real MIMII is NOT RUN. |

## 7. Test suite: before vs after

[Test evidence](../../outputs/phase_1/run_verification.json).

| Run | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Before | 8,382 | 0 | 18 |
| After | 8,393 | 0 | 18 |

## 8. Deviations from this prompt and why

- The user approved dataset-specific grouping. CWRU shares one rig and MIMII would share one machine type and SNR. The protocols do not establish transfer across those shared factors.
- This request explicitly names report and evidence paths, so those outputs are included. Raw archives and recordings stay ignored.
- The MIMII transfer reached the bounded timeout. The partial file is available for resume and no MIMII manifest or statistics were emitted.

## 9. Known issues, risks, limitations

CWRU uses drive-end acceleration. Normal IDs 97–100 use 48 kHz. Inner-race, ball, and centered outer-race fault IDs use 12 kHz for this subset. All signals are resampled to the config rate and cut into complete, nonoverlapping one-second windows. Incomplete tails are dropped. The acquisition-rate difference is associated with the normal label and may leave a classification shortcut after resampling. The standard and hard manifests have the same training loads and swap validation and test loads. They are not independent replications.

MIMII preparation selects the first microphone channel and uses the configured clip duration. Keep SNR archives separate because differently mixed recordings can share original audio without sharing a file hash. No real MIMII WAV was available to verify.

Cite the [CWRU Bearing Data Center](https://engineering.case.edu/bearingdatacenter/welcome), [normal catalog](https://engineering.case.edu/bearingdatacenter/normal-baseline-data), [fault catalog](https://engineering.case.edu/bearingdatacenter/12k-drive-end-bearing-fault-data), and [mirror archive](https://doi.org/10.5281/zenodo.7457149). The mirror API license field was blank. Confirm raw CWRU redistribution terms independently. For MIMII cite [Purohit et al., original dataset, CC BY-SA 4.0](https://doi.org/10.5281/zenodo.3384388).

## 10. Files created/modified

```
.gitattributes                        |   2 +
 data/splits/cwru_hard.json            | 206 ++++++++++++++++++++++++++++++
 data/splits/cwru_standard.json        | 206 ++++++++++++++++++++++++++++++
 docs/reports/repo_audit.md            |  48 +++++++
 outputs/phase_1/MANIFEST.sha256       |   6 +
 outputs/phase_1/dataset_stats.json    | 144 +++++++++++++++++++++
 outputs/phase_1/dataset_stats.md      |  12 ++
 outputs/phase_1/repo_audit.json       | 105 ++++++++++++++++
 outputs/phase_1/run_verification.json |  73 +++++++++++
 scripts/download_datasets.py          | 147 ++++++++++++++--------
 scripts/prepare_benchmarks.py         | 227 ++++++++++++++++++++++++++++++++++
 tests/test_prepare_benchmarks.py      |  98 +++++++++++++++
 12 files changed, 1219 insertions(+), 55 deletions(-)
```

This report is also added.

## 11. Manual steps required from the human

Resume the valve archive, or obtain the complete archive at the [Zenodo record](https://zenodo.org/records/3384388) if resume fails. The downloader refuses a checksum mismatch and verifies MD5 178478eb0d11c79080a35562bfdeee71 before extracting.

```powershell
curl.exe --fail --location --continue-at - --output 'data/raw/mimii/6_dB_valve.zip.part' 'https://zenodo.org/records/3384388/files/6_dB_valve.zip?download=1&full=1'
if ($LASTEXITCODE) { exit $LASTEXITCODE }
python -B scripts/download_datasets.py --mimii --archive data/raw/mimii/6_dB_valve.zip.part
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$repo = (Get-Location).Path
$result = docker run --rm --read-only --tmpfs /tmp -v ($repo + ':/app:ro') -v ($repo + '/data/splits:/splits') -e NUMBA_CACHE_DIR=/home/app/numba -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 --entrypoint python enterprise-digital-twin:dev scripts/prepare_benchmarks.py mimii --machine valve --snr-db 6 --seed 42 --splits-dir /splits
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$all = Get-Content outputs/phase_1/dataset_stats.json -Raw | ConvertFrom-Json -AsHashtable
$all['mimii_machine'] = (($result -join [char]10) | ConvertFrom-Json -AsHashtable)['mimii_machine']
$all | ConvertTo-Json -Depth 15 | Set-Content -Encoding utf8 outputs/phase_1/dataset_stats.json
```

Add the verified rows to the statistics table and regenerate the SHA-256 manifest before sharing. The exact command is below.

```powershell
@'
from hashlib import sha256
from pathlib import Path
target = Path("outputs/phase_1/MANIFEST.sha256")
files = sorted([p for p in target.parent.iterdir() if p.is_file() and p != target]
               + list(Path("data/splits").glob("*.json")))
target.write_bytes("".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.as_posix()}\n"
                           for p in files).encode())
'@ | python -B -
```

## 12. Acceptance checklist

- [x] Preflight table produced before heavy work.
- [ ] Every README/docs claim exhaustively verified. The audit gives findings for inspected claims and enumerates missing inline targets within the stated scope.
- [x] Full suite before and after, with recorded totals.
- [x] CWRU loaded end to end. MIMII explicitly blocked with manual steps.
- [ ] Three real split manifests. Both CWRU manifests exist. MIMII is blocked.
- [x] Overlap, determinism, class counts, sample rates and train-only fit tests passed.
- [x] Dataset statistics use verified real data only.
- [x] Report and SHA-256 manifest produced and verified.

HANDOFF: phase_1_report.md, repo_audit.md, outputs/phase_1/*, data/splits/*.json.
