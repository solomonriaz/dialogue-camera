import itertools
import math

import pytest

from autoscene import (  # fmt: skip
    Line,
    Scene,
    Shot,
    blocked,
    cost,
    cut,
    flipped,
    front,
    greedy,
    jump,
    made_up,
    plan,
    review,
    screen,
    shots,
)


def test_screen():
    shot = Shot("medium", ("A",), (0.0, 0.0), (1.0, 0.0), 90)
    assert screen(shot, (1.0, 0.0)) == pytest.approx(0)
    assert screen(shot, (1.0, -1.0)) == pytest.approx(1)  # to the right of where the camera looks
    assert screen(shot, (1.0, 1.0)) == pytest.approx(-1)
    assert screen(shot, (-1.0, 0.0)) is None


def test_every_shot_shows_its_people():
    for seed in range(20):
        scene = made_up(seed, people=2 + seed % 3)
        for i in range(len(scene.lines)):
            for shot in shots(scene, i):
                for who in shot.subjects:
                    x = screen(shot, scene.places[who])
                    assert x is not None and abs(x) <= 1, (seed, i, shot.kind)


def test_blocked_and_jumps():
    scene = Scene({"A": (0.0, 0.0), "B": (2.0, 1.5), "C": (1.0, 0.1)}, [Line("A", "B", 3.0)])
    shot = Shot("medium", ("A",), (3.0, 0.0), (0.0, 0.0), 38)
    assert blocked(scene, shot, "A")
    assert not blocked(scene, shot._replace(shoulder="C"), "A")
    a = Shot("medium", ("A",), (0.0, 2.0), (0.0, 0.0), 38)
    near = Shot("medium", ("A",), (2 * math.sin(0.17), 2 * math.cos(0.17)), (0.0, 0.0), 38)
    far = Shot("medium", ("A",), (2 * math.sin(0.7), 2 * math.cos(0.7)), (0.0, 0.0), 38)
    assert jump(scene, a, near) and not jump(scene, a, far) and not jump(scene, a, a)
    assert not jump(scene, a, near._replace(kind="close-up"))


def test_sides_of_the_line():
    scene = Scene({"A": (0.0, 0.0), "B": (2.0, 0.0)}, [Line("A", "B", 3.0), Line("B", "A", 3.0)])
    left, right = [s for s in shots(scene, 0) if s.kind == "two-shot"]
    assert flipped(scene, left, right, 1) == 1 and flipped(scene, left, left, 1) == 0
    first = [s for s in shots(scene, 0) if s.kind == "over the shoulder"]
    second = [s for s in shots(scene, 1) if s.kind == "over the shoulder"]
    same_side = [(a, b) for a in first for b in second if flipped(scene, a, b, 1) == 0]
    assert len(same_side) == 2  # shot and reverse shot, on one side of the line or on the other


@pytest.mark.parametrize("seed", range(6))
def test_plan_is_the_cheapest(seed):
    scene = made_up(seed, people=2 + seed % 2, lines=4)

    def price(shots_):
        return sum(cost(scene, i, s) for i, s in enumerate(shots_)) + sum(cut(scene, i, shots_[i - 1], shots_[i]) for i in range(1, len(shots_)))  # fmt: skip

    best = min(price(p) for p in itertools.product(*[shots(scene, i) for i in range(4)]))
    assert price(plan(scene)) == pytest.approx(best)
    assert price(greedy(scene)) >= best - 1e-9


def test_plans_keep_the_rules():
    for seed in range(30):
        scene = made_up(seed, people=2 + seed % 3)
        found = review(scene, plan(scene))
        assert found["flips"] == found["jump cuts"] == found["blocked"] == found["turned away"] == 0
    camera = made_up(1)
    simple = review(camera, [front(camera, i) for i in range(len(camera.lines))])
    assert simple["into the lens"] > 0


def test_one_line_and_two_people():
    scene = Scene({"A": (0.0, 0.0), "B": (1.5, 0.0)}, [Line("A", "B", 2.0, "angry")])
    (only,) = plan(scene)
    assert only.kind == "wide"  # a scene starts wide
    longer = Scene(scene.places, [Line("A", "B", 2.0), Line("B", "A", 3.0, "angry")])
    assert plan(longer)[1].kind in ("close-up", "over the shoulder", "medium")
