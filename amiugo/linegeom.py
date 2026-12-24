"""Counting-line geometry. Coordinates are normalised to the frame, 0..1."""

from __future__ import annotations

from dataclasses import dataclass

DIRECTIONS = {"positive", "negative", "both"}


class LineError(ValueError):
    pass


@dataclass(frozen=True)
class CountLine:
    ax: float
    ay: float
    bx: float
    by: float
    direction: str = "positive"

    def __post_init__(self) -> None:
        for value in (self.ax, self.ay, self.bx, self.by):
            if not 0.0 <= float(value) <= 1.0:
                raise LineError("Line coordinates must be between 0 and 1.")
        if self.direction not in DIRECTIONS:
            raise LineError("Direction must be positive, negative, or both.")
        if (self.bx - self.ax) ** 2 + (self.by - self.ay) ** 2 < 0.02**2:
            raise LineError("The counting line is too short.")

    def to_dict(self) -> dict[str, float | str]:
        return {"ax": self.ax, "ay": self.ay, "bx": self.bx, "by": self.by, "direction": self.direction}

    def pixels(self, width: int, height: int) -> "PixelLine":
        return PixelLine(
            (self.ax * width, self.ay * height),
            (self.bx * width, self.by * height),
            self.direction,
        )


@dataclass(frozen=True)
class PixelLine:
    a: tuple[float, float]
    b: tuple[float, float]
    direction: str

    def side(self, point: tuple[float, float]) -> float:
        (ax, ay), (bx, by) = self.a, self.b
        return (bx - ax) * (point[1] - ay) - (by - ay) * (point[0] - ax)

    def position(self, point: tuple[float, float]) -> float:
        (ax, ay), (bx, by) = self.a, self.b
        dx, dy = bx - ax, by - ay
        return ((point[0] - ax) * dx + (point[1] - ay) * dy) / (dx * dx + dy * dy)

    def crossing(self, previous: tuple[float, float], current: tuple[float, float], margin: float = 0.05) -> int:
        start, end = self.side(previous), self.side(current)
        if (start >= 0) == (end >= 0):
            return 0
        fraction = start / (start - end)
        hit = (
            previous[0] + fraction * (current[0] - previous[0]),
            previous[1] + fraction * (current[1] - previous[1]),
        )
        along = self.position(hit)
        if not -margin <= along <= 1 + margin:
            return 0
        return 1 if end >= 0 else -1

    def counts(self, sign: int) -> bool:
        if sign == 0:
            return False
        if self.direction == "both":
            return True
        return (sign > 0) == (self.direction == "positive")


def line_from_dict(data: dict) -> CountLine:
    try:
        return CountLine(
            float(data["ax"]),
            float(data["ay"]),
            float(data["bx"]),
            float(data["by"]),
            str(data.get("direction", "positive")),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise LineError("The counting line needs numeric ax, ay, bx and by.") from exc
