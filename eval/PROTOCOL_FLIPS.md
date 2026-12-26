# Protocol: can gravity find a known slow-down?

Written on 26 December 2026, before the clock had seen this video. It was added to the repository together with the results.

**Video.** Noah Petek, [Coolest BACKFLIP VARIATIONS in Slow Motion](https://www.youtube.com/watch?v=LAmF-qF_ifk) (CC BY). It shows 15 flips by one person, each at full
speed and then slowed down. Nothing in this project had used it.

**Truth.** Frames of the slow version are matched to frames of the fast one by their pixels alone, without a body model. The steady steps between
matches are the factor: 8 slow frames for every fast one, in all flips but number 11 (7.55). That is the slow-down *against the fast version*; that the fast
version runs in real time is an assumption; a check of it is in the [README](README.md#can-gravity-tell-the-time).

**Method.** `bullettime.gravity.clock` as committed in `d13ca75`, nothing tuned, on the slow versions only. Both body models.

**Success.** The median of |measured / true − 1| is at most 10 %, and there is an answer for at least 10 of the 15 flips. Every flip is reported, also those
without an answer.

## Changed after the first flip

Number 15 was looked at first, because it is the one in the demo, and the committed clock gave no answer for it. The person takes off and lands on one spot, so one
camera cannot see how the ground is tilted. The solver tilted it by 13°, and errors in distance leaked into the height.

Version 2, fixed at that point: heights are read along the vertical of the picture. Everything else is unchanged. Flip 15 is therefore development, and the test
is flips 1 to 14 with the same criterion (at least 9 answers of 14). Both versions are reported.
