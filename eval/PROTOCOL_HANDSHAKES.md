# Handshakes as a free ruler: protocol

Written on 26 December 2026, before any number from this footage had been computed. Seen until then: the video itself and the two bodies drawn on one
greeting (Canada).

**Idea.** For an ordinary video nobody knows the true 3D positions. But when two people shake hands, their palms touch. So a reconstruction that puts the
two hands apart is wrong by at least that much, and no reference is needed to say so.

**Footage.** The official video of the arrivals at the G20 summit in New Delhi, 9 September 2023 (channel Narendra Modi, CC BY). One host receives 38 guests
on the same stage. Two cameras: a wide one that does not move, and a closer one. All 38 greetings are used, none is left out afterwards without saying so. Names
come from the commentary and the public list of participants, not from faces.

**Input.** Every second frame (15 per second). The camera is unknown; focal length guessed from the picture size, as for any video of a user. Models: SAM 3D Body
and InstantHMR, each person on their own.

**Hand.** Palm centre: mean of the wrist and the four knuckles, right hand of both people.

**Grip.** Decided in the picture only, so that 3D has no say in it. Per frame: distance in pixels between the two palm centres of SAM 3D Body, divided by the
pixels per metre of the host (host's shoulder width and torso in pixels over the same in metres). The hands are together where that distance, after a median over
5 frames, is below 0.15 m. Gaps shorter than 0.5 s are closed. The grip is the longest stretch.

**Question 1. Do the hands meet in 3D?** Frames of the grip in the wide shot. The gap between the two palm centres, in total, across the picture and in depth; per
greeting the median over frames, then the median over greetings. Two versions:

- *alone*: each body where the model puts it;
- *same floor*: this project's path solver for each person, then the guest is scaled about the camera so that both stand on one floor.

Success: *same floor* has at most half the gap of *alone*. Two palm centres in a real handshake are about 3 to 5 cm apart, so this is the best one can get.

**Question 2. How long is a grip?** Start and end of the grip in ten greetings (numbers 0, 4, 8, ..., 36) are first read off the frames by eye and written to a file, then
compared. Success: median error of start and end at most 0.2 s. If this fails, no durations are published.

**Question 3. How repeatable is a measurement?** The same host is measured in every wide shot: the spread of the host's body height, standing (from the body model on the
shared floor). Reported without a criterion.

**Published per greeting:** duration of the grip and distance between the two people (pelvis to pelvis, median over the grip in the wide shot). Nothing is
concluded about relations, character or health: the numbers are about hands and centimetres.
