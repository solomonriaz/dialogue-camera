"""Four ways to place the cameras, on 900 made-up scenes, and a storyboard of one. Writes results.json and
storyboard.svg."""

import json
import math
import random
import sys
import time
from collections import Counter
from pathlib import Path

from autoscene import front, greedy, made_up, plan, review, screen, shots


def random_good(scene):
    """For each line one of its good shots, at random, with one random generator for the whole scene."""
    rng = random.Random(repr(scene.places))
    return [rng.choice(shots(scene, i)) for i in range(len(scene.lines))]


WAYS = {
    "autoscene": plan,
    "one line at a time": greedy,
    "a random good shot": random_good,
    "in front of the speaker": lambda scene: [front(scene, i) for i in range(len(scene.lines))],
}


def compare():
    totals = {way: Counter() for way in WAYS}
    seconds = Counter()
    minutes = 0.0
    for people in (2, 3, 4):
        for seed in range(300):
            scene = made_up(1000 * people + seed, people=people)
            minutes += sum(line.seconds for line in scene.lines) / 60
            for way, make in WAYS.items():
                begin = time.perf_counter()
                shots_ = make(scene)
                seconds[way] += time.perf_counter() - begin
                totals[way].update(review(scene, shots_))
    return {
        way: {
            **{k: int(v) for k, v in counts.items()},
            "cuts per minute": round(counts["cuts"] / minutes, 1),
            "ms per scene": round(1000 * seconds[way] / 900, 2),
        }
        for way, counts in totals.items()
    }


def storyboard(seed=7, frames=8):
    """From above: the people and the cameras, numbered in the order in which they are first used. Next to it the
    picture of each line, with everybody that is in it."""
    scene = made_up(seed, people=3, lines=frames)
    chosen = plan(scene)
    order = list(dict.fromkeys(chosen))
    colors = {"A": "#b5473a", "B": "#3b6fb5", "C": "#5a8f4a", "D": "#c9a227"}
    font = 'font-family="sans-serif"'
    parts = []
    near = [s.camera for s in order if s.kind != "wide"] + list(scene.places.values())
    lo_x, hi_x = min(p[0] for p in near) - 0.7, max(p[0] for p in near) + 0.7
    lo_y, hi_y = min(p[1] for p in near) - 0.7, max(p[1] for p in near) + 0.7
    scale = 300 / max(hi_x - lo_x, hi_y - lo_y)

    def at(p):
        return 20 + (p[0] - lo_x) * scale, 50 + (hi_y - p[1]) * scale

    def inside(p):
        """A point at the edge of the view, on the way to p, for cameras that stand far away."""
        x, y = at(p)
        cx, cy = at(((lo_x + hi_x) / 2, (lo_y + hi_y) / 2))
        t = min(
            1.0,
            *(
                k
                for k in (
                    (300 + 20 - cx) / (x - cx) if x > cx else 1e9,
                    (20 - cx) / (x - cx) if x < cx else 1e9,
                    (350 - cy) / (y - cy) if y > cy else 1e9,
                    (50 - cy) / (y - cy) if y < cy else 1e9,
                )
                if k > 0
            ),
        )
        return cx + t * (x - cx), cy + t * (y - cy)

    parts.append(f'<text x="20" y="30" {font} font-size="14">From above: people and cameras</text>')
    parts.append('<rect x="20" y="50" width="300" height="300" fill="none" stroke="#ccc"/>')
    for number, shot in enumerate(order, 1):
        (cx, cy), (tx, ty) = inside(shot.camera), at(shot.target)
        far = (
            ""
            if inside(shot.camera) == at(shot.camera)
            else f" ({math.dist(shot.camera, shot.target):.1f} m)"
        )
        parts.append(
            f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="#999" stroke-dasharray="3 3"/>'
        )
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="9" fill="#333"/><text x="{cx:.1f}" y="{cy + 4:.1f}" {font} font-size="11" fill="white" text-anchor="middle">{number}</text>'
        )
        if far:
            parts.append(
                f'<text x="{cx + 12:.1f}" y="{cy + 4:.1f}" {font} font-size="11">{shot.kind}{far}</text>'
            )
    for name, p in scene.places.items():
        x, y = at(p)
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="{colors[name]}"/><text x="{x:.1f}" y="{y + 4:.1f}" {font} font-size="12" fill="white" text-anchor="middle">{name}</text>'
        )
    left, width, height = 350, 170, 96
    parts.append(f'<text x="{left}" y="30" {font} font-size="14">The picture for each line</text>')
    for i, (line, shot) in enumerate(zip(scene.lines, chosen)):
        fx, fy = left + (i % 4) * (width + 12), 50 + (i // 4) * (height + 44)
        parts.append(
            f'<clipPath id="frame{i}"><rect x="{fx}" y="{fy}" width="{width}" height="{height}"/></clipPath>'
        )
        parts.append(f'<rect x="{fx}" y="{fy}" width="{width}" height="{height}" fill="#f1efe9"/>')
        parts.append(f'<g clip-path="url(#frame{i})">')
        for name, p in sorted(
            scene.places.items(), key=lambda item: -math.dist(item[1], shot.camera)
        ):
            x = screen(shot, p)
            if x is None or abs(x) > 1.3:
                continue
            r = max(8.0, min(34.0, 30 / max(math.dist(p, shot.camera), 0.3)))
            px, py = fx + width / 2 + x * width / 2, fy + height * 0.62
            parts.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.1f}" fill="{colors[name]}"/><text x="{px:.1f}" y="{py + 4:.1f}" {font} font-size="11" fill="white" text-anchor="middle">{name}</text>'
            )
        parts.append("</g>")
        parts.append(
            f'<rect x="{fx}" y="{fy}" width="{width}" height="{height}" fill="none" stroke="#555"/>'
        )
        parts.append(
            f'<text x="{fx}" y="{fy + height + 15}" {font} font-size="11">{i + 1}. {line.speaker} to {line.to}, {line.mood}, {line.seconds} s</text>'
        )
        parts.append(
            f'<text x="{fx}" y="{fy + height + 29}" {font} font-size="11" fill="#555">camera {order.index(shot) + 1}: {shot.kind}</text>'
        )
    full_width, full_height = left + 4 * (width + 12), 50 + 2 * (height + 44) + 10
    Path("storyboard.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{full_width}" height="{full_height}" viewBox="0 0 {full_width} {full_height}">'
        + "".join(parts)
        + "</svg>"
    )


def main():
    results = compare()
    storyboard()
    Path("results.json").write_text(json.dumps(results, indent=1))
    json.dump(results, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
