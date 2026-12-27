# Evaluation

Four questions: [does this project improve the motion?](#held-out-athlete-8a59-30-videos-6580-frames) (yes),
[can physics replace a reference?](#can-physics-replace-a-reference) (no), [can gravity tell the time?](#can-gravity-tell-the-time) (yes, if somebody jumps),
[do the hands of two people meet?](#handshakes-an-error-that-needs-no-reference) (almost, once both stand on one floor).
And a model that came later: [SAM 3D Body](#sam-3d-body-added-later).

The rules are in [PROTOCOL.md](PROTOCOL.md), the numbers of every single video in [`results_8a59.json`](results_8a59.json) (held out) and
[`results_1e28.json`](results_1e28.json) (development).

## Held-out athlete `8a59`, 30 videos, 6,580 frames

Mean over videos, 95 % bootstrap interval over videos in brackets.

**Known camera (`calibrated`)**

| | raw | body | smooth | full |
|---|---:|---:|---:|---:|
| PA-MPJPE, mm | 44.2 [41.9, 46.5] | 44.3 [42.1, 46.7] | 43.4 [41.3, 45.8] | 43.4 [41.3, 45.8] |
| MPJPE, mm | 73.4 [70.1, 76.6] | 73.3 [70.2, 76.4] | 72.4 [69.3, 75.5] | 72.4 [69.3, 75.5] |
| Accel, m/s² | 54.9 [51.3, 58.2] | 53.1 [49.5, 56.4] | 19.2 [17.6, 20.8] | 19.2 [17.6, 20.8] |
| Path, mm | 330 [289, 372] | 297 [257, 339] | 193 [162, 226] | 123 [94, 154] |
| Foot skate, cm/s | 561 [499, 625] | 390 [342, 444] | 65 [55, 76] | 39 [29, 51] |
| Peak hand speed error, km/h | 36.4 [30.1, 43.2] | 32.3 [26.0, 39.3] | 2.7 [2.1, 3.4] | 2.7 [2.1, 3.4] |
| Peak foot speed error, km/h | 38.0 [32.0, 44.5] | 32.2 [26.3, 38.5] | 1.8 [1.4, 2.3] | 1.7 [1.3, 2.0] |
| Ground tilt, deg | | | | 1.0 [0.8, 1.1] |

**Unknown camera (`uncalibrated`)**

| | raw | body | smooth | full |
|---|---:|---:|---:|---:|
| PA-MPJPE, mm | 44.1 [41.8, 46.5] | 44.2 [42.0, 46.6] | 43.4 [41.2, 45.7] | 43.4 [41.2, 45.7] |
| MPJPE, mm | 72.3 [68.9, 75.6] | 72.2 [68.9, 75.5] | 71.3 [68.1, 74.6] | 71.3 [68.1, 74.6] |
| Accel, m/s² | 54.6 [51.0, 57.8] | 52.8 [49.2, 56.1] | 19.2 [17.6, 20.8] | 19.2 [17.6, 20.8] |
| Path, mm | 417 [366, 472] | 395 [338, 455] | 273 [220, 328] | 196 [139, 257] |
| Foot skate, cm/s | 645 [574, 718] | 457 [399, 519] | 72 [59, 85] | 42 [30, 57] |
| Peak hand speed error, km/h | 44.7 [38.1, 51.5] | 38.4 [31.6, 45.9] | 2.8 [2.2, 3.6] | 2.9 [2.2, 3.6] |
| Peak foot speed error, km/h | 46.1 [39.4, 53.0] | 39.2 [32.6, 46.3] | 2.0 [1.6, 2.5] | 1.9 [1.5, 2.2] |
| Ground tilt, deg | | | | 1.2 [1.0, 1.5] |

`raw`: every frame on its own. `body`: + one shape and one set of bone lengths. `smooth`: + zero-lag 6 Hz low-pass. `full`: + path solved
with planted feet and one ground plane. The two peak speed rows are descriptive: they were added after development, before the held-out
athlete was scored, and have no criterion.

| Criterion, set in advance (`full` against `raw`, calibrated) | Result | |
|---|---|---|
| Acceleration error at least 50 % lower | 54.9 → 19.2 m/s² (−65 %) | met |
| Foot skate at least 50 % lower | 561 → 39 cm/s (−93 %) | met |
| Path error at least 25 % lower | 330 → 123 mm (−63 %) | met |
| PA-MPJPE not worse by more than 1 mm | 44.2 → 43.4 mm | met |

## Can physics replace a reference?

For an ordinary video nobody knows the truth. Three things are known anyway: bones do not stretch, a foot that stands still in the
picture stands still in 3D, and everything in the air falls at 9.81 m/s². Rules and criteria: [PROTOCOL_PHYSICS.md](PROTOCOL_PHYSICS.md),
written before the first score. Held-out athlete, scored once: 30 videos, 27 jumps in 8 of them. Raw output, frame by frame, known camera.

| | stretch | slide | fall | median g | body size | motion error | pose error |
|---|---:|---:|---:|---:|---:|---:|---:|
| InstantHMR medium + fit | 2.5 % | 572 cm/s | 13 % | 10.4 m/s² | 1.06 | 353 mm | 44.2 mm |
| InstantHMR medium | 2.4 % | 582 cm/s | 25 % | 10.8 m/s² | 1.06 | 347 mm | 44.4 mm |
| InstantHMR small | 2.5 % | 620 cm/s | 26 % | 10.4 m/s² | 1.05 | 350 mm | 46.1 mm |
| InstantHMR nano | 2.7 % | 756 cm/s | 28 % | 9.3 m/s² | 1.04 | 440 mm | 52.3 mm |
| NLF-L | 1.4 % | 352 cm/s | 14 % | 11.5 m/s² | 1.12 | 345 mm | 41.8 mm |
| three-camera reference | | | | 9.7 m/s² | 1 | | |

| Criterion, set in advance | Result | |
|---|---|---|
| The verdict of the three laws agrees with the motion error in at least 70 % of the comparisons | 63 % [55, 70] | **not met** |
| Median g of InstantHMR medium + fit within 10 % of 9.81 m/s², from at least 10 jumps | 10.38 m/s², 27 jumps | met |

- On the development athlete the first number was 74 % [68, 80]. It did not carry over.
- The same verdict agrees with the *pose* error in 74 % [67, 81]. There was no criterion for that, so it is an observation to test elsewhere.
- Within 10 % is not precise: InstantHMR makes this athlete 6 % too large, and a body that is too large falls too fast.
- InstantHMR medium + fit against NLF-L, video by video: pose +2.4 mm [0.6, 4.3], slide +220 cm/s [175, 268], motion error +8 mm [−26, 46].
- How far from its true place the athlete stands, median over the videos ([`distance.py`](distance.py), descriptive, added afterwards):
  InstantHMR medium + fit 1.4 m, NLF-L 3.4 m, at 18 m from the camera; InstantHMR is closer in 30 of 30. On the development athlete 0.2
  and 1.8 m. The motion error above does not show this, because it removes one constant offset per video.
- SAM 3D Body was added later, [see below](#sam-3d-body-added-later).

## SAM 3D Body, added later

Scored on 26 December 2026, after everything above, on the same 30 videos, person boxes and cameras ([`added.py`](added.py)). The five models above still
decide which foot stands still and when somebody is in the air, so their rows do not change and the new row can stand next to them. There
was no criterion, and nothing was tuned for it. Difference: SAM 3D Body minus the other model, mean over the videos.

| | SAM 3D Body | against InstantHMR medium + fit | lower in | against NLF-L | lower in |
|---|---:|---:|---:|---:|---:|
| pose error | 37.5 mm | −6.6 [−7.4, −5.9] | 30 of 30 | −4.2 [−6.1, −2.3] | 27 of 30 |
| slide | 282 cm/s | −290 [−330, −252] | 30 of 30 | −70 [−104, −37] | 22 of 30 |
| stretch | 2.1 % | −0.4 [−0.5, −0.3] | 27 of 30 | +0.7 [+0.5, +1.0] | 5 of 30 |
| motion error | 252 mm | −101 [−134, −69] | 27 of 30 | −93 [−124, −61] | 28 of 30 |
| distance from the true place (median 1.7 m) | | +0.35 m [+0.26, +0.45] | 2 of 30 | −1.67 m [−1.79, −1.56] | 30 of 30 |

Median g 10.9 m/s² (27 jumps), body size 1.08.

With this project on top, known camera, settings unchanged since they were chosen for InstantHMR on the development athlete:

| | InstantHMR, raw | InstantHMR, full | SAM 3D Body, raw | SAM 3D Body, full |
|---|---:|---:|---:|---:|
| PA-MPJPE, mm | 44.2 | 43.4 | 37.5 | 37.1 |
| MPJPE, mm | 73.4 | 72.4 | 69.5 | 69.1 |
| Accel, m/s² | 54.9 | 19.2 | 35.5 | 18.3 |
| Path, mm | 330 | 123 | 234 | 112 |
| Foot skate, cm/s | 561 | 39 | 286 | 26 |
| Peak hand speed error, km/h | 36.4 | 2.7 | 19.5 | 2.4 |
| Peak foot speed error, km/h | 38.0 | 1.7 | 19.9 | 1.5 |

What to keep in mind: only the body decoder runs, without the second look at each hand that Meta's `full` mode takes (on three frames the two modes differed
by 0 to 18 cm, mostly in where the person stands); the weights are a half-precision copy; one athlete. Per video:
[`results_added_8a59.json`](results_added_8a59.json).

## Can gravity tell the time?

**On real slow motion.** [One video](https://www.youtube.com/watch?v=LAmF-qF_ifk) shows 15 backflips, each at full speed and then slowed down, so the true
factor can be counted: 8 slow frames for every fast one (7.55 in flip 11). Rules, written first: [PROTOCOL_FLIPS.md](PROTOCOL_FLIPS.md). Every flip:
[`results_flips.json`](results_flips.json), made by [`flips.py`](flips.py).

| | Answers | Median error | Largest error | Criterion: error ≤ 10 %, 10 answers of 15 |
|---|---:|---:|---:|---|
| SAM 3D Body, first clock | 11 of 15 | 4.0 % | 9.1 % | met |
| InstantHMR, first clock | 8 of 15 | 3.1 % | 17.9 % | **not met**, too few answers |
| SAM 3D Body, clock as it is now | 15 of 15 | 2.9 % | 9.3 % | met |
| InstantHMR, clock as it is now | 12 of 15 | 2.9 % | 9.1 % | met |

The clock was changed once, after flip 15 only: heights are now read along the vertical of the picture. Without flip 15 the last two rows are
14 of 14 with 3.0 % and 11 of 14 with 2.5 %. No answer means that the program says nothing, not that it guesses. All 15 flips are by one person in front
of one camera.

*Is the fast version real time?* Nobody says so. In the fast full twist the body falls at 10.0 m/s² (SAM 3D Body) and 10.7 m/s² (InstantHMR), which fits.

**On paper.** The 60 test videos of ASPset-510 run in real time. [`clock.py`](clock.py) divides their frame rate by 1, 4 and 8 and asks how slow they are.

| Slowed by | Videos with a jump it accepts | Median | Range |
|---|---:|---:|---|
| 1× | 0 of 60 | | no false alarm |
| 4× | 7 of 60 | 4.00× | 3.66 to 4.89 |
| 8× | 7 of 60 | 8.00× | 7.32 to 9.79 |

This is a check, not a held-out test: the clock was written after both athletes had been seen. One of the seven jumps, which the first
clock did not answer, comes out 22 % off. Per video: [`results_clock.json`](results_clock.json).

## Handshakes: an error that needs no reference

When two people shake hands, their palms touch. A reconstruction that puts the two hands apart is wrong by that much, and nobody needs a reference to say so.
At the [G20 summit in New Delhi](https://www.youtube.com/watch?v=SVB66nWk9dQ) one host received 38 guests on one stage, in front of one camera that does not
move. Rules, written first: [PROTOCOL_HANDSHAKES.md](PROTOCOL_HANDSHAKES.md). Every greeting: [`results_handshakes.json`](results_handshakes.json), made by
[`handshakes.py`](handshakes.py).

Gap between the two palms, median over the frames of a grip, then over 37 greetings:

| | alone | across, depth | same floor | across, depth | smaller in | Criterion: at most half |
|---|---:|---:|---:|---:|---:|---|
| SAM 3D Body | 21.1 cm | 3.0, 21.1 | 6.7 cm | 2.5, 5.2 | 34 of 37 | met |
| InstantHMR | 24.4 cm | 3.5, 24.2 | 9.8 cm | 3.4, 8.3 | 34 of 37 | met |

*Alone*: each body where the model puts it. *Same floor*: the guest is scaled about the camera until both stand on one floor; this changes nothing in the
picture, and the hands have no say in it. The best possible value is about 4 cm, because the hand of the body model is 4 cm thick and the gap is measured from
middle to middle.

- **One greeting is missing.** While the hands of Luiz Inácio Lula da Silva and the host are together, only the closer camera is shown, and the rule asks for the wide one.
- **In three greetings the gap grew.** With SAM 3D Body: Sheikh Hasina (4 to 9 cm), Joko Widodo (8 to 13 cm), Li Qiang (3.4 to 4.0 cm). With InstantHMR:
  Joko Widodo (5 to 11 cm), Olaf Scholz (7 to 10 cm), Pravind Jugnauth (8 to 10 cm).
- The largest gap that stays, 15 cm (InstantHMR: 22 cm), belongs to a guest in a robe that reaches the floor. The feet are hardly visible, and
  the floor is found from the feet. That is a likely reason, not a tested one.
- Where a gap comes from: the more the two bodies disagree about the floor, the further apart are the hands (correlation 0.95 over the 37 greetings; computed afterwards).
- **A small gap does not prove a good body.** This tests one point on each person, on one stage, with a flat floor.

**How long is a grip?** Start and end were read off the frames by eye in ten greetings, then compared with the program. Median error 0.07 s, so the criterion
(0.2 s) is met. But it was a soft criterion: 13 of the 20 times are within 0.2 s, and the worst is 23 s off, because the guest hides the hands and the program
takes that for the end. A hug can also count as a grip. The lengths are in the file, and **no single one of them should be quoted**.

**How repeatable is it?** The same person, the host, is measured in all 37 greetings: 1.70 m with SAM 3D Body (5th to 95th percentile 1.69 to 1.71), 1.70 m with
InstantHMR (1.69 to 1.72). Repeatable is not the same as right: one camera cannot know the absolute size, and nothing here checks it.

One thing was changed on the way. After a hug, the program took the guest for the host in the greetings of Mohamed bin Zayed Al Nahyan and, in the closer
shot, of Lula. This showed in the pictures, after the results of eight other greetings had been seen. The host now is whoever stands on the right during the grip. It
changed one gap, from 6.0 to 6.6 cm.

The numbers are about hands and centimetres. They say nothing about how people get along.

## What the numbers do not say

- Two athletes, one field, tripod cameras. Other body shapes, clothes and places are untested.
- The reference is itself an estimate from three cameras. Its own jitter sets a floor: filtered at 6 Hz and scored against
  itself, it reaches 15.7 m/s² acceleration error.
- MPJPE contains a constant part, because ASPset and MHR do not put hips and shoulders in exactly the same place.
- These numbers cannot be compared with tables on 3DPW or EMDB: other people, other joints, other frame rate.

## Reproduce

```bash
# test split of ASPset-510 (1.4 GB, CC0), unpacked to data/ASPset-510/test/{videos,cameras,joints_3d,boxes}
for part in videos cameras joints_3d boxes; do
  curl -L https://archive.org/download/aspset510/aspset510_v1_test-$part.tar.gz | tar xz -C data
done

python -m eval.infer --out cache                                   # GPU; 13,708 frames of 4K video
python -m eval.run --cache cache --subject 1e28                    # development athlete
python -m eval.run --cache cache --subject 8a59                    # held-out athlete

# NLF-L: nlf_l_multi_0.3.2.patch6.torchscript from github.com/isarandi/nlf/releases, for non-commercial research
export NLF_MODEL=path/to/nlf_l.torchscript
python -m eval.models --cache cache --out cache/models             # GPU; five models on the same frames
python -m eval.physics --models cache/models --subject 1e28        # development athlete
python -m eval.physics --models cache/models --subject 8a59        # held-out athlete
python -m eval.distance --models cache/models
python -m eval.clock --cache cache

# SAM 3D Body: set the variables described in bullettime/sam3dbody.py
python -m eval.sam3dbody --cache cache --out cache/sam --subject 8a59    # GPU
python -m eval.added --cache cache --added cache/sam --subject 8a59

# handshakes: CLIPS holds 00.mp4 to 37.mp4, cut as handshakes.py describes; boxes first, then the two models on a GPU
for m in boxes sam-3d-body instanthmr; do python -m eval.handshakes --clips CLIPS --cache cache/g20 --infer $m; done
python -m eval.handshakes --cache cache/g20 --write
python -m eval.handshakes_figure

# rebuilds docs/data; FOLDER holds the clips listed in footage.json, downloaded by hand
python -m eval.make_demo --footage FOLDER --cache cache/demo
```

`ASPSET_DIR` points to another dataset folder. Tuning on `8a59` would make its numbers meaningless; use `1e28`.
