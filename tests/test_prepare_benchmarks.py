"""Unit tests use only explicitly synthetic benchmark fixtures."""
from dataclasses import replace
import hashlib

import numpy as np
import pytest
from scipy.io import savemat
import soundfile as sf

from download_datasets import verify_archive
from prepare_benchmarks import (
    AudioConfig, CWRU_LABELS, MIMII_LABELS, Recording, discover, load_windows,
    split_recordings, summarize, validate_splits,
)


def synthetic_records(labels, groups):
    return [Recording(f"synthetic-{group}-{label}", group, label,
                      f"synthetic-digest-{group}-{label}", 12000)
            for group in groups for label in labels]


@pytest.mark.parametrize("protocol,labels,groups", [
    ("cwru_standard", CWRU_LABELS, ["0", "1", "2", "3"]),
    ("cwru_hard", CWRU_LABELS, ["0", "1", "2", "3"]),
    ("mimii_machine", MIMII_LABELS, ["id_00", "id_02", "id_04", "id_06"]),
])
def test_split_protocols_are_deterministic_and_disjoint(protocol, labels, groups):
    records = synthetic_records(labels, groups)
    splits = split_recordings(records, protocol, seed=42)
    assert splits == split_recordings(list(reversed(records)), protocol, seed=42)
    assert set(records) == {record for files in splits.values() for record in files}
    validate_splits(splits, labels)
    if protocol == "cwru_hard":
        assert {record.group for record in splits["test"]} == {"3"}
    if protocol == "cwru_standard":
        assert {record.group for record in splits["test"]} != {"3"}


@pytest.mark.parametrize("field", ["group", "path", "sha256"])
def test_overlap_guard_rejects_duplicate_across_splits(field):
    splits = split_recordings(synthetic_records(CWRU_LABELS, ["0", "1", "2", "3"]),
                              "cwru_standard", seed=42)
    train = splits["train"][0]
    splits["test"][0] = replace(splits["test"][0], **{field: getattr(train, field)})
    with pytest.raises(ValueError, match="overlap"):
        validate_splits(splits, CWRU_LABELS)


def test_split_rejects_missing_class():
    records = synthetic_records(MIMII_LABELS, ["id_00", "id_02", "id_04"])
    with pytest.raises(ValueError, match="required classes"):
        split_recordings(records[:-1], "mimii_machine", seed=42)


@pytest.mark.parametrize("native_rate", [12000, 48000])
def test_synthetic_mat_resampling_and_window_indices(tmp_path, native_rate):
    path = tmp_path / "synthetic.mat"
    savemat(path, {"X000_DE_time": np.sin(np.arange(native_rate * 2) / 10)})
    record = Recording(path.name, "0", "ball", "synthetic", native_rate)
    config = AudioConfig(sample_rate=22050, duration=1, normalize=False)
    clips = list(load_windows(tmp_path, record, "cwru", config))
    assert [clip.clip_index for clip in clips] == [0, 1]
    assert all(clip.path == path and clip.sample_rate == 22050
               and clip.waveform.shape == (22050,) and clip.label == 2 for clip in clips)


def test_synthetic_wav_channel_and_train_only_statistics(tmp_path):
    root = tmp_path / "synthetic"
    for machine_id, offset in [("id_00", 0.125), ("id_02", 0.25), ("id_04", 0.5)]:
        for label, shift in [("normal", 0), ("abnormal", 0.125)]:
            parent = root / "valve" / machine_id / label
            parent.mkdir(parents=True)
            signal = np.column_stack([np.full(8000, offset + shift), np.zeros(8000)])
            sf.write(parent / "synthetic.wav", signal, 8000, subtype="FLOAT")
    records = discover(root, "mimii", machine="valve")
    splits = {
        name: [record for record in records if record.group == machine_id]
        for name, machine_id in zip(("train", "validation", "test"), ("id_00", "id_02", "id_04"))
    }
    config = AudioConfig(sample_rate=8000, duration=0.5, normalize=False)
    stats, normalization = summarize(root, splits, "mimii", config)
    assert normalization == {"fit_split": "train", "samples": 16000, "mean": 0.1875, "scale": 0.0625}
    assert all(row["windows_by_class"] == {"normal": 2, "abnormal": 2} for row in stats.values())
    held_out = root / splits["test"][0].path
    sf.write(held_out, np.full(8000, -0.75), 8000, subtype="FLOAT")
    assert summarize(root, splits, "mimii", config)[1] == normalization


def test_verify_archive_rejects_modified_synthetic_bytes(tmp_path):
    path = tmp_path / "synthetic.zip"
    payload = b"synthetic unit test payload"
    path.write_bytes(payload)
    expected = hashlib.md5(payload).hexdigest()
    verify_archive(path, expected)
    path.write_bytes(payload + b"changed")
    with pytest.raises(ValueError, match="checksum mismatch"):
        verify_archive(path, expected)

def test_synthetic_bandwidth_match_removes_class_specific_high_band(tmp_path):
    from check_cwru_shortcut import spectral_features

    config = AudioConfig(sample_rate=22050, duration=1, normalize=False)
    classes = []
    for label, rate in [("normal", 48000), ("ball", 12000)]:
        t = np.arange(2 * rate) / rate
        signal = np.sin(2 * np.pi * 800 * t)
        if label == "normal":
            signal += np.sin(2 * np.pi * 7900 * t)
        path = tmp_path / f"synthetic-{label}.mat"
        savemat(path, {"X000_DE_time": signal})
        classes.append(Recording(path.name, "0", label, "synthetic", rate))
    def fractions(matched):
        return [spectral_features(next(load_windows(
            tmp_path, r, "cwru", config, match_bandwidth=matched)).waveform, config.sample_rate)[0]
                for r in classes]

    before = fractions(False)
    after = fractions(True)
    assert before[0] > 0.2 and before[1] < 0.001
    assert max(after) < 1e-12
    assert abs(after[0] - after[1]) < 1e-12


def _synthetic_cwru_severity_catalog():
    records = []
    for r in synthetic_records(CWRU_LABELS, ["0", "1", "2", "3"]):
        if r.label == "normal":
            records.append(r)
        else:
            records.extend(replace(r, path=f"{r.path}-{severity}", sha256=f"{r.sha256}-{severity}",
                                   severity_inches=severity)
                           for severity in ("0.007", "0.014", "0.021"))
    return records


def test_synthetic_load_folds_and_severity_are_disjoint():
    records = _synthetic_cwru_severity_catalog()
    test_files = set()
    for load in ("0", "1", "2", "3"):
        splits = split_recordings(records, "cwru_leave_one_load_out", 42, test_load=load)
        validate_splits(splits, CWRU_LABELS)
        assert splits == split_recordings(records[::-1], "cwru_leave_one_load_out", 42, test_load=load)
        assert {r.group for r in splits["test"]} == {load}
        test_files.update(r.path for r in splits["test"])
    assert test_files == {r.path for r in records}
    splits = split_recordings(records, "cwru_hard_severity", 42)
    validate_splits(splits, CWRU_LABELS)
    assert splits == split_recordings(records[::-1], "cwru_hard_severity", 42)
    assert {r.severity_inches for r in splits["test"] if r.label != "normal"} == {"0.021"}
    assert all(r.severity_inches != "0.021" for s in ("train", "validation") for r in splits[s])


def test_synthetic_mimii_per_id_holds_out_recordings_but_shares_ids():
    records = synthetic_records(MIMII_LABELS, ["id_00", "id_02", "id_04"])
    records += [replace(r, path=r.path + "-other", sha256=r.sha256 + "-other")
                for r in records if r.label == "normal"]
    splits = split_recordings(records, "mimii_standard_per_id", 42)
    assert splits == split_recordings(records[::-1], "mimii_standard_per_id", 42)
    cross = split_recordings(records, "mimii_hard_cross_id", 42)
    validate_splits(cross, MIMII_LABELS)
    validate_splits(splits, MIMII_LABELS, within_id=True)
    assert len(splits["train"]) + len(splits["test"]) == len(records)
    assert {r.label for r in splits["train"]} == {"normal"}
    assert {r.group for r in splits["train"]} == {r.group for r in splits["test"]}
    splits["test"][0] = replace(splits["test"][0], sha256=splits["train"][0].sha256)
    with pytest.raises(ValueError, match="overlap"):
        validate_splits(splits, MIMII_LABELS, within_id=True)
