from amiugo.crossing import CrossingEngine, Observation, run_observations, zone_for_x


def walk(track_id: str, points: list[tuple[float, float]]) -> list[Observation]:
    observations = []
    for t, x in points:
        observations.append(Observation(t=t, track_id=track_id, x=x, y=0.5, zone=zone_for_x(x)))
    return observations


def hold(track_id: str, start: float, x: float, duration: float = 0.4, step: float = 0.1) -> list[Observation]:
    points = []
    t = start
    while t <= start + duration + 1e-9:
        points.append((round(t, 2), x))
        t += step
    return walk(track_id, points)


def test_stable_load_counts_once():
    observations = (
        hold("bag-1", 0.0, 0.2)
        + walk("bag-1", [(0.5, 0.5), (0.6, 0.7)])
        + hold("bag-1", 0.7, 0.8)
        + hold("bag-1", 1.3, 0.85)
    )
    events = [e for e in run_observations(observations) if e.state == "confirmed"]
    assert len(events) == 1
    assert events[0].direction == "load"


def test_return_after_arrival_counts_unload():
    observations = (
        hold("bag-2", 0.0, 0.2)
        + walk("bag-2", [(0.5, 0.5), (0.6, 0.8)])
        + hold("bag-2", 0.7, 0.8)
        + walk("bag-2", [(1.2, 0.5), (1.3, 0.2)])
        + hold("bag-2", 1.4, 0.2)
    )
    events = [e for e in run_observations(observations) if e.state == "confirmed"]
    assert [e.direction for e in events] == ["load", "unload"]


def test_turnback_before_arrival_counts_zero():
    engine = CrossingEngine()
    observations = (
        hold("bag-3", 0.0, 0.2)
        + walk("bag-3", [(0.5, 0.5), (0.6, 0.2)])
        + hold("bag-3", 0.7, 0.2)
    )
    events = run_observations(observations, engine)
    assert events == []
    assert engine.turnbacks == 1


def test_stationary_bag_in_truck_does_not_recount():
    observations = (
        hold("bag-4", 0.0, 0.2)
        + walk("bag-4", [(0.5, 0.5), (0.6, 0.8)])
        + hold("bag-4", 0.7, 0.8, duration=1.5)
    )
    events = [e for e in run_observations(observations) if e.state == "confirmed"]
    assert len(events) == 1


def test_fast_jump_across_gate_counts_without_gate_sample():
    observations = hold("bag-fast", 0.0, 0.2) + walk("bag-fast", [(0.5, 0.8)]) + hold("bag-fast", 0.6, 0.8)
    events = [e for e in run_observations(observations) if e.state == "confirmed"]
    assert len(events) == 1
    assert events[0].direction == "load"


def test_slow_transit_is_not_timed_out():
    observations = hold("bag-slow", 0.0, 0.2)
    t = 0.5
    x = 0.22
    while x < 0.78:
        observations += walk("bag-slow", [(round(t, 2), round(x, 3))])
        t += 0.4
        x += 0.02
    observations += hold("bag-slow", t, 0.82, duration=0.5)
    events = [e for e in run_observations(observations) if e.state == "confirmed"]
    assert observations[-1].t > 8
    assert len(events) == 1
    assert events[0].direction == "load"


def test_standing_on_gate_does_not_confirm():
    observations = hold("bag-stand", 0.0, 0.2) + walk("bag-stand", [(0.5, 0.5)]) + hold("bag-stand", 0.6, 0.5, duration=2.0)
    events = run_observations(observations)
    assert not [e for e in events if e.state == "confirmed"]


def test_tracking_gap_goes_to_pending():
    engine = CrossingEngine()
    observations = hold("bag-5", 0.0, 0.2) + walk("bag-5", [(0.5, 0.5)])
    for obs in observations:
        engine.observe(obs)
    produced = engine.observe(Observation(t=1.4, track_id="bag-5", x=0.8, y=0.5, zone="B"))
    assert produced and produced[0].state == "pending"
    assert produced[0].reason == "tracking_gap"
