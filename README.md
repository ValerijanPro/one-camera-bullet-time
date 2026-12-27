# One-Camera Bullet Time

[![A backflip with a full twist, filmed by one camera. Time freezes in mid-air, the meadow stays behind, and the camera circles the upside-down 3D body](docs/media/hero.webp)](https://valerijanpro.github.io/one-camera-bullet-time/)

**An ordinary video, one camera. Time freezes in mid-air, you step out of the camera and walk around the athlete.**
Human mesh recovery (HMR) on your own GPU, shown in the browser. Nothing is uploaded.

### [▶ Open the live demo](https://valerijanpro.github.io/one-camera-bullet-time/) &nbsp;·&nbsp; drag to step out of the camera

The film trick needs a ring of cameras. Here there is one. The body wears its own clothes: what the camera does not see at this moment, it remembers from another
moment of the clip. A **striped suit** marks what the camera never saw at all, so you can always tell observation from inference.

## Gravity is the clock

The flip above is a slow-motion clip, and nothing in the file says how slow. Speeds measured from it would be nonsense. But **everything in the air falls at
9.81 m/s²**. The centre of mass has to follow a parabola (the dashed line), so its shape gives the time back: the clip runs **7.9 times slower than life**.

Is that right? [The same video](https://www.youtube.com/watch?v=LAmF-qF_ifk) shows every trick at full speed first, so the frames can be counted. The answer is 8.
It has 15 backflips, and gravity was asked about all of them:

| 15 backflips, slowed down 8 times | Answers | Median error | Largest error |
|---|---:|---:|---:|
| SAM 3D Body | **15 of 15** | **2.9 %** | 9.3 % |
| InstantHMR | 12 of 15 | 2.9 % | 9.1 % |

The criterion was written down first. My first version met it with one model and missed it with the other; what I changed, and every single flip, is in
[`eval/`](eval/README.md#can-gravity-tell-the-time). It needs a real jump. If there is none, the tool says nothing: in 60 ordinary videos it raised no false alarm.
A learned way to read the real frame rate from a video, without a jump: [The Pulse of Motion](https://arxiv.org/abs/2603.14375) (2026).

## Dances that went viral

[![K-pop choreography in neon light. The dancer freezes and the camera walks around](docs/media/idol.webp)](https://valerijanpro.github.io/one-camera-bullet-time/?clip=idol)

The choreography of *Your Idol* from KPop Demon Hunters, in [a tutorial by JuanFe Castro](https://www.youtube.com/watch?v=rtZEKlbNbp4&t=484s).

[![Jerusalema dance challenge. The dancer freezes in mid-step with a trail of ghosts behind, and the camera walks around](docs/media/jerusalema.webp)](https://valerijanpro.github.io/one-camera-bullet-time/?clip=jerusalema)

The Jerusalema dance challenge, from [a tutorial with a million views](https://www.youtube.com/watch?v=B__WpUA7Zm8). The blue
and orange lines are the paths of the left and right hands and feet; the shapes behind are where the body was a moment ago.

## Two people, one floor

[![A handshake at the G20 summit. Time freezes, two plain 3D bodies replace the two people, and the camera walks around them; a line on the floor shows how far apart they stand](docs/media/handshake.webp)](https://valerijanpro.github.io/one-camera-bullet-time/?clip=handshake)

G20 summit, New Delhi, 2023: Narendra Modi receives Joe Biden. Each of them is reconstructed alone, and one camera sees distance badly, so how wrong is it? A handshake
gives the answer away: **the palms touch**. The gap between the two hands in 3D is an error that anybody can measure, without a reference.

Straight from the model, SAM 3D Body, the hands are 27 cm apart. But both people stand on the same floor. With both bodies put on one
([`pair.py`](bullettime/pair.py)), the gap falls to 4 cm, which is what two palms that touch should give.

One handshake proves little. The same host received 38 guests on that stage, one after the other, so all of them were measured:

| Gap between two palms that touch, median of 37 handshakes | Each body alone | Both on one floor | Smaller in |
|---|---:|---:|---:|
| SAM 3D Body | 21.1 cm | **6.7 cm** | 34 of 37 |
| InstantHMR | 24.4 cm | 9.8 cm | 34 of 37 |

<details>
<summary><b>Every greeting, one by one</b></summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/handshakes-dark.svg">
  <img src="docs/media/handshakes-light.svg" alt="37 handshakes. For each, two dots: the gap between the palms with each body alone, up to 93 cm, and with both on one floor, 3 to 15 cm">
</picture>

</details>

The criterion, at most half the gap, was written down before the first number. With each model the gap grew in three greetings, and the 38th has no
wide shot of the handshake. What else went wrong is in [`eval/`](eval/README.md#handshakes-an-error-that-needs-no-reference).

The bodies are plain on purpose: this measures a handshake and does not make pictures of people that no camera took.

## From the front, every model is right

[![The same dance as three skeletons. From the original camera they coincide; from the side they come apart](docs/media/compare.webp)](https://valerijanpro.github.io/one-camera-bullet-time/?clip=idol)

InstantHMR, SAM 3D Body and NLF on the same video. Seen from the camera they lie on top of each other. **Walk around, and the raised hand is in three
places, up to 49 cm apart.** In the two dances, two models typically differ by 1 to 4 cm across the picture and by 4 to 17 cm in depth
(medians over all joints); upside down in the flip, by 2 to 5 cm and by 16 to 39 cm. That is why overlays on the video say so little about a 3D model. One reason is size: a body that is made 10 % too large
has to stand 10 % further away to fill the same pixels. *Compare models* in the demo shows it.

Who is right, one camera cannot tell, so here are three. Raw output, frame by frame, on 30 videos of an athlete that was not used for any decision, against a three-camera reference:

| | SAM 3D Body | InstantHMR-M + fit | NLF-L | Reference |
|---|---:|---:|---:|---:|
| Pose error, PA-MPJPE | **37.5 mm** | 44.2 mm | 41.8 mm | |
| Speed of a foot that stands still | **282 cm/s** | 572 cm/s | 352 cm/s | |
| Path error, where the athlete is over time | **252 mm** | 353 mm | 345 mm | |
| Bones changing length | 2.1 % | 2.5 % | **1.4 %** | |
| Body size | 1.08× | **1.06×** | 1.12× | 1 |
| How fast a jump falls (27 jumps) | 10.9 m/s² | **10.4 m/s²** | 11.5 m/s² | 9.7 m/s² |
| How far from the true spot (18 m from the camera) | 1.7 m | **1.4 m** | 3.4 m | |

- **SAM 3D Body is the most accurate**: a better pose than InstantHMR in 30 of 30 videos and than NLF in 27 of 30. That is why it made the bodies in the demo.
- **InstantHMR is the default** all the same. It needs no approval from Meta to download, and it is much lighter: 1.5 ms per person instead of 416 ms, both
  [as published](docs/landscape.md).
- All three make this athlete too large, and all three let a planted foot slide by metres per second. What helps against that comes [next](#what-this-project-adds-to-the-model).
- SAM 3D Body was added after the other two had been scored, runs with its body decoder only, and from a half-precision copy of its weights.
  Per video: [`eval/`](eval/README.md#sam-3d-body-added-later).

**A test that failed.** I hoped that three laws of physics (bones do not stretch, a planted foot stands still, bodies fall at g) could pick the
better model for *any* video, without a reference. The criterion, written down first, was 70 % agreement with the measured motion error.
The result was **63 % [55, 70]**. So physics catches errors, but does not replace ground truth. Everything about it: [`eval/`](eval/README.md#can-physics-replace-a-reference).

## What this project adds to the model

A single-image model has no memory. Run it on every frame and the pose is good, but the person jitters, slides and jumps back and
forth by decimetres. This project adds the part between the frames.

Measured on the same 30 videos of one [ASPset-510](https://github.com/anibali/aspset-510) athlete (6,580 frames, 50 fps, 4K). All
settings were chosen on the *other* test athlete, then frozen; the criteria were [written down before the first result](eval/PROTOCOL.md).

| Mean over 30 videos | Every frame on its own | + smoothing | + feet and ground **(this project)** | Change |
|---|---:|---:|---:|---:|
| Foot skate: speed of a foot that should stand still | 561 cm/s | 65 cm/s | **39 cm/s** | −93 % |
| Path error: where the athlete is over time | 330 mm | 193 mm | **123 mm** | −63 % |
| Acceleration error | 54.9 m/s² | 19.2 m/s² | **19.2 m/s²** | −65 % |
| Error of the clip's peak hand speed | 36.4 km/h | 2.7 km/h | **2.7 km/h** | −92 % |
| Pose error (PA-MPJPE) | 44.2 mm | 43.4 mm | **43.4 mm** | −2 % |
| Pose error, hips aligned (MPJPE) | 73.4 mm | 72.4 mm | **72.4 mm** | −1 % |

- **It works on top of either model.** The table is InstantHMR. With SAM 3D Body, foot skate falls from 286 to **26 cm/s**, the path error from 234 to
  **112 mm** and the acceleration error from 35.5 to 18.3 m/s², with the same settings.
- **The pose in a single frame does not get better, the motion does.** The body in each frame is still the model's.
- Plain smoothing does most of the work. The feet and the ground bring what smoothing cannot: a third off the path error and 40 % off
  the remaining foot skate.
- 15.7 of the 19.2 m/s² is not ours to win: that is what the reference scores against itself after the same 6 Hz filter.
- With an **unknown camera** (focal length guessed from the image size) the path error is 196 mm and foot skate 42 cm/s.
- One athlete, 30 videos. Intervals, the ablation and every single video are in [`eval/`](eval/).

## Run it on your own video

Python 3.10 to 3.12 and an NVIDIA GPU. There is no account and no API key.

```bash
git clone https://github.com/ValerijanPro/one-camera-bullet-time && cd one-camera-bullet-time
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
python scripts/setup.py                                  # fetches InstantHMR; weights follow on the first run

python -m bullettime run docs/data/idol/video.mp4        # a clip that is already here
python -m bullettime run my_video.mp4                    # yours
```

`ffmpeg` has to be on the path. Useful options:

| | |
|---|---|
| `--model sam-3d-body` | Meta's larger model in place of InstantHMR; [what it needs](bullettime/sam3dbody.py) |
| `--steady` | the camera pans or is hand-held: hold the picture still first |
| `--slower 8` | the video is slowed down 8 times; without it, a jump sets the clock if there is one |
| `--span 12 18` | seconds to use (default: the first ten) |
| `--moment 14.2` | when time freezes (default: the fastest hand or foot) |
| `--person 640,400` | a pixel on the athlete, if several people are visible |
| `--focal 1900` | focal length in pixels, if you know it |
| `--level` | the camera is level; helps if the person stays on one spot |
| `--horizon 915` | the horizon is at this row of pixels, not at half height: a cropped video, or a camera near the ground |

**What to film:** one person, whole body in the picture, flat ground, no cuts, **no zoom**. A tripod is best. A camera that zooms while it films makes the feet slide,
because one camera cannot tell a zoom from a person who comes closer. The program looks at the background first and warns you.

The first of these two commands (9 seconds, 540 frames, 1080p) takes 1 min 40 s on an RTX 3090, from starting the program to the finished 3D scene. The first
run also downloads the weights. To see the demo clips without installing any model: `python -m bullettime view --out docs`.

## How it works

```
video ─► virtual tripod ─► RF-DETR ─► HMR model ─► one body ─► smooth joints ─► path + feet + ground ─► gravity ─► browser
         only if the       person     body pose     median      zero-lag         one least-squares       clock,     three.js, skinned
         camera moves                 per frame     shape       6 Hz             problem per clip        parabola   on the GPU
```

1. **Body per frame.** [InstantHMR](https://github.com/Naturalpad-studio/InstantHMR) (November 2026) or
   [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) turns each crop into the parameters of Meta's
   [MHR](https://github.com/facebookresearch/MHR) body: 18,439 vertices on 127 bones.
2. **One person, one body.** People do not change bone length between frames. Shape and bone lengths become the clip's medians.
3. **Where is the athlete?** One camera is bad at distance: at 17 m, a few pixels of height are decimetres of depth. So the whole path
   is solved at once ([`motion.py`](bullettime/motion.py)). The body has to land on its 2D keypoints, must not accelerate without reason, and a
   planted foot has to stay where it is, on one flat ground whose height and tilt are estimated along the way. It is linear and
   block-banded, so a clip takes a fraction of a second. A contact that keeps moving in 3D loses its vote.
4. **Clothes from the rest of the clip.** The body keeps the pictures of up to four sharp frames that together show as much of it as possible, and
   projects them back from where the camera stood ([`paint.py`](bullettime/paint.py)). What these do not show takes the median colour over the
   whole video. Pixels that look like the empty wall behind do not count.
5. **Gravity.** The centre of mass comes from the body and [textbook segment masses](https://doi.org/10.1016/0021-9290(95)00178-6)
   ([`gravity.py`](bullettime/gravity.py)).
6. **Bullet time.** The viewer starts exactly at the recovered camera, so the 3D scene and the video line up. Then distance and field of
   view trade off (a dolly zoom) while the camera leaves. The background is the video without the athlete, on a floor and a wall.

The body model ships as an ONNX graph that only outputs finished meshes. [`rig.py`](bullettime/rig.py) opens the graph and pulls out
bones and weights instead: 2 kB per frame instead of 220 kB of mesh. The [test](tests/test_rig.py) checks that the result matches the
original to 0.02 mm.

## What it cannot do

- **It is an estimate, not a measurement.** A wrist in a fast throw can be 10 cm off or more. *Compare models* shows how far three
  good models disagree. Not for medical or officiating decisions.
- **Absolute size is a guess.** A small person close by and a tall one far away look the same to one camera.
- No hair, loose clothes or objects in 3D. The body is a body model with colours on it.
- The far side of the athlete is inferred from the pose. If the camera never sees it, it stays a striped suit.
- `--steady` undoes a camera that turns on the spot. A camera that zooms or walks along, slopes and stairs are out of
  scope. Systems that handle some of these are in [`docs/landscape.md`](docs/landscape.md), a short map of the field as of December 2026.

## Repository

| | |
|---|---|
| [`bullettime/`](bullettime/) | video to motion: estimator, rig, path solver, gravity, colours, export, command line |
| [`viewer/`](viewer/) | the browser viewer, about 800 lines on top of three.js (`npm install && npm run build`) |
| [`docs/`](docs/) | the live demo with four packed clips, 21 MB in total |
| [`eval/`](eval/) | protocols, metrics, results, including the one that failed |
| [`tests/`](tests/) | `pip install -r tests/requirements.txt && pytest` |

## Credits and licences

Code: [Apache-2.0](LICENSE). **The default InstantHMR weights are for non-commercial use**; `--model medium-commercial` avoids that at a
clear loss of accuracy. **The video clips are not covered by the licence of this repository**: the [backflips](https://www.youtube.com/watch?v=LAmF-qF_ifk)
are by Noah Petek, [*Your Idol*](https://www.youtube.com/watch?v=rtZEKlbNbp4) by JuanFe Castro, [Jerusalema](https://www.youtube.com/watch?v=B__WpUA7Zm8) by Latinoswing danse et sport and
the [G20 arrivals](https://www.youtube.com/watch?v=SVB66nWk9dQ) from the channel Narendra Modi, all [CC BY](https://creativecommons.org/licenses/by/4.0/), changed here. Details and all notices:
[THIRD_PARTY.md](LICENSES/THIRD_PARTY.md).

Built on [InstantHMR](https://github.com/Naturalpad-studio/InstantHMR) (Adjel, Chalabi, Bonnet),
[SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) and [MHR](https://github.com/facebookresearch/MHR) (Meta),
[RF-DETR](https://github.com/roboflow/rf-detr) (Roboflow), and for the comparison [NLF](https://github.com/isarandi/nlf) (Sárándi, Pons-Moll).
Reference joints: [ASPset-510](https://github.com/anibali/aspset-510) (Nibali, Millward, He, Morgan, 2021). Gravity has been used before to find
[how tall a person is](https://arxiv.org/abs/1909.02211) and [where a thrown ball is](https://arxiv.org/abs/2108.08844). The idea of a repository that
shows first and explains second comes from Jeremy Park's [vision-demos](https://github.com/jeremyipark/vision-demos).

Made by [Valerijan Matvejev](https://valerijan.com).
