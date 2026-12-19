"""Public totals and guardrails for the third-lab replication."""

import json

import pytest

from transfer.bath import BOUTS, CARD, HERE, SOURCE, WATCHES, panels
from transfer.rank_bridge import METHODS, checksum


def test_input_lock(tmp_path):
    path = tmp_path / "other.xlsx"
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError, match="Unexpected Bath"):
        list(panels(path))


def test_external_scores():
    data = json.loads((HERE / "bath.json").read_text())
    assert data["workbook_sha256"] == SOURCE
    assert data["model_sha256"] == checksum(HERE / "rank_fits.json") == CARD
    assert tuple(data["activities"]) == BOUTS
    for name, results in data["activities"].items():
        n = {"Typing": 28, "Load Carriage": 27}.get(name, 30)
        assert results["people"] == n and results["pairs"] == n * (n - 1) // 2
        for brand in WATCHES:
            rates = results[brand]["agreement_pct"]
            assert tuple(rates) == METHODS
            assert rates["reference"] < rates["mass"]
            for method in ("mass", "no_watch"):
                assert rates[method] == results["Apple"]["agreement_pct"][method]
    ride = data["activities"]["Cycling"]
    assert ride["Apple"]["agreement_pct"]["reference"] == 75.8621
    assert ride["Fitbit"]["agreement_pct"]["reference"] == 59.0805
    assert ride["Apple"]["vs_mass"]["interval_95_pp"] == [-13.0955, 8.1146]
    assert ride["Apple"]["vs_mass"]["deletion_range_pp"][1] > 0
    assert ride["Fitbit"]["vs_mass"]["deletion_range_pp"][1] < 0
