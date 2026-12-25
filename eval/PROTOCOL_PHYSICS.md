# Protocol: can physics judge a model when there is no ground truth?

Written on 2026-12-25, **before** any of the scores below was computed. Changes after that are listed at the bottom.

## Question
For an ordinary video nobody has a 3D reference, so nobody can say which model did better on it. Three things are known anyway:

1. **Bones do not stretch.** The length of a forearm is the same in every frame.
2. **A foot that stands still in the picture stands still in 3D.** (Fixed camera.)
3. **Everything in the air falls at 9.81 m/s².** The centre of mass follows a parabola, whatever the limbs do.

Do these three laws pick the same winner as a three-camera reference would?

## Models
The same frames, the same person boxes (RF-DETR) and the same calibrated camera for all. Raw output, every frame on its own, no smoothing.

| name | what it is |
|---|---|
| `instanthmr-medium-fit` | InstantHMR medium with its kinematic fit on two crops |
| `instanthmr-medium`, `-small`, `-nano` | InstantHMR, network alone |
| `nlf-l` | Neural Localizer Fields, large, its SMPL output |

SAM 3D Body belongs in this table. Its weights need a personal approval from Meta, so it is not here yet.

## Scores without a reference (per video)
Joints: shoulders, elbows, wrists, hips, knees, ankles, head. "Consensus" is the median of all models.
- **stretch**, %: standard deviation / mean of the length over the video, averaged over eight limb bones.
- **slide**, cm/s: 3D speed of an ankle while its consensus position in the picture moves slower than 0.10 body heights per second.
- **fall**, %: |a / g - 1|, where a is the downward acceleration of the centre of mass (de Leva 1996 segment masses) from a parabola
  fitted to each flight. A flight: both consensus ankles at least 7 cm above their standing height for 10 frames or more.
- **verdict**: the mean of the model's ranks in `stretch` and `slide`, and in `fall` if the video has a flight.

## Errors with the reference (per video)
- **motion error**, mm: distance of the 12 limb joints from the reference in camera space, after removing one constant offset per video.
- **pose error**, mm: PA-MPJPE.

## Test
For each video and each pair of models: does the verdict prefer the model with the smaller error? Ties in the verdict count one half.
Development: subject `1e28`. Held out: subject `8a59`, scored once with everything frozen. Interval: bootstrap over videos.

**Criterion:** on the held-out subject the verdict agrees with the **motion error** in at least 70 % of the comparisons and the 95 %
interval stays above 50 %. For the pose error there is no expectation: a stable but wrong pose breaks no law of physics.

## Known before the start
- On the development subject the reference itself falls at 7.8 to 9.8 m/s² in the five clean flights found in a first look. `fall` can
  only be as good as that, and this dataset has few jumps.
- `instanthmr-medium-fit` was already scored against the reference on both subjects in the first study (PROTOCOL.md).

## Changes
- 2026-12-25, after looking at the development subject and before any held-out video was scored:
  - The first flight detector found 57 "flights" in 30 videos; most were not jumps, and jitter in depth drowned the fall. Now the body
    is first moved along its viewing ray to a slowly changing depth (3 Hz), the ankles are low-passed at 10 Hz, a flight lasts 0.2 to
    1.0 s, and the consensus itself must be on a parabola (5 to 15 m/s², at most 15 mm off). 30 flights in 10 videos are left.
  - `fall` uses the median acceleration of all flights in a video, not the mean of the single deviations.
  - Development result: verdict against motion error 74 % [68, 80].
  - New question, because the development subject showed it: **can gravity measure?** For every model: the median g over all flights,
    how far it is from the reference's g jump by jump, and how large the model makes the body compared with the reference. On the
    development subject `instanthmr-medium-fit` measured 9.59 m/s² (reference 9.68), and `nlf-l`, which makes the body 7 % too large,
    measured 10.43, 8 % above the reference.
  - **Second criterion**, held-out subject: the median g of `instanthmr-medium-fit` is within 10 % of 9.81 m/s², from at least 10 flights.
    If there are fewer flights, the question stays open.
  - Everything is **frozen** from here on.
