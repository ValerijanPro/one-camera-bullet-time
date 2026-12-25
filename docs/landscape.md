# From video to human motion: the field in December 2026

A short map of what surrounds this repository, as of 26 December 2026. Every number is copied from the linked paper; "as published" means
that nobody re-ran it here. Numbers from different tables must not be compared with each other.

## 1. One image to a 3D body

PA-MPJPE in mm, lower is better. All rows come from one table (InstantHMR, [arXiv:2611.09195](https://arxiv.org/abs/2611.09195), Tab. 2), which
puts the methods under one protocol. Latency is per person, from crop to mesh, on an RTX 4070.

| Method | EMDB-1 | 3DPW | Latency | Note |
|---|---:|---:|---:|---|
| [Fast SAM 3D Body](https://arxiv.org/abs/2603.15603) | 38.6 | 34.1 ¹ | 130 ms | SAM 3D Body made faster, without new training |
| [NLF-L](https://arxiv.org/abs/2407.07532) | 39.3 | 35.1 | 4.3 ms | code MIT, weights for non-commercial research |
| [SAM 3D Body](https://arxiv.org/abs/2602.15989) | 40.3 | 35.1 ¹ | 416 ms | public release in PyTorch; body, feet and hands. **Here with** `--model sam-3d-body` |
| **[InstantHMR-M + fit, 2 crops](https://github.com/Naturalpad-studio/InstantHMR)** | 44.4 | 39.3 | 1.5 ms | **the default here** |
| [CameraHMR](https://arxiv.org/abs/2411.08128) | 46.7 | 38.8 | 5.3 ms | also estimates the field of view |

¹ trained on the 3DPW training set, which is why EMDB-1 is the fairer column.

**Which one this project uses:** either. Both return the same body, so everything after the model is shared. InstantHMR is the default: 1.5 ms
instead of 416 ms (measured in different runtimes) for about 4 mm more error, and weights that download without an account. SAM 3D Body
(`--model sam-3d-body`) made the bodies in the demo; Meta gives its weights after a personal request. Both and NLF are compared on the same videos in
[`eval/`](../eval/README.md#can-physics-replace-a-reference). The accurate InstantHMR models have a non-commercial licence.

**New this month:** [OmniHMR](https://arxiv.org/abs/2612.13981) drops the parametric body and predicts vertices directly, which makes
babies, children and people with limb loss possible: 16.0 mm on rendered infants, where SAM 3D Body has 276.1 mm. On EMDB it is behind
SAM 3D Body (70.2 against 61.7 mm MPJPE). Code: announced, not released.

## 2. Video to motion

An image model run on every frame gives a body per frame, not a motion. What is missing is time, the ground and the camera's own path.

| Method | Camera | How it uses time and ground |
|---|---|---|
| [WHAM](https://arxiv.org/abs/2312.07531), CVPR 2024 | moving | learned; predicts foot contact and uses it against skating |
| [GVHMR](https://arxiv.org/abs/2409.06662), SIGGRAPH Asia 2024 | moving | learned; works in a gravity-aligned frame, predicts which hands and feet stand still |
| [SAM-Body4D](https://arxiv.org/abs/2512.08406), Dec 2025 | any | no training: masks keep the identity, Kalman filter on SAM 3D Body's output |
| [FAB](https://arxiv.org/abs/2611.25801), Nov 2026 | moving | mostly per frame, then zero-phase smoothing; 39 fps on an RTX 4070 Ti SUPER, as published |
| [FootAnchor](https://github.com/AdaptiveMotorControlLab/FootAnchor), Dec 2026 | moving | a planted foot as a ruler for metric scale, online and without training: root path error on EMDB-2 falls from 3.4 to 2.0 %, as published |
| [CHASER](https://arxiv.org/abs/2612.23448), Dec 2026 | moving | the people set the scale of the scene; a generative motion prior repairs jitter and foot sliding. Code announced |
| **this repository** | **fixed** | nothing learned: one least-squares problem over the clip, with planted feet and one flat ground |

FootAnchor and this repository share the central idea, that a planted foot is information, and use it for different unknowns. With a
moving camera the unknown is the scale of the camera's path. With a fixed camera it is the depth of the athlete and the ground itself.
A fixed camera is the easier problem.

## 3. Motion to something that moves

| Work | What it does |
|---|---|
| [GMR](https://arxiv.org/abs/2510.02252) | retargets human motion to different humanoid robots, in real time on a CPU |
| [HumanPlus](https://arxiv.org/abs/2406.10454) | a humanoid shadows a person seen by one RGB camera |
| [VideoMimic](https://arxiv.org/abs/2505.03729) | phone videos to stair climbing and sitting on a Unitree G1 |
| [Kin-π](https://github.com/Naturalpad-studio/kin-pi), Dec 2026 | one 3.25 M parameter policy that tracks human motion on bodies it was not trained on; simulation only so far |

## 4. Gravity as a measuring tool

| Work | What gravity gives |
|---|---|
| [Bieler et al.](https://arxiv.org/abs/1909.02211), ICCV 2019 | the height of a person, from how fast the body falls in a jump |
| [GraviCap](https://arxiv.org/abs/2108.08844), ICCV 2021 | scale and position of a person and a thrown object, from the object's flight |
| [The Pulse of Motion](https://arxiv.org/abs/2603.14375), 2026 | not gravity but a learned estimate of the real frame rate of a video |
| **this repository** | how much a video was slowed down, from one jump, and a check on the size of the body |

The size of the body and the slowness of the video cannot both come from one jump: a body twice as large in a video that is slowed by
√2 looks the same. Here the size comes from the body model, so an error of 6 % in size becomes 3 % in time.

## 5. What would make this project better

1. **Move the legs, not only the body.** Feet still skate at 39 cm/s, because the solver shifts the whole body and keeps the pose. Inverse
   kinematics on the legs for planted feet is the obvious next step.
2. **A second camera.** Two phones remove most of the depth problem that all of the above works around.
3. **A moving camera**, with the camera path from a SLAM or a feed-forward reconstruction model.
