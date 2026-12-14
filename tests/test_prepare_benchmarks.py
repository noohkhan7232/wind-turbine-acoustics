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
