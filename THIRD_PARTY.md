# Third-party material

The code in this repository is under the [Apache License 2.0](LICENSE). It uses, and in part contains, the following.

| What | Where | Licence |
|---|---|---|
| [InstantHMR](https://github.com/Naturalpad-studio/InstantHMR) code | cloned by `scripts/setup.py`, not included | Apache-2.0 |
| InstantHMR weights | downloaded on first use, not included | [SAM License](LICENSES/SAM-LICENSE.txt); `nano`, `tiny`, `small` and `medium` in addition **for non-commercial use only** |
| Body model: faces, skinning weights and rest meshes in `docs/data/`, extracted from InstantHMR's `mhr-body.onnx`. The model is Meta's [Momentum Human Rig](https://github.com/facebookresearch/MHR) | `docs/data/rig.bin`, `docs/data/*/clip.bin` | file distributed under the [SAM License](LICENSES/SAM-LICENSE.txt); MHR itself Apache-2.0, Copyright (c) Meta Platforms, Inc. and affiliates |
| Hip-hop: ["[4K] Tinashe - Throw A Fit / Choreo By NINO"](https://www.youtube.com/watch?v=mBJkKA4JsaU) by [TAPAHA THE DANCE SPACE](https://www.youtube.com/@tapahathedancespace4933), seconds 24 to 32 | `docs/data/hiphop`, `docs/og.jpg`, `media/hero.webp`, `media/compare.webp` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes: cut, no sound, camera motion removed, made smaller, turned into a 3D scene and animations |
| Jerusalema: ["Tuto : apprendre à danser Décomposition dance challenge « Jérusalema » chorégraphie"](https://www.youtube.com/watch?v=B__WpUA7Zm8) by [Latinoswing danse et sport](https://www.youtube.com/@Latinoswing69), seconds 462.5 to 471 | `docs/data/jerusalema`, `media/jerusalema.webp` | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes: cut, no sound, turned into a 3D scene and an animation |
| Dunk: [Mixkit 2288](https://mixkit.co/free-stock-video/man-playing-basketball-2288/), cropped, re-encoded and turned into a 3D scene and an animation | `docs/data/dunk`, `media/dunk.webp` | [Mixkit Stock Video Free License](https://mixkit.co/license/#videoFree). **Not covered by the licence of this repository.** If you want the clip, get it from Mixkit |
| [ASPset-510](https://github.com/anibali/aspset-510): videos and reference joints for the evaluation | not included; results in `eval/` | CC0 1.0 |
| [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) (Meta): it estimated the bodies in the three demo clips, and is in the comparison | its results in `docs/data/*/clip.bin`; code and weights not included | [SAM License](LICENSES/SAM-LICENSE.txt) |
| [Neural Localizer Fields](https://github.com/isarandi/nlf) (NLF-L), for the comparison: its joints only | `docs/data/*/clip.bin`; weights not included | code MIT; weights for **non-commercial research** |
| [three.js](https://threejs.org) | bundled in `docs/app.js` | [MIT](LICENSES/three.js-MIT.txt) |
| [Barlow](https://github.com/jpt/barlow) typeface | `docs/fonts/` | [SIL OFL 1.1](docs/fonts/LICENSE-OFL.txt) |
| [RF-DETR](https://github.com/roboflow/rf-detr) person detector | installed with pip, not included | Apache-2.0 |

**Acknowledgement required by the SAM License:** this work uses SAM Materials: SAM 3D Body itself, and the InstantHMR weights, which are trained
on the [SAM 3D Body](https://github.com/facebookresearch/sam-3d-body) annotations released by Meta. The weights of SAM 3D Body used here are the
[half-precision copy by Comfy-Org](https://huggingface.co/Comfy-Org/sam-3d-body), not Meta's own file.

The people in the clips and the owners of the clips have nothing to do with this project and do not endorse it.
