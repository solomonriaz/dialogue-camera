# dialogue-camera

[![tests](https://github.com/solomonriaz/dialogue-camera/actions/workflows/tests.yml/badge.svg)](https://github.com/solomonriaz/dialogue-camera/actions/workflows/tests.yml)

Places the cameras and cuts of a dialogue scene by the rules of film, from the lines and where people stand. In 900 made-up conversations, no cut swaps the sides of the people who talk, no cut jumps, and no face is hidden behind someone. A camera that simply stands in front of the speaker looks at a face blocked by the listener in 17,603 of 18,000 shots. Random good shots, one per line, swap people's sides at 6,563 cuts.

![The cameras of a scene with three people, seen from above, and the picture that each line gets](storyboard.svg)

```python
from autoscene import Line, Scene, plan, review

scene = Scene(
    {"Anna": (0.0, 0.0), "Ben": (1.6, 0.2), "Cara": (0.7, 1.5)},
    [
        Line("Anna", "Ben", 3.0),
        Line("Ben", "Anna", 2.4),
        Line("Anna", "Ben", 4.5, "angry"),
        Line("Cara", "Anna", 2.5),
        Line("Anna", "Cara", 3.5, "sad"),
    ],
)
shots = plan(scene)
for line, shot in zip(scene.lines, shots):
    who, (x, y) = "/".join(shot.subjects), shot.camera
    print(f"{line.speaker:5} {shot.kind:18} {who:14} camera at ({x:5.2f}, {y:5.2f})")
print(review(scene, shots))
```

```
Anna  wide               Anna/Ben/Cara  camera at ( 1.57, -5.88)
Ben   over the shoulder  Ben            camera at (-0.74, -0.55)
Anna  close-up           Anna           camera at ( 1.18,  0.76)
Cara  over the shoulder  Cara           camera at ( 0.07, -0.92)
Anna  close-up           Anna           camera at (-0.02,  1.40)
{'flips': 0.0, 'jump cuts': 0.0, 'turned away': 0.0, 'into the lens': 0.0, 'blocked': 0.0, 'short shots': 0.0, 'cuts': 4.0, 'starts wide': 1.0}
```

## Inspired by CD Projekt Red

At GDC 2016, Piotr Tomsinski of CD Projekt Red gave the talk [Behind the Scenes of Cinematic Dialogues in The Witcher 3: Wild Hunt](https://gdcvault.com/play/1023285/Behind-the-Scenes-of-the). Its summary says that dialogues are one of the main ways in which their games tell a story. [PC Gamer's report](https://pcgamer.com/most-of-the-witcher-3s-dialogue-scenes-was-animated-by-an-algorithm) on the talk counts 35 hours of dialogue, says that a team of 14 worked on the dialogue system, and that most of the dialogue scenes were made by an algorithm. I wanted to find out how much of what a camera operator knows can be written down as rules, and what an algorithm needs to follow them over a whole scene. This is an independent project. It is not affiliated with CD Projekt Red.

## How it works

- **Shots.** For each line there are twelve shots: over the listener's shoulder onto the speaker, a close-up and a medium shot of the speaker, a two-shot of both, a reaction of the listener over the speaker's shoulder, each from either side of the line between the two, and a wide shot of everybody from either side.
- **What a shot costs.** A face that is turned away from the camera (more than 100 degrees), looks straight into the lens (less than 8 degrees), or is hidden behind someone else costs a lot. So does a framing that does not fit the mood: a calm line wants a medium shot, a sad, tense or angry one a close-up. The first line wants a wide shot, and a reaction instead of the speaker costs a little.
- **What a cut costs.** Every cut costs a little, and more around lines shorter than 1.5 seconds. Two people who swap sides on the screen cost a lot. This is the 180 degree rule: the camera stays on one side of the line between the people who talk, and their places outside of the picture count too, because they decide where a person looks. A cut to the same person, in the same size, from less than 30 degrees away, looks like a jump and costs a lot too.
- **The whole scene at once.** The cheapest sequence of shots is found with the Viterbi algorithm: for each line and each of its shots, the cheapest way to get there from the line before. The tests compare it with all sequences of four lines. The idea of rules of film for a computer that places cameras goes back at least to [The Virtual Cinematographer](https://doi.org/10.1145/237170.237259) by He, Cohen and Salesin (1996).

## Results

From `results.json`, written by `python benchmark.py` (about 8 seconds): 300 conversations each with 2, 3 and 4 people, 20 lines each, of 0.8 to 7 seconds. The review counts the same rules that the costs use. So it shows how often the other ways break them, and that autoscene keeps them.

| Way | Flips | Jump cuts | Faces blocked | Into the lens | Shots under 1.5 s | Starts wide | Cuts per minute | ms per scene |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| autoscene | 0 | 0 | 0 | 1 | 870 | 858 | 13.0 | 7.74 |
| one line at a time | 0 | 0 | 0 | 7 | 1,705 | 900 | 14.4 | 1.0 |
| a random good shot | 6,563 | 1,388 | 1,440 | 1,646 | 1,822 | 158 | 14.4 | 0.12 |
| in front of the speaker | 1,643 | 0 | 17,603 | 18,000 | 1,855 | 0 | 14.6 | 0.01 |

Flips and jump cuts count cuts. Faces blocked and into the lens count shots. No way showed a face turned away. One line at a time uses the same costs as autoscene, but for each line it takes the shot that is cheapest after the shot before. That is enough to keep the rules here. Looking at the whole scene halves the shots under 1.5 seconds (870 against 1,705) and cuts less often.

## Where it fails

- **Only the cut before counts.** The rule about sides looks at one cut. Over several cuts, two people can still end up on swapped sides, as A and B do between lines 4 and 7 in the picture, after the conversation turned to C.
- **Made-up rules, made-up costs.** The numbers in the costs are mine. A camera operator would weigh them differently from scene to scene, and nobody judged the pictures but these rules.
- **People stand still.** Everybody keeps their place for the whole scene, and the cameras do not move during a shot.
- **The ground is flat.** Heights, walls and furniture are not there, so nothing but people can hide a face.
- **More time for more shots.** Each line has a few shots and each pair of them is compared, so a longer scene takes longer in proportion (7.74 ms for 20 lines).

## Run it

```
git clone https://github.com/solomonriaz/dialogue-camera
cd dialogue-camera
pip install -e ".[dev]"
pytest
python benchmark.py
```

## Limitations

- One shot for each line. A long line is not split into the speaker and a reaction.
- People are points with a direction. There are no bodies, heads or eyes to frame.
- No lenses or heights. A shot is a place on the floor, a point to look at and a field of view.

## License

MIT, for the code in this repository.
