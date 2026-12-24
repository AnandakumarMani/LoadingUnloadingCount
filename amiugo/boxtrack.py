"""Box tracker and one-count-per-track line counter."""

from __future__ import annotations

from dataclasses import dataclass, field

from amiugo.linegeom import PixelLine
from amiugo.yolo import Box


@dataclass
class TrackedBox:
    track_id: int
    x1: float
    y1: float
    x2: float
    y2: float
    score: float

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2)


@dataclass
class CountEvent:
    seq: int
    track_id: int
    frame_index: int
    t_s: float
    direction: int
    box: tuple[float, float, float, float]
    confidence: float
    late: bool


def _iou(a: TrackedBox | Box, b: Box) -> float:
    ix1, iy1 = max(a.x1, b.x1), max(a.y1, b.y1)
    ix2, iy2 = min(a.x2, b.x2), min(a.y2, b.y2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0:
        return 0.0
    area_a = max(0.0, a.x2 - a.x1) * max(0.0, a.y2 - a.y1)
    area_b = max(0.0, b.x2 - b.x1) * max(0.0, b.y2 - b.y1)
    return inter / (area_a + area_b - inter + 1e-9)


@dataclass
class _Live:
    track: TrackedBox
    vx: float = 0.0
    vy: float = 0.0
    missed: int = 0
    hits: int = 1


class BoxTracker:
    def __init__(self, iou_threshold: float = 0.2, max_missed: int = 12) -> None:
        self.iou_threshold = iou_threshold
        self.max_missed = max_missed
        self.next_id = 1
        self.live: dict[int, _Live] = {}
        self.confirmed_total = 0

    def update(self, boxes: list[Box]) -> tuple[list[TrackedBox], list[int]]:
        predicted: dict[int, TrackedBox] = {}
        for track_id, live in self.live.items():
            box = live.track
            predicted[track_id] = TrackedBox(
                track_id,
                box.x1 + live.vx,
                box.y1 + live.vy,
                box.x2 + live.vx,
                box.y2 + live.vy,
                box.score,
            )
        unmatched_tracks = set(predicted)
        unmatched_boxes = set(range(len(boxes)))
        pairs: list[tuple[float, int, int]] = []
        for track_id, guess in predicted.items():
            for index, box in enumerate(boxes):
                score = _iou(guess, box)
                if score >= self.iou_threshold:
                    pairs.append((score, track_id, index))
        pairs.sort(reverse=True)
        used_tracks: set[int] = set()
        used_boxes: set[int] = set()
        for _, track_id, index in pairs:
            if track_id in used_tracks or index in used_boxes:
                continue
            used_tracks.add(track_id)
            used_boxes.add(index)
            unmatched_tracks.discard(track_id)
            unmatched_boxes.discard(index)
            box = boxes[index]
            live = self.live[track_id]
            previous = live.track
            live.vx = box.cx - previous.center[0]
            live.vy = box.cy - previous.center[1]
            live.track = TrackedBox(track_id, box.x1, box.y1, box.x2, box.y2, box.score)
            live.missed = 0
            live.hits += 1
            if live.hits == 3:
                self.confirmed_total += 1
        removed: list[int] = []
        for track_id in list(unmatched_tracks):
            live = self.live[track_id]
            live.missed += 1
            live.track = predicted[track_id]
            if live.missed > self.max_missed:
                removed.append(track_id)
                del self.live[track_id]
        for index in unmatched_boxes:
            box = boxes[index]
            track_id = self.next_id
            self.next_id += 1
            self.live[track_id] = _Live(TrackedBox(track_id, box.x1, box.y1, box.x2, box.y2, box.score))
        visible = [live.track for live in self.live.values() if live.missed == 0 and live.hits >= 2]
        return visible, removed


@dataclass
class _CountState:
    hits: int = 0
    first: tuple[float, float] = (0.0, 0.0)
    last: tuple[float, float] = (0.0, 0.0)
    last_box: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    last_frame: int = 0
    score_sum: float = 0.0
    counted: bool = False


@dataclass
class LineCounter:
    line: PixelLine
    min_hits: int = 3
    margin: float = 0.05
    stale_after: int = 45
    count: int = 0
    tracks_seen: int = 0
    _tracks: dict[int, _CountState] = field(default_factory=dict)

    def update(self, tracks: list[TrackedBox], removed: list[int], frame_index: int, t_s: float) -> list[CountEvent]:
        events: list[CountEvent] = []
        for track in tracks:
            state = self._tracks.get(track.track_id)
            center = track.center
            if state is None:
                state = self._tracks[track.track_id] = _CountState(first=center, last=center)
                self.tracks_seen += 1
            previous = state.last
            state.hits += 1
            state.score_sum += track.score
            state.last = center
            state.last_box = (track.x1, track.y1, track.x2, track.y2)
            state.last_frame = frame_index
            if state.counted or state.hits < self.min_hits:
                continue
            sign = self.line.crossing(previous, center, self.margin)
            if self.line.counts(sign):
                events.append(self._emit(track.track_id, state, sign, frame_index, t_s, late=False))
        stale = [track_id for track_id, state in self._tracks.items() if frame_index - state.last_frame > self.stale_after]
        for track_id in {*removed, *stale}:
            event = self._finish_track(track_id, frame_index, t_s)
            if event:
                events.append(event)
        return events

    def finish(self, frame_index: int, t_s: float) -> list[CountEvent]:
        return [event for track_id in list(self._tracks) if (event := self._finish_track(track_id, frame_index, t_s))]

    def _finish_track(self, track_id: int, frame_index: int, t_s: float) -> CountEvent | None:
        state = self._tracks.pop(track_id, None)
        if state is None or state.counted or state.hits < self.min_hits:
            return None
        sign = self.line.crossing(state.first, state.last, self.margin)
        if not self.line.counts(sign):
            return None
        return self._emit(track_id, state, sign, frame_index, t_s, late=True)

    def _emit(
        self,
        track_id: int,
        state: _CountState,
        sign: int,
        frame_index: int,
        t_s: float,
        *,
        late: bool,
    ) -> CountEvent:
        state.counted = True
        self.count += 1
        return CountEvent(
            self.count,
            track_id,
            frame_index,
            t_s,
            sign,
            state.last_box,
            state.score_sum / max(1, state.hits),
            late,
        )
