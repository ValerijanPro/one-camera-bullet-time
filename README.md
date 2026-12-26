# One-Camera Bullet Time

[![A dancer filmed by one camera. Time freezes, the studio falls away, and the camera circles the 3D body, which still wears its own clothes and colours](docs/media/hero.webp)](https://valerijanpro.github.io/one-camera-bullet-time/)

**An ordinary video, one camera. Time freezes, you step out of the camera and walk around the dancer.**
Human mesh recovery (HMR) on your own GPU, shown in the browser. Nothing is uploaded.

### [▶ Open the live demo](https://valerijanpro.github.io/one-camera-bullet-time/) &nbsp;·&nbsp; drag to step out of the camera

The film trick needs a ring of cameras. Here there is one. **Look at the shirt when the view gets behind the dancer: JUDGE 99.** At that moment the camera
sees only the chest. The body remembers the number from less than a second earlier, when the dancer had turned around. A **striped suit** marks what the camera
never saw at all, as on the back of the basketball player below, so you can always tell observation from inference.

## A dance that went viral

[![Jerusalema dance challenge. The dancer freezes in mid-step with a trail of ghosts behind, and the camera walks around](docs/media/jerusalema.webp)](https://valerijanpro.github.io/one-camera-bullet-time/?clip=jerusalema)

The Jerusalema dance challenge, from [a tutorial with a million views](https://www.youtube.com/watch?v=B__WpUA7Zm8), filmed by one fixed camera. The blue
and orange lines are the paths of the left and right hands and feet; the shapes behind are where the body was a moment ago.

## Gravity is the clock

[![A slow-motion dunk. The centre of mass follows a dashed parabola while the camera circles the player](docs/media/dunk.webp)](https://valerijanpro.github.io/one-camera-bullet-time/?clip=dunk)

This dunk is a slow-motion clip, and nothing in the file says how slow. Speeds measured from it would be nonsense. But the
player jumps, and **everything in the air falls at 9.81 m/s²**. The centre of mass has to follow a parabola (the dashed line), so its shape
gives the time back: the clip runs about **9 times slower than life**, and the player is in the air for about 0.63 seconds. Two different
models, SAM 3D Body and InstantHMR, give 9.0× and 9.3×.

Does that work? I took the 60 test videos below, which run in real time, and slowed them down on paper:

| Video slowed by | Jumps found | Measured |
|---|---:|---|
| 1× (real time) | 0 of 60 videos | no false alarm |
| 4× | 6 of 60 | 3.7 to 4.1× |
| 8× | 6 of 60 | 7.4 to 8.1× |

It needs a real jump; most videos have none that is long and clean enough, and then the tool says nothing. The same 60 videos were used
while writing the method, so this is a check, not a held-out test. The true factor of the dunk is not known. A learned way to read the real
frame rate from a video, without a jump: [The Pulse of Motion](https://arxiv.org/abs/2603.14375) (2026).

## From the front, every model is right

[![The same dance as three skeletons. From the original camera they coincide; from the side the raised arm points in three directions](docs/media/compare.webp)](https://valerijanpro.github.io/one-camera-bullet-time/?clip=hiphop)

InstantHMR, SAM 3D Body and NLF on the same video. Seen from the camera they lie on top of each other. **Walk around, and the raised hand is in three
places, up to 35 cm apart.** In the three clips of the demo, two models typically differ by 1 to 4 cm across the picture and by 4 to 17 cm in depth
(medians over all joints). That is why overlays on the video say so little about a 3D model. One reason is size: a body that is made 10 % too large
has to stand 10 % further away to fill the same pixels. *Compare models* in the demo does this for every clip.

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

python -m bullettime run docs/data/dunk/video.mp4        # a clip that is already here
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

**What to film:** one person, whole body in the picture, flat ground, no cuts. A tripod is best.

The dunk (9 seconds of video, 216 frames) takes 64 seconds on an RTX 3090, from starting the program to the finished 3D scene. The first
run also downloads the weights. To see the three demo clips without installing any model: `python -m bullettime view --out docs`.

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
- No hair, loose clothes, balls or hoops in 3D. The body is a body model with colours on it.
- The far side of the athlete is inferred from the pose. If the camera never sees it, it stays a striped suit.
- `--steady` undoes a camera that turns on the spot. A camera that walks along, slopes, stairs and several athletes at once are out of
  scope. Systems that handle some of these are in [`docs/landscape.md`](docs/landscape.md), a short map of the field as of December 2026.

## Repository

| | |
|---|---|
| [`bullettime/`](bullettime/) | video to motion: estimator, rig, path solver, gravity, colours, export, command line |
| [`viewer/`](viewer/) | the browser viewer, about 800 lines on top of three.js (`npm install && npm run build`) |
| [`docs/`](docs/) | the live demo with three packed clips, 21 MB in total |
| [`eval/`](eval/) | protocols, metrics, results, including the one that failed |
| [`tests/`](tests/) | `pip install -r tests/requirements.txt && pytest` |

## Credits and licences

Code: [Apache-2.0](LICENSE). **The default InstantHMR weights are for non-commercial use**; `--model medium-commercial` avoids that at a
clear loss of accuracy. **The video clips are not covered by the licence of this repository**: the hip-hop is
["Throw A Fit / Choreo By NINO"](https://www.youtube.com/watch?v=mBJkKA4JsaU) by TAPAHA THE DANCE SPACE and Jerusalema is
[a tutorial](https://www.youtube.com/watch?v=B__WpUA7Zm8) by Latinoswing danse et sport, both [CC BY](https://creativecommons.org/licenses/by/4.0/),
changed here; the dunk comes from [Mixkit](https://mixkit.co) under its Stock Video Free License. Details and all notices:
[THIRD_PARTY.md](LICENSES/THIRD_PARTY.md).

Built on [InstantHMR](https://github.com/Naturalpad-studio/InstantHMR) (Adjel, Chalabi, Bonnet),
[SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) and [MHR](https://github.com/facebookresearch/MHR) (Meta),
[RF-DETR](https://github.com/roboflow/rf-detr) (Roboflow), and for the comparison [NLF](https://github.com/isarandi/nlf) (Sárándi, Pons-Moll).
Reference joints: [ASPset-510](https://github.com/anibali/aspset-510) (Nibali, Millward, He, Morgan, 2021). Gravity has been used before to find
[how tall a person is](https://arxiv.org/abs/1909.02211) and [where a thrown ball is](https://arxiv.org/abs/2108.08844). The idea of a repository that
shows first and explains second comes from Jeremy Park's [vision-demos](https://github.com/jeremyipark/vision-demos).

Made by [Valerijan Matvejev](https://valerijan.com).
