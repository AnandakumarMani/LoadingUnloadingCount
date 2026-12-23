"""Zone-crossing state machine for one tracked bag.

A detection is only an observation. A confirmed count requires a stable origin,
a gate intersection, and a stable arrival on the opposite side.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Literal

Zone = Literal["A", "B", "GATE", "NONE"]
Direction = Literal["load", "unload"]

DWELL_S = 0.30
MAX_TRANSIT_S = 0.0
MAX_GAP_S = 0.50
GATE_HYSTERESIS = 0.015


@dataclass(frozen=True)
class Observation:
    t: float
    track_id: str
    x: float
    y: float
    zone: Zone


@dataclass
class CrossingEvent:
    track_id: str
    crossing_seq: int
    direction: Direction
    occurred_t: float
    state: Literal["confirmed", "pending"]
    reason: str | None = None


@dataclass
class _Track:
    phase: str = "unknown"
    origin: Zone | None = None
    dest: Zone | None = None
    zone_since: float | None = None
    last_zone: Zone = "NONE"
    last_x: float | None = None
    last_t: float | None = None
    transit_start: float | None = None
    dest_since: float | None = None
    crossed_gate: bool = False
    seq: int = 0
    retired: bool = False


@dataclass
class CrossingEngine:
    dwell_s: float = DWELL_S
    max_transit_s: float = MAX_TRANSIT_S
    max_gap_s: float = MAX_GAP_S
    a_max: float = 0.38
    b_min: float = 0.62
    hysteresis: float = GATE_HYSTERESIS
    tracks: dict[str, _Track] = field(default_factory=dict)
    events: list[CrossingEvent] = field(default_factory=list)
    turnbacks: int = 0

    def observe(self, obs: Observation) -> list[CrossingEvent]:
        track = self.tracks.setdefault(obs.track_id, _Track())
        produced: list[CrossingEvent] = []
        if track.retired:
            return produced

        obs = Observation(
            t=obs.t,
            track_id=obs.track_id,
            x=obs.x,
            y=obs.y,
            zone=classify_zone(obs.x, track.last_zone, self.a_max, self.b_min, self.hysteresis),
        )

        if track.last_t is not None and obs.t - track.last_t > self.max_gap_s:
            if track.phase == "transit":
                produced.append(self._pending(track, obs.t, "tracking_gap"))
            track.phase = "unknown"
            track.origin = None
            track.dest = None
            track.zone_since = None
            track.transit_start = None
            track.dest_since = None
            track.crossed_gate = False

        if track.phase == "unknown":
            self._arm_if_stable(track, obs)
        elif track.phase in {"armed_a", "armed_b"}:
            self._leave_origin(track, obs)
        elif track.phase == "transit":
            produced.extend(self._advance_transit(track, obs))

        for event in produced:
            event.track_id = obs.track_id
        track.last_t = obs.t
        track.last_zone = obs.zone
        track.last_x = obs.x
        self.events.extend(produced)
        return produced

    def finish(self, t: float) -> list[CrossingEvent]:
        produced: list[CrossingEvent] = []
        for track_id, track in self.tracks.items():
            if track.phase == "transit" and not track.retired:
                event = self._pending(track, t, "in_flight_at_close")
                event.track_id = track_id
                produced.append(event)
        self.events.extend(produced)
        return produced

    def _arm_if_stable(self, track: _Track, obs: Observation) -> None:
        if obs.zone not in {"A", "B"}:
            track.zone_since = None
            return
        if track.last_zone != obs.zone or track.zone_since is None:
            track.zone_since = obs.t
            return
        if obs.t - track.zone_since >= self.dwell_s:
            track.origin = obs.zone
            track.phase = "armed_a" if obs.zone == "A" else "armed_b"

    def _leave_origin(self, track: _Track, obs: Observation) -> None:
        origin = "A" if track.phase == "armed_a" else "B"
        if obs.zone == origin:
            return
        track.phase = "transit"
        track.origin = origin
        track.dest = "B" if origin == "A" else "A"
        track.transit_start = obs.t
        track.dest_since = obs.t if obs.zone == track.dest else None
        track.crossed_gate = obs.zone == "GATE" or segment_crosses_gate(
            track.last_x, obs.x, self.a_max, self.b_min
        )

    def _advance_transit(self, track: _Track, obs: Observation) -> list[CrossingEvent]:
        produced: list[CrossingEvent] = []
        if obs.zone == "GATE" or segment_crosses_gate(track.last_x, obs.x, self.a_max, self.b_min):
            track.crossed_gate = True
        if (
            self.max_transit_s > 0
            and track.transit_start is not None
            and obs.t - track.transit_start > self.max_transit_s
        ):
            produced.append(self._pending(track, obs.t, "transit_timeout"))
            return produced
        if obs.zone == track.origin:
            self.turnbacks += 1
            track.phase = "armed_a" if track.origin == "A" else "armed_b"
            track.dest = None
            track.transit_start = None
            track.dest_since = None
            track.crossed_gate = False
            track.zone_since = obs.t
            return produced
        if obs.zone == track.dest:
            if track.dest_since is None:
                track.dest_since = obs.t
            elif obs.t - track.dest_since >= self.dwell_s:
                if track.crossed_gate:
                    produced.append(self._confirm(track, obs.t))
                    self._rearm(track, obs)
                else:
                    produced.append(self._pending(track, obs.t, "missing_gate"))
        else:
            track.dest_since = None
        return produced

    def _confirm(self, track: _Track, t: float) -> CrossingEvent:
        track.seq += 1
        direction: Direction = "load" if track.origin == "A" else "unload"
        return CrossingEvent(
            track_id="",
            crossing_seq=track.seq,
            direction=direction,
            occurred_t=t,
            state="confirmed",
        )

    def _pending(self, track: _Track, t: float, reason: str) -> CrossingEvent:
        track.seq += 1
        track.retired = True
        track.phase = "pending"
        direction: Direction = "load" if track.origin == "A" else "unload"
        return CrossingEvent(
            track_id="",
            crossing_seq=track.seq,
            direction=direction,
            occurred_t=t,
            state="pending",
            reason=reason,
        )

    def _rearm(self, track: _Track, obs: Observation) -> None:
        track.phase = "armed_a" if obs.zone == "A" else "armed_b"
        track.origin = obs.zone  # type: ignore[assignment]
        track.dest = None
        track.transit_start = None
        track.dest_since = None
        track.crossed_gate = False
        track.zone_since = obs.t


def run_observations(observations: Iterable[Observation], engine: CrossingEngine | None = None) -> list[CrossingEvent]:
    engine = engine or CrossingEngine()
    events: list[CrossingEvent] = []
    last_t = 0.0
    for obs in observations:
        events.extend(engine.observe(obs))
        last_t = obs.t
    events.extend(engine.finish(last_t))
    return events


def zone_for_x(x: float, a_max: float = 0.38, b_min: float = 0.62) -> Zone:
    if x < a_max:
        return "A"
    if x > b_min:
        return "B"
    return "GATE"


def classify_zone(
    x: float,
    last_zone: Zone,
    a_max: float = 0.38,
    b_min: float = 0.62,
    hysteresis: float = GATE_HYSTERESIS,
) -> Zone:
    if last_zone == "A" and x < a_max + hysteresis:
        return "A"
    if last_zone == "B" and x > b_min - hysteresis:
        return "B"
    if last_zone == "GATE":
        if x < a_max - hysteresis:
            return "A"
        if x > b_min + hysteresis:
            return "B"
        return "GATE"
    return zone_for_x(x, a_max, b_min)


def segment_crosses_gate(x0: float | None, x1: float, a_max: float, b_min: float) -> bool:
    if x0 is None:
        return False
    low, high = (x0, x1) if x0 <= x1 else (x1, x0)
    return low <= b_min and high >= a_max
