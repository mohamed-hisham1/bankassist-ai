from pathlib import Path

import pytest

from app.rag.policy_loader import PolicyFormatError, load_policies, parse_policy

GOOD = """---
policy_id: TST-001
title: Test Policy
version: "1.0"
effective_date: 2026-01-01
source_type: synthetic
---

## First rule
Do the first thing.

## Second rule
Do the second thing.
"""


def test_parse_gives_one_chunk_per_section():
    policy = parse_policy(GOOD)
    assert policy.metadata.policy_id == "TST-001"
    assert [c.chunk_id for c in policy.chunks] == ["TST-001-S1", "TST-001-S2"]
    assert policy.chunks[0].section_title == "First rule"
    assert policy.chunks[0].text == "Do the first thing."


def test_missing_metadata_block_is_rejected():
    with pytest.raises(PolicyFormatError):
        parse_policy("## Only a section\nSome text.")


def test_source_type_must_be_synthetic():
    bad = GOOD.replace("source_type: synthetic", "source_type: real")
    with pytest.raises(PolicyFormatError):
        parse_policy(bad)


def test_bad_policy_id_is_rejected():
    bad = GOOD.replace("TST-001", "policy-1")
    with pytest.raises(PolicyFormatError):
        parse_policy(bad)


def test_empty_section_is_rejected():
    bad = GOOD + "\n## Empty rule\n"
    with pytest.raises(PolicyFormatError):
        parse_policy(bad)


def test_duplicate_policy_ids_are_rejected(tmp_path: Path):
    (tmp_path / "a.md").write_text(GOOD, encoding="utf-8")
    (tmp_path / "b.md").write_text(GOOD, encoding="utf-8")
    with pytest.raises(PolicyFormatError):
        load_policies(tmp_path)


def test_real_policy_folder_loads():
    folder = Path(__file__).resolve().parents[1] / "data" / "policies"
    policies = load_policies(folder)
    assert len(policies) >= 1
    chunk_ids = [c.chunk_id for p in policies for c in p.chunks]
    assert len(chunk_ids) == len(set(chunk_ids))


def test_policy_pack_is_complete():
    folder = Path(__file__).resolve().parents[1] / "data" / "policies"
    ids = {p.metadata.policy_id for p in load_policies(folder)}
    assert ids == {"CARD-001", "TR-001", "FRD-001", "ACC-001", "CMP-001"}