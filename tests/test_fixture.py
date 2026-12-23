from pathlib import Path

from amiugo.media import analyze_fixture_clip

CLIP = Path(__file__).resolve().parent.parent / "fixtures" / "synthetic-bay.mp4"


def test_synthetic_fixture_counts_loads_unload_and_ignores_turnback():
    result = analyze_fixture_clip(CLIP)
    confirmed = [event for event in result["events"] if event["state"] == "confirmed"]
    loads = [event for event in confirmed if event["direction"] == "load"]
    unloads = [event for event in confirmed if event["direction"] == "unload"]
    assert len(loads) == 5
    assert len(unloads) == 1
    assert not [event for event in result["events"] if event["state"] == "pending"]
    assert result["turnbacks"] == 1
    assert result["observation_count"] > 0
    assert result["track_count"] >= 6
