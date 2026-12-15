"""Prepare verified benchmark recordings and train-only normalization metadata."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import random
import re
import sys

import numpy as np
from scipy.io import loadmat
from scipy.signal import resample_poly
import soundfile as sf
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.preprocessing.audio_loader import AudioClip, AudioConfig, AudioLoader, CWRULoader

CWRU_LABELS = ("normal", "inner_race", "ball", "outer_race")
MIMII_LABELS = ("normal", "abnormal")
# Official centered drive-end catalog. Each row lists the IDs in load order.
CWRU_FAULT_IDS = {
    "0.007": ((105, 106, 107, 108), (118, 119, 120, 121), (130, 131, 132, 133)),
    "0.014": ((169, 170, 171, 172), (185, 186, 187, 188), (197, 198, 199, 200)),
    "0.021": ((209, 210, 211, 212), (222, 223, 224, 225), (234, 235, 236, 237)),
}
CWRU_COMMON_RATE = 12000
CWRU_CUTOFF_HZ = 5500
HELD_SEVERITY = "0.021"
SPLITS = ("train", "validation", "test")


@dataclass(frozen=True)
class Recording:
    path: str
    group: str
    label: str
    sha256: str
    native_rate: int
    severity_inches: str | None = None


def cwru_catalog() -> dict[str, tuple[str, str, int, str | None]]:
    """Map official recording IDs to label, load, native rate and fault diameter."""
    catalog = {f"{file_id}.mat": ("normal", str(load), 48000, None)
               for load, file_id in enumerate((97, 98, 99, 100))}
    for severity, classes in CWRU_FAULT_IDS.items():
        for label, file_ids in zip(CWRU_LABELS[1:], classes, strict=True):
            for load, file_id in enumerate(file_ids):
                catalog[f"{file_id}.mat"] = (label, str(load), 12000, severity)
    return catalog


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def discover(root: Path, dataset: str, *, machine: str | None = None) -> list[Recording]:
    if dataset == "cwru":
        catalog = cwru_catalog()
        missing = [name for name in catalog if not (root / name).is_file()]
        if missing:
            raise ValueError(f"Missing official CWRU files in {root}: {', '.join(missing)}")
        return [Recording(name, load, label, digest(root / name), rate, severity)
                for name, (label, load, rate, severity) in sorted(catalog.items())]
    if machine is None or not re.fullmatch(r"[a-z]+", machine):
        raise ValueError("Select one MIMII machine type")
    records = []
    for path in sorted((root / machine).glob("*/*/*.wav")):
        machine_id, label = path.parent.parent.name, path.parent.name
        if not re.fullmatch(r"id_\d+", machine_id) or label not in MIMII_LABELS:
            raise ValueError(f"Invalid MIMII recording layout: {path}")
        records.append(Recording(path.relative_to(root).as_posix(), machine_id, label,
                                 digest(path), sf.info(path).samplerate))
    if not records:
        raise ValueError(f"No MIMII WAV files under {root / machine}/id_XX/{{normal,abnormal}}")
    return records


def validate_splits(splits: dict[str, list[Recording]], labels: tuple[str, ...],
                    *, within_id: bool = False) -> None:
    """Reject incomplete class coverage and repeated groups or recordings across splits."""
    seen_groups: set[str] = set()
    seen_hashes: set[str] = set()
    seen_paths: set[str] = set()
    for name, records in splits.items():
        expected = {"normal"} if within_id and name == "train" else set(labels)
        if {record.label for record in records} != expected:
            raise ValueError(f"{name} does not contain exactly the required classes: {labels}")
        groups = {record.group for record in records}
        hashes = {record.sha256 for record in records}
        paths = {record.path for record in records}
        if (not within_id and groups & seen_groups) or hashes & seen_hashes or paths & seen_paths:
            raise ValueError(f"Group or recording overlap in {name}")
        if len(paths) != len(records) or len(hashes) != len(records):
            raise ValueError(f"Duplicate recording in {name}")
        seen_groups.update(groups)
        seen_hashes.update(hashes)
        seen_paths.update(paths)


def _split_mimii_per_id(records: list[Recording], seed: int) -> dict[str, list[Recording]]:
    """Split each machine ID into normal-only training and mixed test files."""
    splits = {"train": [], "test": []}
    rng = random.Random(seed)
    for group in sorted({record.group for record in records}):
        members = [r for r in records if r.group == group]
        normal = sorted((r for r in members if r.label == "normal"), key=lambda r: r.path)
        abnormal = sorted((r for r in members if r.label == "abnormal"), key=lambda r: r.path)
        if len(normal) < 2 or not abnormal:
            raise ValueError(f"{group} needs at least two normal and one abnormal recording")
        rng.shuffle(normal)
        cut = max(1, int(0.7 * len(normal)))
        splits["train"].extend(normal[:cut])
        splits["test"].extend(normal[cut:] + abnormal)
    validate_splits(splits, MIMII_LABELS, within_id=True)
    return splits


def split_recordings(records: list[Recording], protocol: str, seed: int,
                     *, test_load: str | None = None) -> dict[str, list[Recording]]:
    if protocol == "mimii_standard_per_id":
        return _split_mimii_per_id(records, seed)

    labels = MIMII_LABELS if protocol.startswith("mimii_") else CWRU_LABELS
    groups = sorted({record.group for record in records})
    if len(groups) < len(SPLITS):
        raise ValueError("Need at least three distinct groups for train, validation and test")
    random.Random(seed).shuffle(groups)
    if protocol in {"cwru_hard", "cwru_hard_severity"}:
        test_load = "3"
    if test_load is not None:
        groups.remove(test_load)
        groups.append(test_load)
    elif protocol == "cwru_standard" and groups[-1] == "3":
        groups[0], groups[-1] = groups[-1], groups[0]
    assignments = dict(zip(SPLITS, (groups[:-2], groups[-2:-1], groups[-1:])))
    splits = {name: sorted((r for r in records if r.group in group), key=lambda r: r.path)
              for name, group in assignments.items()}
    if protocol == "cwru_hard_severity":
        splits = _hold_out_severity(splits)
    validate_splits(splits, labels)
    return splits


def _hold_out_severity(splits: dict[str, list[Recording]]) -> dict[str, list[Recording]]:
    """Retain only the held severity in test and exclude it from other splits."""
    splits = {name: [r for r in files if r.label == "normal"
                     or (r.severity_inches == HELD_SEVERITY) == (name == "test")]
              for name, files in splits.items()}
    if not any(r.severity_inches == HELD_SEVERITY for r in splits["test"]):
        raise ValueError("The held-out fault severity is missing")
    return splits


def common_band_window(samples: np.ndarray, sample_rate: int) -> np.ndarray:
    """Remove residual stopband energy from a finite model-input window."""
    spectrum = np.fft.rfft(samples)
    spectrum[np.fft.rfftfreq(samples.size, d=1 / sample_rate) > CWRU_CUTOFF_HZ] = 0
    return np.fft.irfft(spectrum, n=samples.size).astype(np.float32)


def load_windows(root: Path, record: Recording, dataset: str, config: AudioConfig,
                 *, match_bandwidth: bool = True):
    """Yield complete nonoverlapping pipeline clips, without per-file normalization."""
    path = root / record.path
    if dataset == "cwru":
        native_rate = record.native_rate
        if native_rate not in (12000, 48000):
            raise ValueError(f"Unsupported CWRU sample rate: {native_rate}")
        samples = CWRULoader._extract_channel(loadmat(path), "_DE_time")
        if samples is None:
            raise ValueError(f"Missing drive-end accelerometer signal in {path}")
        labels = CWRU_LABELS
    else:
        channels, native_rate = sf.read(path, dtype="float32", always_2d=True)
        if native_rate != record.native_rate:
            raise ValueError(f"Sample rate changed in {path}")
        samples = channels[:, 0]
        labels = MIMII_LABELS
    if not samples.size or not np.isfinite(samples).all():
        raise ValueError(f"Empty or nonfinite waveform in {path}")
    signal = samples
    signal_rate = native_rate
    if dataset == "cwru" and match_bandwidth:
        signal = resample_poly(signal, 1, native_rate // CWRU_COMMON_RATE)
        signal_rate = CWRU_COMMON_RATE
    waveform = AudioLoader(config).resample(signal, signal_rate)
    size = config.num_samples
    if size < 1 or len(waveform) < size:
        raise ValueError(f"No complete window in {path} at {config.duration:g} seconds")
    for offset in range(0, len(waveform) - size + 1, size):
        window = waveform[offset:offset + size]
        if dataset == "cwru" and match_bandwidth:
            window = common_band_window(window, config.sample_rate)
        yield AudioClip(window, config.sample_rate, path,
                        labels.index(record.label), record.label, dataset, offset // size,
                        metadata={"group": record.group, "native_rate": native_rate,
                                  "recording_duration_seconds": len(samples) / native_rate})


@dataclass(frozen=True)
class RecordingStats:
    windows: int
    duration: float
    samples: int
    total: float
    squared: float


def measure_recording(root: Path, record: Recording, dataset: str,
                      config: AudioConfig) -> RecordingStats:
    windows = samples = 0
    duration = total = squared = 0.0
    for clip in load_windows(root, record, dataset, config):
        windows += 1
        duration = clip.metadata["recording_duration_seconds"]
        waveform = clip.waveform.astype(np.float64)
        samples += waveform.size
        total += float(waveform.sum())
        squared += float(np.dot(waveform, waveform))
    return RecordingStats(windows, duration, samples, total, squared)


def summarize(root: Path, splits: dict[str, list[Recording]], dataset: str, config: AudioConfig,
              *, measurements: dict[str, RecordingStats] | None = None):
    """Pool recording moments only from the training membership of this split."""
    if measurements is None:
        measurements = {r.path: measure_recording(root, r, dataset, config)
                        for files in splits.values() for r in files}
    stats = {}
    for name, files in splits.items():
        windows: Counter[str] = Counter()
        for record in files:
            windows[record.label] += measurements[record.path].windows
        stats[name] = {
            "independent_recordings": len(files),
            "files_by_class": dict(Counter(r.label for r in files)),
            "native_rates_by_file": dict(Counter(r.native_rate for r in files)),
            "windows_by_class": dict(windows),
            "raw_duration_seconds": math.fsum(measurements[r.path].duration for r in files),
            "windowed_duration_seconds": sum(windows.values()) * config.num_samples / config.sample_rate,
        }
    train = [measurements[r.path] for r in splits["train"]]
    samples = sum(item.samples for item in train)
    if not samples:
        raise ValueError("No training samples for normalization")
    mean = math.fsum(item.total for item in train) / samples
    scale = math.sqrt(max(0.0, math.fsum(item.squared for item in train) / samples - mean ** 2)) or 1.0
    return stats, {"fit_split": "train", "samples": samples, "mean": mean, "scale": scale}


def protocol_manifest(root, records, splits, dataset, config, measurements, *, within_id=False):
    stats, normalization = summarize(root, splits, dataset, config, measurements=measurements)
    manifest = {
        "statistics": stats, "normalization": normalization,
        "splits": {name: [asdict(r) | {"windows": measurements[r.path].windows}
                          for r in files] for name, files in splits.items()},
    }
    excluded = sorted({r.path for r in records} - {r.path for files in splits.values() for r in files})
    if excluded:
        manifest["excluded_recordings"] = excluded
    if within_id:
        manifest["by_machine_id"] = {}
        for machine_id in sorted({r.group for r in records}):
            local = {name: [r for r in files if r.group == machine_id] for name, files in splits.items()}
            local_stats, local_fit = summarize(root, local, dataset, config, measurements=measurements)
            manifest["by_machine_id"][machine_id] = {"statistics": local_stats, "normalization": local_fit}
    return manifest


PROTOCOL_DESCRIPTIONS = {
    "cwru_standard": "Seeded load-disjoint train/validation/test; same assignment as the original standard split.",
    "cwru_leave_one_load_out": "One test load per fold and a separate seeded validation load.",
    "cwru_hard_severity": "Test uses only 0.021-inch faults and normal files at 3 HP. Exclude the crossed cells.",
    "mimii_standard_per_id": "Seeded 70% of normal files per ID train; remaining normal plus all abnormal files test.",
    "mimii_hard_cross_id": "Train, validation and test use disjoint machine IDs.",
}


def _protocol_metadata(
    protocol: str, records: list[Recording], config: AudioConfig, *,
    dataset: str, seed: int, machine: str | None, snr_db: int | None, within_id: bool,
) -> dict:
    """Describe the protocol and its shared acquisition factors."""
    shared = ({"rig": "CWRU test rig", "channel": "drive-end"}
              if dataset == "cwru" else {"machine_type": machine, "snr_db": snr_db})
    if within_id:
        shared["machine_ids"] = sorted({r.group for r in records})
    meta = {
        "dataset": dataset, "protocol": protocol, "seed": seed,
        "group_key": ("motor_load_hp" if dataset == "cwru"
                      else "recording_within_machine_id" if within_id else "machine_id"),
        "shared_factors": shared, "sample_rate": config.sample_rate,
        "window_seconds": config.duration, "description": PROTOCOL_DESCRIPTIONS[protocol],
        "labels": list(CWRU_LABELS if dataset == "cwru" else MIMII_LABELS),
    }
    if dataset == "cwru":
        meta["bandwidth"] = {"common_rate_hz": CWRU_COMMON_RATE, "cutoff_hz": CWRU_CUTOFF_HZ}
    return meta


def _build_manifests(
    args: argparse.Namespace, root: Path, records: list[Recording],
    config: AudioConfig, measurements: dict[str, RecordingStats],
) -> tuple[dict, dict]:
    """Build split memberships and statistics from the same measured recordings."""
    protocols = (("cwru_standard", "cwru_leave_one_load_out", "cwru_hard_severity")
                 if args.dataset == "cwru" else ("mimii_standard_per_id", "mimii_hard_cross_id"))
    result = {}
    manifests = {}
    for protocol in protocols:
        within_id = protocol == "mimii_standard_per_id"
        meta = _protocol_metadata(
            protocol, records, config, dataset=args.dataset, seed=args.seed,
            machine=args.machine, snr_db=args.snr_db, within_id=within_id,
        )
        if protocol == "cwru_leave_one_load_out":
            folds = []
            for load in sorted({r.group for r in records}):
                splits = split_recordings(records, protocol, args.seed, test_load=load)
                folds.append({"test_load_hp": int(load)} | protocol_manifest(
                    root, records, splits, args.dataset, config, measurements))
            manifests[protocol] = meta | {"folds": folds}
            result[protocol] = meta | {"folds": [
                {k: v for k, v in fold.items() if k != "splits"} for fold in folds]}
            continue
        splits = split_recordings(records, protocol, args.seed)
        manifest = meta | protocol_manifest(
            root, records, splits, args.dataset, config, measurements, within_id=within_id)
        manifests[protocol] = manifest
        result[protocol] = {k: v for k, v in manifest.items() if k != "splits"}
    return manifests, result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=["cwru", "mimii"])
    parser.add_argument("--raw-root", type=Path, default=Path("data/raw"))
    parser.add_argument("--config", type=Path, default=Path("configs/config.yaml"))
    parser.add_argument("--splits-dir", type=Path, default=Path("data/splits"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--machine", help="MIMII machine type")
    parser.add_argument("--snr-db", type=int, choices=[-6, 0, 6], help="Verified source archive SNR")
    args = parser.parse_args(argv)
    try:
        audio = yaml.safe_load(args.config.read_text(encoding="utf-8"))["audio"]
        duration = 1.0 if args.dataset == "cwru" else float(audio["duration"])
        config = AudioConfig(sample_rate=int(audio["sample_rate"]), duration=duration, normalize=False)
        if args.dataset == "mimii" and args.snr_db is None:
            raise ValueError("Provide --snr-db matching the original MIMII archive")
        root = args.raw_root / args.dataset
        records = discover(root, args.dataset, machine=args.machine)
        measurements = {r.path: measure_recording(root, r, args.dataset, config) for r in records}
        manifests, result = _build_manifests(args, root, records, config, measurements)
        args.splits_dir.mkdir(parents=True, exist_ok=True)
        for protocol, manifest in manifests.items():
            path = args.splits_dir / f"{protocol}.json"
            temporary = path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            temporary.replace(path)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (KeyError, OSError, ValueError) as exc:
        parser.exit(1, f"Dataset preparation failed: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
