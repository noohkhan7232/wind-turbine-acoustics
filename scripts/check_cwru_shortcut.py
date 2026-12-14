"""Measure train-to-validation CWRU shortcut signals without training a benchmark model."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
import yaml

from prepare_benchmarks import AudioConfig, CWRU_CUTOFF_HZ, discover, load_windows, split_recordings


def spectral_features(waveform: np.ndarray, rate: int) -> tuple[float, float, float]:
    frequencies = np.fft.rfftfreq(waveform.size, 1 / rate)
    power = np.abs(np.fft.rfft(waveform)) ** 2
    power[0] = 0.0
    total = power.sum()
    if total == 0:
        return 0.0, 0.0, 0.0
    fraction = power[frequencies > CWRU_CUTOFF_HZ].sum() / total
    centroid = np.dot(power, frequencies) / total
    rolloff = frequencies[np.searchsorted(np.cumsum(power), 0.85 * total)]
    return float(fraction), float(centroid), float(rolloff)


def diagnose(root: Path, config: AudioConfig, seed: int) -> dict:
    splits = split_recordings(discover(root, "cwru"), "cwru_standard", seed)
    result = {
        "seed": seed, "target": "normal versus fault", "unit": "recording",
        "cutoff_hz": CWRU_CUTOFF_HZ, "chance_balanced_accuracy": 0.5,
        "band_fraction_floor": 1e-12, "rolloff_fraction": 0.85,
        "train_loads_hp": sorted({r.group for r in splits["train"]}),
        "validation_loads_hp": sorted({r.group for r in splits["validation"]}),
        "labels_in_confusion_matrix": ["normal", "fault"],
        "stages": {},
    }
    for stage, matched in (("before", False), ("after", True)):
        features = {}
        labels = {}
        counts = {}
        for name in ("train", "validation"):
            records = splits[name]
            features[name] = np.asarray([
                np.mean([spectral_features(clip.waveform, clip.sample_rate)
                         for clip in load_windows(root, r, "cwru", config, match_bandwidth=matched)], axis=0)
                for r in records
            ])
            labels[name] = np.array([r.label != "normal" for r in records], dtype=int)
            counts[name] = {label: sum(r.label == label for r in records)
                            for label in sorted({r.label for r in records})}
        stage_result = {
            "recordings_by_class": counts,
            "validation_features": [
                {"path": r.path, "class": r.label, "band_fraction": float(row[0]),
                 "centroid_hz": float(row[1]), "rolloff_hz": float(row[2])}
                for r, row in zip(splits["validation"], features["validation"], strict=True)
            ],
        }
        for method, model in (
            ("above_cutoff", DecisionTreeClassifier(max_depth=1, random_state=seed)),
            ("centroid_rolloff", make_pipeline(StandardScaler(), LogisticRegression(
                class_weight="balanced", random_state=seed))),
        ):
            def select(matrix):
                if method == "above_cutoff":
                    return np.log10(np.maximum(matrix[:, :1], result["band_fraction_floor"]))
                return matrix[:, 1:]

            model.fit(select(features["train"]), labels["train"])
            predicted = model.predict(select(features["validation"]))
            stage_result[method] = {
                "accuracy": accuracy_score(labels["validation"], predicted),
                "balanced_accuracy": balanced_accuracy_score(labels["validation"], predicted),
                "confusion": confusion_matrix(labels["validation"], predicted, labels=[0, 1]).tolist(),
            }
        result["stages"][stage] = stage_result
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data/raw/cwru"))
    parser.add_argument("--config", type=Path, default=Path("configs/config.yaml"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    audio = yaml.safe_load(args.config.read_text(encoding="utf-8"))["audio"]
    config = AudioConfig(sample_rate=int(audio["sample_rate"]), duration=1.0, normalize=False)
    print(json.dumps(diagnose(args.root, config, args.seed), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
