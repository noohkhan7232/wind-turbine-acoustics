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
import soundfile as sf
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.preprocessing.audio_loader import AudioClip, AudioConfig, AudioLoader, CWRULoader

CWRU_LABELS = ("normal", "inner_race", "ball", "outer_race")
MIMII_LABELS = ("normal", "abnormal")
CWRU_START_IDS = (97, 105, 118, 130)
SPLITS = ("train", "validation", "test")


@dataclass(frozen=True)
class Recording:
    path: str
    group: str
    label: str
    sha256: str
    native_rate: int


def cwru_catalog() -> dict[str, tuple[str, str, int]]:
    """Map the official four-load baseline and centered 007 drive-end subset."""
    return {
        f"{first_id + load}.mat": (label, str(load), 48000 if label == "normal" else 12000)
        for label, first_id in zip(CWRU_LABELS, CWRU_START_IDS)
        for load in range(4)
    }


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def discover(root: Path, dataset: str, *, machine: str | None = None) -> list[Recording]:
    if dataset == "cwru":
        catalog = cwru_catalog()
        missing = [name for name in catalog if not (root / name).is_file()]
        if missing:
            raise ValueError(f"Missing official CWRU files in {root}: {', '.join(missing)}")
        return [Recording(name, load, label, digest(root / name), rate)
                for name, (label, load, rate) in sorted(catalog.items())]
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


def validate_splits(splits: dict[str, list[Recording]], labels: tuple[str, ...]) -> None:
    """Reject incomplete class coverage and repeated groups or recordings across splits."""
    seen_groups: set[str] = set()
    seen_hashes: set[str] = set()
    seen_paths: set[str] = set()
    for name in SPLITS:
        records = splits[name]
        if {record.label for record in records} != set(labels):
            raise ValueError(f"{name} does not contain exactly the required classes: {labels}")
        groups = {record.group for record in records}
        hashes = {record.sha256 for record in records}
        paths = {record.path for record in records}
        if groups & seen_groups or hashes & seen_hashes or paths & seen_paths:
            raise ValueError(f"Group or recording overlap in {name}")
        if len(paths) != len(records) or len(hashes) != len(records):
            raise ValueError(f"Duplicate recording in {name}")
        seen_groups.update(groups)
        seen_hashes.update(hashes)
        seen_paths.update(paths)


def split_recordings(records: list[Recording], protocol: str, seed: int
                     ) -> dict[str, list[Recording]]:
    labels = MIMII_LABELS if protocol == "mimii_machine" else CWRU_LABELS
    groups = sorted({record.group for record in records})
    if len(groups) < len(SPLITS):
        raise ValueError("Need at least three distinct groups for train, validation and test")
    random.Random(seed).shuffle(groups)
    if protocol == "cwru_hard":
        groups.remove("3")
        groups.append("3")
    elif protocol == "cwru_standard" and groups[-1] == "3":
        groups[0], groups[-1] = groups[-1], groups[0]
    assignments = dict(zip(SPLITS, (groups[:-2], groups[-2:-1], groups[-1:])))
    splits = {name: sorted((r for r in records if r.group in group), key=lambda r: r.path)
              for name, group in assignments.items()}
    validate_splits(splits, labels)
    return splits


def load_windows(root: Path, record: Recording, dataset: str, config: AudioConfig):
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
    waveform = AudioLoader(config).resample(samples, native_rate)
    size = config.num_samples
    if size < 1 or len(waveform) < size:
        raise ValueError(f"No complete window in {path} at {config.duration:g} seconds")
    for offset in range(0, len(waveform) - size + 1, size):
        yield AudioClip(waveform[offset:offset + size], config.sample_rate, path,
                        labels.index(record.label), record.label, dataset, offset // size,
                        metadata={"group": record.group, "native_rate": native_rate,
                                  "recording_duration_seconds": len(samples) / native_rate})


def summarize(root: Path, splits: dict[str, list[Recording]], dataset: str, config: AudioConfig):
    """Count model-input windows and fit population moments from training clips only."""
    stats = {}
    total = squared = 0.0
    samples = 0
    for name in SPLITS:
        windows: Counter[str] = Counter()
        rates: Counter[int] = Counter()
        raw_duration = 0.0
        for record in splits[name]:
            rates[record.native_rate] += 1
            for clip in load_windows(root, record, dataset, config):
                windows[record.label] += 1
                if clip.clip_index == 0:
                    raw_duration += clip.metadata["recording_duration_seconds"]
                if name == "train":
                    waveform = clip.waveform.astype(np.float64)
                    total += float(waveform.sum())
                    squared += float(np.dot(waveform, waveform))
                    samples += waveform.size
        stats[name] = {"files_by_class": dict(Counter(r.label for r in splits[name])),
                       "native_rates_by_file": dict(rates), "windows_by_class": dict(windows),
                       "raw_duration_seconds": raw_duration,
                       "windowed_duration_seconds": sum(windows.values()) * config.num_samples / config.sample_rate}
    mean = total / samples
    scale = math.sqrt(max(0.0, squared / samples - mean ** 2)) or 1.0
    return stats, {"fit_split": "train", "samples": samples, "mean": mean, "scale": scale}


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
        protocols = ("cwru_standard", "cwru_hard") if args.dataset == "cwru" else ("mimii_machine",)
        result = {}
        manifests = {}
        for protocol in protocols:
            splits = split_recordings(records, protocol, args.seed)
            stats, normalization = summarize(root, splits, args.dataset, config)
            shared = {"rig": "CWRU test rig"} if args.dataset == "cwru" else {
                "machine_type": args.machine, "snr_db": args.snr_db}
            manifests[protocol] = {
                "dataset": args.dataset, "protocol": protocol, "seed": args.seed,
                "group_key": "motor_load_hp" if args.dataset == "cwru" else "machine_id",
                "shared_factors": shared, "sample_rate": config.sample_rate,
                "description": {
                    "cwru_standard": "Seeded load holdout among 0–2 HP; two training loads and one validation load.",
                    "cwru_hard": "Hold out the complete 3 HP load; seed chooses the validation load.",
                    "mimii_machine": "Hold out entire machine IDs within a single machine type and SNR.",
                }[protocol],
                "window_seconds": config.duration,
                "labels": list(CWRU_LABELS if args.dataset == "cwru" else MIMII_LABELS),
                "normalization": normalization, "statistics": stats,
                "splits": {name: [asdict(record) for record in files] for name, files in splits.items()},
            }
            result[protocol] = {"seed": args.seed, "normalization": normalization, "splits": stats}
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
