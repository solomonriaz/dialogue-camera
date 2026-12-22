"""Places the cameras and cuts of a dialogue scene by the rules of film, from the lines and where people stand.

For each line there are a few good shots: over the shoulder of the listener, a close-up or a medium shot of the
speaker, both of them in a two-shot, a reaction of the listener, and everybody in a wide shot. A shot costs
something when a face is turned away or hidden behind someone, or when its framing does not suit the mood of
the line. A cut costs something when two people swap sides on the screen, when the camera moves so little that
the cut looks like a jump, or when a shot lasts less than a second and a half. The cheapest sequence for the
whole scene is found at once, with the Viterbi algorithm.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import NamedTuple

Point = tuple[float, float]
MOODS = {"calm": 0.0, "happy": 0.5, "sad": 1.0, "tense": 1.0, "angry": 2.0}
SIZE = {"wide": 0, "two-shot": 1, "medium": 2, "over the shoulder": 2, "reaction": 2, "close-up": 3, "front": 2}  # fmt: skip


class Line(NamedTuple):
    speaker: str
    to: str
    seconds: float
    mood: str = "calm"


class Shot(NamedTuple):
    kind: str
    subjects: tuple[str, ...]  # who the shot is about
    camera: Point
    target: Point  # where the camera looks
    fov: float  # degrees from the left edge of the picture to the right edge
    shoulder: str | None = None  # whose shoulder is in the picture on purpose


@dataclass
class Scene:
    places: dict[str, Point]
    lines: list[Line]

    def facing(self, i: int, who: str) -> float:
        """The direction a person looks during line i: the speaker at the listener, everybody else at the speaker."""
        line = self.lines[i]
        other = line.to if who == line.speaker else line.speaker
        (x, y), (ox, oy) = self.places[who], self.places[other]
        return math.atan2(oy - y, ox - x)


def _unit(dx: float, dy: float) -> Point:
    length = math.hypot(dx, dy) or 1.0
    return (dx / length, dy / length)


def _turn(u: Point, angle: float) -> Point:
    c, s = math.cos(angle), math.sin(angle)
    return (u[0] * c - u[1] * s, u[0] * s + u[1] * c)


def _plus(a: Point, b: Point, k: float = 1.0) -> Point:
    return (a[0] + k * b[0], a[1] + k * b[1])


def _angle(a: float) -> float:
    """An angle between -pi and pi."""
    return (a + math.pi) % (2 * math.pi) - math.pi


def screen(shot: Shot, point: Point) -> float | None:
    """Where a point appears across the picture: -1 at the left edge, 1 at the right edge, beyond that outside
    of it. None if it is behind the camera."""
    look = math.atan2(shot.target[1] - shot.camera[1], shot.target[0] - shot.camera[0])
    toward = math.atan2(point[1] - shot.camera[1], point[0] - shot.camera[0])
    a = _angle(toward - look)
    if abs(a) >= math.pi / 2:
        return None
    return -math.tan(a) / math.tan(math.radians(shot.fov / 2))  # to the left is a larger angle


def shots(scene: Scene, i: int) -> list[Shot]:
    """The good shots for line i, on both sides of the line between speaker and listener."""
    line = scene.lines[i]
    s, listener = scene.places[line.speaker], scene.places[line.to]
    u = _unit(listener[0] - s[0], listener[1] - s[1])
    n = (-u[1], u[0])
    middle = ((s[0] + listener[0]) / 2, (s[1] + listener[1]) / 2)
    found = []
    for side in (1, -1):
        found += [
            Shot(
                "over the shoulder",
                (line.speaker,),
                _plus(_plus(listener, u, 0.8), n, 0.45 * side),
                s,
                40,
                line.to,
            ),
            Shot("close-up", (line.speaker,), _plus(s, _turn(u, 0.45 * side), 1.4), s, 22),
            Shot("medium", (line.speaker,), _plus(s, _turn(u, 0.65 * side), 2.6), s, 38),
            Shot("two-shot", (line.speaker, line.to), _plus(middle, n, 3.2 * side), middle, 55),
            Shot(
                "reaction",
                (line.to,),
                _plus(_plus(s, u, -0.8), n, 0.45 * side),
                listener,
                40,
                line.speaker,
            ),
        ]
    people = list(scene.places)
    centre = (sum(scene.places[p][0] for p in people) / len(people), sum(scene.places[p][1] for p in people) / len(people))  # fmt: skip
    for side in (1, -1):
        found.append(Shot("wide", tuple(people), _plus(centre, n, 6.5 * side), centre, 70))
    return found


def front(scene: Scene, i: int) -> Shot:
    """The simplest camera: straight in front of the speaker, where the speaker looks."""
    line = scene.lines[i]
    s = scene.places[line.speaker]
    look = scene.facing(i, line.speaker)
    return Shot("front", (line.speaker,), _plus(s, (math.cos(look), math.sin(look)), 2.6), s, 38)


def blocked(scene: Scene, shot: Shot, who: str) -> bool:
    """Whether someone stands between the camera and a face, other than the shoulder that is meant to be there."""
    c, p = shot.camera, scene.places[who]
    d = math.dist(c, p)
    for other, q in scene.places.items():
        if other in (who, shot.shoulder) or math.dist(c, q) >= d:
            continue
        t = max(0.0, min(1.0, ((q[0] - c[0]) * (p[0] - c[0]) + (q[1] - c[1]) * (p[1] - c[1])) / (d * d)))  # fmt: skip
        if math.dist(q, (c[0] + t * (p[0] - c[0]), c[1] + t * (p[1] - c[1]))) < 0.35:
            return True
    return False


def turned(scene: Scene, i: int, shot: Shot, who: str) -> float:
    """Degrees between where a person looks and the direction to the camera: 0 into the lens, 180 the back."""
    p = scene.places[who]
    toward = math.atan2(shot.camera[1] - p[1], shot.camera[0] - p[0])
    return abs(math.degrees(_angle(toward - scene.facing(i, who))))


def flipped(scene: Scene, a: Shot, b: Shot, i: int) -> int:
    """How many pairs of the people talking in lines i - 1 and i appear in the other order on the screen after
    the cut. Positions outside the picture count too, because they set where a person looks."""
    pairs = {tuple(sorted((line.speaker, line.to))) for line in scene.lines[max(i - 1, 0) : i + 1]}
    count = 0
    for p, q in pairs:
        xs = [screen(shot, scene.places[w]) for shot in (a, b) for w in (p, q)]
        if all(x is not None for x in xs) and (xs[0] - xs[1]) * (xs[2] - xs[3]) < 0:  # type: ignore[operator]
            count += 1
    return count


def jump(scene: Scene, a: Shot, b: Shot) -> bool:
    """A cut to the same person, in the same size, from almost the same direction (less than 30 degrees)."""
    if a == b or SIZE[a.kind] != SIZE[b.kind]:
        return False
    for who in set(a.subjects) & set(b.subjects):
        p = scene.places[who]
        da = math.atan2(a.camera[1] - p[1], a.camera[0] - p[0])
        db = math.atan2(b.camera[1] - p[1], b.camera[0] - p[0])
        if abs(math.degrees(_angle(da - db))) < 30:
            return True
    return False


def cost(scene: Scene, i: int, shot: Shot) -> float:
    """What is wrong with a shot for line i, on its own."""
    line = scene.lines[i]
    total = 0.0
    for who in shot.subjects if shot.kind != "wide" else (line.speaker,):
        angle = turned(scene, i, shot, who)
        total += 6.0 * (angle > 100) + 2.0 * (angle < 8) + 6.0 * blocked(scene, shot, who)
    wanted = 2 + (MOODS[line.mood] >= 1.0)
    total += 0.8 * abs(SIZE[shot.kind] - wanted)
    total += 3.0 * (i == 0 and shot.kind != "wide") + 1.5 * (shot.kind == "reaction")
    return total


def cut(scene: Scene, i: int, a: Shot, b: Shot) -> float:
    """What it costs to go from shot a in line i - 1 to shot b in line i."""
    if a == b:
        return 0.0
    short = 2.0 * (scene.lines[i].seconds < 1.5) + 2.0 * (scene.lines[i - 1].seconds < 1.5)
    return 1.0 + short + 10.0 * flipped(scene, a, b, i) + 5.0 * jump(scene, a, b)


def plan(scene: Scene) -> list[Shot]:
    """The cheapest shots for the whole scene: for each line and each of its shots, the cheapest way to get there."""
    choices = [shots(scene, i) for i in range(len(scene.lines))]
    best = [cost(scene, 0, s) for s in choices[0]]
    back: list[list[int]] = []
    for i in range(1, len(choices)):
        row, came = [], []
        for shot in choices[i]:
            options = [best[k] + cut(scene, i, prev, shot) for k, prev in enumerate(choices[i - 1])]
            k = min(range(len(options)), key=options.__getitem__)
            row.append(options[k] + cost(scene, i, shot))
            came.append(k)
        best = row
        back.append(came)
    k = min(range(len(best)), key=best.__getitem__)
    result = [choices[-1][k]]
    for i in range(len(choices) - 1, 0, -1):
        k = back[i - 1][k]
        result.append(choices[i - 1][k])
    return result[::-1]


def greedy(scene: Scene) -> list[Shot]:
    """For each line the shot that is cheapest after the shot before, without looking ahead."""
    result: list[Shot] = []
    for i in range(len(scene.lines)):
        prices = []
        for shot in shots(scene, i):
            price = cost(scene, i, shot) + (cut(scene, i, result[-1], shot) if result else 0.0)
            prices.append((price, len(prices), shot))
        result.append(min(prices)[2])
    return result


def review(scene: Scene, plan: list[Shot]) -> dict[str, float]:
    """What a film editor would point out. Flips and jumps count cuts. Turned away, into the lens and blocked count
    shots, short shots count the shots that last less than 1.5 seconds."""
    found = dict.fromkeys(["flips", "jump cuts", "turned away", "into the lens", "blocked", "short shots", "cuts"], 0.0)  # fmt: skip
    held = 0.0
    for i, shot in enumerate(plan):
        line = scene.lines[i]
        if i and shot != plan[i - 1]:
            found["cuts"] += 1
            found["flips"] += flipped(scene, plan[i - 1], shot, i) > 0
            found["jump cuts"] += jump(scene, plan[i - 1], shot)
            found["short shots"] += held < 1.5
            held = 0.0
        held += line.seconds
        if i == 0 or shot != plan[i - 1]:
            for who in shot.subjects if shot.kind != "wide" else (line.speaker,):
                angle = turned(scene, i, shot, who)
                found["turned away"] += angle > 100
                found["into the lens"] += angle < 8
                found["blocked"] += blocked(scene, shot, who)
    found["short shots"] += held < 1.5
    found["starts wide"] = float(plan[0].kind == "wide")
    return found


def made_up(seed: int, people: int = 3, lines: int = 20) -> Scene:
    """A random conversation: people in a loose circle, two of them talking most."""
    rng = random.Random(seed)
    names = "ABCDE"[:people]
    places = {}
    for k, name in enumerate(names):
        angle = 2 * math.pi * k / people + rng.uniform(-0.3, 0.3)
        radius = rng.uniform(0.8, 1.6)
        places[name] = (radius * math.cos(angle), radius * math.sin(angle))
    said = []
    speaker, to = "A", "B"
    mood = "calm"
    for _ in range(lines):
        if rng.random() < 0.15 and people > 2:
            to = rng.choice([n for n in names if n != speaker])
        if rng.random() < 0.25:
            mood = rng.choice(list(MOODS))
        said.append(Line(speaker, to, round(rng.uniform(0.8, 7.0), 1), mood))
        speaker, to = (
            to,
            speaker if rng.random() < 0.8 else rng.choice([n for n in names if n != to]),
        )
    return Scene(places, said)
