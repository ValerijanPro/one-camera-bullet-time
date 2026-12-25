# Evaluation protocol

Written on 2026-12-25, **before** any number was computed. Changes after that date are listed at the bottom.

## Data
- ASPset-510 test split (CC0 1.0): 60 videos, 2 subjects, 3840x2160, 50 fps, one of three fixed cameras per video.
- Reference: the 3D joints that ship with the dataset (reconstructed from three synchronised cameras).
- InstantHMR is trained on the image sets of the SAM 3D Body annotations. ASPset-510 is not in that list, so the model has
  not seen these videos.

## Split
- Subject `1e28` (30 videos) is the **development** subject: the filter cut-off and the solver weights are chosen on it.
- Subject `8a59` (30 videos) is **held out**: it is scored once, with the settings frozen. Its numbers are the headline.
- Two subjects are few. Results are reported per video with a bootstrap interval over videos; they say nothing about body
  shapes, clothes or sports that are not in these 60 videos.

## Input to the method
One video, person boxes from RF-DETR (no reference boxes), InstantHMR medium + fit on 2 crops.
- `calibrated`: the camera's focal length and principal point are known (as from a one-off calibration).
- `uncalibrated`: nothing is known; focal = 1.05 x image diagonal, principal point = image centre.

## Variants
| name | what it adds |
|---|---|
| `raw` | InstantHMR, every frame on its own |
| `body` | + one body: a single shape and bone-length vector for the whole clip |
| `smooth` | + zero-lag low-pass filter on joint rotations and on the trajectory |
| `full` | + trajectory solved with the feet: a planted foot does not move and rests on one flat ground |

## Metrics (12 limb joints: shoulders, elbows, wrists, hips, knees, ankles)
- **PA-MPJPE**, **MPJPE** (hip midpoint aligned), mm.
- **Accel**: error of the joint acceleration against the reference, m/s^2, hip midpoint aligned.
- **Path error**: hip-midpoint path against the reference, mean distance in mm after a rigid alignment of the path (rotation and
  translation, no scale).
- **Foot skate**: speed of the estimated ankle, cm/s, in frames where the reference ankle moves slower than 10 cm/s.
- **Ground tilt**: angle between the estimated ground normal and a plane fitted to the slow reference ankles, degrees.

## Success criteria for `full` against `raw`, held-out subject, calibrated
1. Accel at least 50 % lower.
2. Foot skate at least 50 % lower.
3. Path error at least 25 % lower.
4. PA-MPJPE not worse than `raw` by more than 1 mm.

A criterion that fails is reported as failed.

## Changes
- 2026-12-25, after looking at the first ten development videos and before any held-out video was scored: in two of them a
  coach stands closer to the camera than the athlete, and "follow the tallest person" followed the coach. Nothing in a video says
  which person is meant, so the evaluation now takes that one fact from the dataset: the centre of its person box in the **first
  frame**. Every box that the method uses still comes from the detector.
- 2026-12-25, after the development runs and before any held-out video was scored:
  - `full` made the path *worse* than `smooth` on the development subject (118 against 98 mm): feet that were wrongly taken for
    planted dragged the body along the depth axis. The solver now lowers the weight of a contact that moves in 3D
    (`plant_doubt`).
  - Two descriptive metrics were added, without a criterion: the error of the **peak hand speed** and **peak foot speed** of a clip
    (km/h, both motions low-passed at 10 Hz), because the viewer displays speeds.
  - Settings **frozen**: cutoff 6 Hz; sigma_reproj 0.008, sigma_accel 6, sigma_plant 0.15, sigma_ground 0.010,
    sigma_level 2 deg, plant_speed 0.35, plant_height 0.10, plant_doubt 0.50, 20 iterations.
- 2026-12-25, after scoring: the scoring command was run a second time on both athletes with the same code and settings, to store three
  decimals instead of two. The output was identical.
