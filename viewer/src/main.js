import * as THREE from 'three';
import { Line2 } from 'three/addons/lines/Line2.js';
import { LineGeometry } from 'three/addons/lines/LineGeometry.js';
import { LineMaterial } from 'three/addons/lines/LineMaterial.js';
import { LineSegments2 } from 'three/addons/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/addons/lines/LineSegmentsGeometry.js';
import { loadClip, loadIndex, loadRig } from './data.js';
import { bodyGeometry, bodyMaterial, boneTexture, ghostMaterial, seenMaterial, shadowMaterial } from './body.js';
import { cove, grid, worldFromCamera } from './stage.js';
import { Rig, smooth, TAU } from './camera.js';
import { Panel } from './panel.js';

const $ = (id) => document.getElementById(id);
const query = new URLSearchParams(location.search);
const RECORD = query.has('record');
const BASE = query.get('data') || 'data';
const GOLD = 0xffd479, RIVALS = [0xd95f93, 0x9085e9, 0x34ad9b, 0xd8d3c4];   // centre of mass; other models
const LEFT = 0x4a97ea, RIGHT = 0xd98213, REFERENCE = 0x2bb487, SCAN = 0xfff1b8;
const HANDS_FEET = [[62, LEFT], [41, RIGHT], [13, LEFT], [14, RIGHT]];     // MHR70: wrists, ankles
const SUITS = [[[0.060, 0.082, 0.076], [0.36, 0.46, 0.42]], [[0.10, 0.17, 0.30], [0.42, 0.58, 0.82]], [[0.34, 0.17, 0.05], [0.90, 0.62, 0.34]]];   // cloth, lines: alone; two people
const FINE = 4;                                                            // trail points per video frame
const N_GHOSTS = 6, GHOST_STEP = 0.11;                                     // seconds between two ghosts

// ---------------------------------------------------------------- renderer
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: RECORD, powerPreference: 'high-performance' });
renderer.setClearColor(0x0b0f0d);
renderer.toneMapping = THREE.NoToneMapping;                                // the video must keep its own colours
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
$('stage').appendChild(renderer.domElement);
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, 16 / 9, 0.1, 100), rig = new Rig(camera);

const sky = new THREE.HemisphereLight(0xf3f7ff, 0x36402f, 1.15), sun = new THREE.DirectionalLight(0xfff3dd, 2.3), rim = new THREE.DirectionalLight(0x9cc7ff, 1.1);
sun.position.set(2.5, 6, 3); rim.position.set(-3, 3, -5);
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 5; sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.01;
Object.assign(sun.shadow.camera, { left: -2.2, right: 2.2, top: 2.4, bottom: -2.2, near: 1, far: 14 });
scene.add(sky, sun, sun.target, rim, rim.target);
const floorGrid = grid(); scene.add(floorGrid);
const shadowFloor = new THREE.Mesh(new THREE.PlaneGeometry(24, 24).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({ opacity: 0 }));
shadowFloor.receiveShadow = true; shadowFloor.position.y = 0.004; scene.add(shadowFloor);

const video = $('video');
const videoTexture = new THREE.VideoTexture(video);
videoTexture.colorSpace = THREE.SRGBColorSpace; videoTexture.generateMipmaps = false; videoTexture.minFilter = THREE.LinearFilter;

const seenTarget = new THREE.WebGLRenderTarget(1024, 576, { type: THREE.HalfFloatType, format: THREE.RedFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });

// ---------------------------------------------------------------- state
const show = { body: true, paint: true, memory: true, ghosts: true, trails: true, skeleton: false, gravity: true, rivals: false, reference: false };
const DEFAULT = { ...show };                                               // a clip may ask for another start (clip.show)
const state = { clip: null, frame: 0, shown: 0, playing: false, speed: 1, director: null, dragging: false, reveal: 0, scan: null };
let S = null, rigData = null, index = null, busy = false;

function lines(material, colorArray) { const g = new LineSegmentsGeometry(); const l = new LineSegments2(g, material); l.frustumCulled = false; l.userData.colors = colorArray; return l; }
const lineMaterial = (o) => new LineMaterial({ linewidth: 3, transparent: true, depthTest: true, ...o });

const poster = (name) => { $('loading').style.backgroundImage = `url("${BASE}/${name}/poster.jpg")`; };
async function openClip(name) {
  busy = true; poster(name); $('loading').hidden = false; picture.frame = -1;
  const clip = await loadClip(BASE, name);
  const texLoader = new THREE.TextureLoader();
  const plate = await texLoader.loadAsync(`${clip.url}/plate.jpg`);
  plate.colorSpace = THREE.SRGBColorSpace;
  const views = clip.plain ? new THREE.Texture() : await texLoader.loadAsync(`${clip.url}/views.jpg`);   // a plain body has no pictures on it
  views.colorSpace = THREE.SRGBColorSpace; views.anisotropy = 4;
  video.src = `${clip.url}/video.mp4`; video.muted = true; video.loop = false; video.load();
  await new Promise((ok, bad) => { video.onloadeddata = ok; video.onerror = () => bad(new Error('video')); });
  if (S) { scene.remove(S.world); S.cove.group.removeFromParent(); S.dispose(); }

  const W = worldFromCamera(clip);
  const centre = new THREE.Vector3(...clip.bone_centre), up = new THREE.Vector3(...clip.ground.normal).normalize();
  const c = clip.camera;
  const project = { uVideo: { value: videoTexture }, uK: { value: new THREE.Vector4(c.fx, c.fy, c.cx, c.cy) }, uSize: { value: new THREE.Vector2(c.width, c.height) } };
  const bones = { uBones: { value: boneTexture(clip) }, uFrame: { value: 0 } };
  const look = { uPaint: { value: 1 }, uMemory: { value: 1 }, uScan: { value: 0 }, uScanOn: { value: 0 }, uCentre: { value: centre }, uUp: { value: up }, uGround: { value: clip.ground.height },
    uSuit: { value: new THREE.Vector3() }, uSuitLine: { value: new THREE.Vector3() }, uScanColor: { value: new THREE.Color(SCAN) }, uSeen: { value: seenTarget.texture }, uPlate: { value: plate }, uViews: { value: views } };
  const geometry = bodyGeometry(rigData, clip);
  geometry.computeBoundingBox(); look.uTall = { value: geometry.boundingBox.max.y };

  // a second person (bullettime/pair.py): same floor, same clock, a plain body
  const second = clip.data.b_rest ? { frames: clip.frames, data: Object.fromEntries(['rest', 'bone_t', 'bone_q', 'bone_s'].map((k) => [k, clip.data[`b_${k}`]])) } : null;
  const dress = (l, k) => { l.uSuit.value.set(...SUITS[k][0]); l.uSuitLine.value.set(...SUITS[k][1]); };
  dress(look, second ? 1 : 0);

  const world = new THREE.Group(); world.matrixAutoUpdate = false; world.matrix.copy(W); scene.add(world);
  const local = new THREE.Group(); local.position.copy(centre); world.add(local);     // bones are stored around this point
  const body = new THREE.Mesh(geometry, bodyMaterial({ ...bones, ...project, ...look }));
  body.customDepthMaterial = shadowMaterial(bones); body.castShadow = body.receiveShadow = true; body.frustumCulled = false; local.add(body);
  const bodies = [{ geometry, bones, mesh: body }];
  if (second) {
    const g2 = bodyGeometry(rigData, second), b2 = { uBones: { value: boneTexture(second) }, uFrame: bones.uFrame }; g2.computeBoundingBox();
    const l2 = { ...look, uTall: { value: g2.boundingBox.max.y }, uMemory: { value: 0 }, uSuit: { value: new THREE.Vector3() }, uSuitLine: { value: new THREE.Vector3() } }; dress(l2, 2);
    const m2 = new THREE.Mesh(g2, bodyMaterial({ ...b2, ...project, ...l2 }));
    m2.customDepthMaterial = shadowMaterial(b2); m2.castShadow = m2.receiveShadow = true; m2.frustumCulled = false; local.add(m2);
    bodies.push({ geometry: g2, bones: b2, mesh: m2 });
  }

  // what the source camera sees: same mesh, original intrinsics, depth as colour
  const seenScene = new THREE.Scene();
  for (const b of bodies) { const m = new THREE.Mesh(b.geometry, seenMaterial(b.bones)); m.position.copy(centre); m.frustumCulled = false; seenScene.add(m); }
  const seenCam = new THREE.Camera(), n = 0.5, f = 200;
  seenCam.matrixAutoUpdate = false;
  seenCam.projectionMatrix.set(2 * c.fx / c.width, 0, 2 * c.cx / c.width - 1, 0, 0, -2 * c.fy / c.height, 1 - 2 * c.cy / c.height, 0,
    0, 0, (f + n) / (f - n), -2 * f * n / (f - n), 0, 0, 1, 0);
  seenCam.projectionMatrixInverse.copy(seenCam.projectionMatrix).invert();

  const ghosts = [];
  for (const b of bodies) for (let i = 0; i < N_GHOSTS; i++) {
    const g = new THREE.Mesh(b.geometry, ghostMaterial({ uBones: b.bones.uBones, uFrame: { value: 0 } }, new THREE.Color(0x7fb4ff).lerp(new THREE.Color(0xffd9a0), i / (N_GHOSTS - 1))));
    g.frustumCulled = false; g.renderOrder = 2; g.userData.i = i; ghosts.push(g); local.add(g);
  }

  // joints in world space, frame by frame
  const toWorld = (a) => { const out = new Float32Array(a.length), v = new THREE.Vector3(); for (let i = 0; i < a.length; i += 3) { v.fromArray(a, i).applyMatrix4(W); v.toArray(out, i); } return out; };
  const J = toWorld(clip.data.joints), nJ = clip.data.joints.shape[1], J2 = second ? toWorld(clip.data.b_joints) : null;
  const at = (t, j, v = new THREE.Vector3()) => v.fromArray(J, (t * nJ + j) * 3);
  const hips = [], half = Math.round(0.35 * clip.fps);
  for (let t = 0; t < clip.frames; t++) {
    const m = new THREE.Vector3(); let k = 0;
    for (let q = Math.max(0, t - half); q <= Math.min(clip.frames - 1, t + half); q++, k++) for (const a of J2 ? [J, J2] : [J]) m.add(new THREE.Vector3().fromArray(a, (q * nJ + 9) * 3)).add(new THREE.Vector3().fromArray(a, (q * nJ + 10) * 3));
    hips.push(m.multiplyScalar(0.5 / k / (J2 ? 2 : 1)));
  }

  const trails = (J2 ? [[41, LEFT, J], [41, RIGHT, J2]] : HANDS_FEET).map(([j, color, of = J]) => {
    const curve = new THREE.CatmullRomCurve3(Array.from({ length: clip.frames }, (_, t) => new THREE.Vector3().fromArray(of, (t * nJ + j) * 3)));   // round between frames, exact on them
    const pts = []; for (let i = 0; i <= (clip.frames - 1) * FINE; i++) pts.push(...curve.getPoint(i / ((clip.frames - 1) * FINE)).toArray());
    const g = new LineGeometry(); g.setPositions(pts); g.setColors(new Float32Array(pts.length).fill(1));
    const l = new Line2(g, lineMaterial({ vertexColors: true, linewidth: j === 62 || j === 41 ? 4 : 2.5, depthWrite: false,
      blending: THREE.CustomBlending, blendEquation: THREE.MaxEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor }));
    l.frustumCulled = false; l.renderOrder = 3; l.userData.color = new THREE.Color(color); scene.add(l); return l;
  });

  const skeleton = lines(lineMaterial({ color: 0xffffff, depthTest: false, linewidth: 3 })); skeleton.renderOrder = 5;
  const reference = lines(lineMaterial({ color: REFERENCE, depthTest: false, linewidth: 4 })); reference.renderOrder = 6;
  scene.add(skeleton, reference);
  const R = clip.data.reference ? toWorld(clip.data.reference) : null;

  // the centre of mass: a bead, a plumb line to the floor, the path so far, and in a jump the parabola it has to follow
  const M = clip.data.com ? toWorld(clip.data.com) : null, gravity = new THREE.Group(); gravity.visible = false; scene.add(gravity);
  const plumb = lines(lineMaterial({ color: GOLD, linewidth: 1.5, dashed: true, dashSize: 0.05, gapSize: 0.035 }));
  const arcs = (clip.flights || []).map((f) => {
    const g = new LineGeometry(); g.setPositions(toWorld(Float32Array.from(f.arc.flat())));
    const l = new Line2(g, lineMaterial({ color: 0xffffff, linewidth: 2.5, dashed: true, dashSize: 0.045, gapSize: 0.03, depthTest: false })); l.computeLineDistances(); l.frustumCulled = false; l.renderOrder = 7; gravity.add(l); return l;
  });
  const bead = new THREE.Mesh(new THREE.SphereGeometry(0.032, 24, 16), new THREE.MeshBasicMaterial({ color: GOLD, depthTest: false, transparent: true })); bead.renderOrder = 9;
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.075, 0.09, 48).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: GOLD, transparent: true, depthWrite: false })); ring.renderOrder = 4;
  let comPath = null, floorLine = null, ring2 = null, palms = null;
  if (J2) {                                                                // two people: how far apart they stand, and where the two hands are
    floorLine = lines(lineMaterial({ color: GOLD, linewidth: 4, depthTest: false })); floorLine.renderOrder = 4; ring2 = ring.clone();
    palms = [LEFT, RIGHT].map((c) => { const b = new THREE.Mesh(bead.geometry, new THREE.MeshBasicMaterial({ color: c, depthTest: false, transparent: true })); b.renderOrder = 9; gravity.add(b); return b; });
    gravity.add(floorLine, plumb, ring, ring2);
  }
  if (M) {
    const curve = new THREE.CatmullRomCurve3(Array.from({ length: clip.frames }, (_, t) => new THREE.Vector3().fromArray(M, 3 * t))), n = (clip.frames - 1) * FINE;
    const pts = []; for (let i = 0; i <= n; i++) pts.push(...curve.getPoint(i / n).toArray());
    const g = new LineGeometry(); g.setPositions(pts); g.setColors(new Float32Array(pts.length).fill(1));
    comPath = new Line2(g, lineMaterial({ vertexColors: true, linewidth: 4, depthTest: false, blending: THREE.CustomBlending, blendEquation: THREE.MaxEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor }));
    comPath.frustumCulled = false; comPath.renderOrder = 8; gravity.add(comPath, plumb, bead, ring);
  }

  // other models on the same video, where each of them thinks the person stands
  const names = clip.rivals || [], V = clip.data.rivals ? toWorld(clip.data.rivals) : null;
  const rivals = names.map((_, i) => { const l = lines(lineMaterial({ color: RIVALS[i], depthTest: false, linewidth: 4 })); l.renderOrder = 6; l.visible = false; scene.add(l); return l; });

  let far = 0; for (const a of J2 ? [clip.data.joints, clip.data.b_joints] : [clip.data.joints]) for (let i = 2; i < a.length; i += 3) far = Math.max(far, a[i]);
  const org = new THREE.Vector3().applyMatrix4(W);                         // the source camera stands at z = org.z, looking towards -z
  const place = cove(clip, W, project, { far: org.z - far - 1.6, near: org.z - 1 });
  scene.add(place.group); place.material.uniforms.uPlate.value = plate;

  S = { clip, world, bodies, bones, J2, floorLine, ring2, palms, look, ghosts, trails, skeleton, reference, gravity, M, arcs, plumb, bead, ring, comPath, rivals, V, R, J, nJ, cove: place, seenScene, seenCam, hips,
    dispose() { for (const b of bodies) { b.geometry.dispose(); b.bones.uBones.value.dispose(); } plate.dispose(); views.dispose(); [...trails, ...rivals, skeleton, reference, gravity].forEach((l) => { l.removeFromParent(); l.geometry?.dispose(); }); } };
  let top = 0; for (const a of J2 ? [J, J2] : [J]) for (let i = 1; i < a.length; i += 3) top = Math.max(top, a[i]);
  let wide = 0; if (J2) for (const a of [J, J2]) for (let i = 0; i < a.length; i += 3) wide = Math.max(wide, 2 * Math.abs(a[i] - hips[Math.floor(i / 3 / nJ)].x) + 0.4);
  rig.setClip(clip, W, hips, top, wide);
  Object.assign(show, DEFAULT, clip.show || {}); toggles();
  state.clip = name; state.frame = 0; state.shown = 0;
  panel.setClip(clip);
  document.querySelectorAll('#clips button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.name === name));
  $('title').textContent = clip.title;
  const from = clip.source;                                              // {page, licence, credit}: only clips of the public demo have it
  $('source').hidden = !from;
  if (from) { $('source').href = from.page; $('source').textContent = `Video: ${from.credit || from.licence}`; }
  $('t-reference').hidden = !R; $('t-rivals').hidden = !V; $('t-gravity').hidden = !M && !J2; $('t-gravity').textContent = J2 ? 'Distance' : 'Gravity';
  $('t-paint').hidden = $('t-memory').hidden = !!clip.plain;               // people who did not ask for it are shown as plain bodies
  $('models').hidden = !V; $('models').innerHTML = names.map((n, i) => `<li style="--c:#${RIVALS[i].toString(16)}">${n}</li>`).join('') + (R ? '<li style="--c:#2bb487">Three-camera reference</li>' : '');
  warmUp();
  busy = false; $('loading').hidden = true;
}

function warmUp() {                                                        // draw every look once, so no shader compiles while time freezes
  const before = { reveal: state.reveal, scan: state.scan, shown: state.shown }, looks = { ...show };
  Object.assign(show, { body: true, paint: true, ghosts: true, trails: true, skeleton: true, gravity: true, rivals: true, reference: true });
  state.reveal = 1; state.shown = S.clip.moment; rig.apply(state.shown);
  for (const scan of [null, 1]) { state.scan = scan; draw(); }
  Object.assign(show, looks); Object.assign(state, before); rig.apply(state.shown); draw();
}

const EDGES13 = [[0, 1], [0, 2], [2, 4], [1, 3], [3, 5], [0, 6], [1, 7], [6, 7], [6, 8], [8, 10], [7, 9], [9, 11], [0, 12], [1, 12]];
const EDGES17 = [[0, 1], [1, 2], [2, 16], [16, 8], [8, 7], [7, 6], [16, 15], [15, 14], [14, 5], [5, 4], [4, 3], [14, 11], [11, 10], [10, 9], [14, 13], [13, 12]];
function placeLines(frame) {
  const t = Math.round(Math.min(Math.max(frame, 0), S.clip.frames - 1));
  if (S.skeleton.visible) {
    const p = []; for (const of of S.J2 ? [S.J, S.J2] : [S.J]) for (const [a, b] of S.clip.skeleton) for (const j of [a, b]) p.push(...of.subarray((t * S.nJ + j) * 3, (t * S.nJ + j) * 3 + 3));
    S.skeleton.geometry.setPositions(p);
  }
  if (S.reference.visible) {                                               // hips on hips: shows pose, not distance; next to the other models: where it really was
    const o = t * 17 * 3, r = (j, k) => S.R[o + 3 * j + k], q = (j, k) => S.J[(t * S.nJ + j) * 3 + k];
    const d = show.rivals ? [0, 0, 0] : [0, 1, 2].map((k) => (q(9, k) + q(10, k) - r(2, k) - r(8, k)) / 2);
    const p = []; for (const [a, b] of EDGES17) for (const j of [a, b]) for (let k = 0; k < 3; k++) p.push(r(j, k) + d[k]);
    S.reference.geometry.setPositions(p);
  }
  S.rivals.forEach((l, m) => {
    if (!l.visible) return;
    const o = (t * S.rivals.length + m) * 13 * 3, p = [];
    for (const e of EDGES13) for (const j of e) p.push(...S.V.subarray(o + 3 * j, o + 3 * j + 3));
    l.geometry.setPositions(p);
  });
  if (S.gravity.visible && S.J2) {
    const f = Math.min(Math.max(frame, 0), S.clip.frames - 1), i = Math.floor(f), k = f - i, q = Math.min(i + 1, S.clip.frames - 1);
    const mean = (of, js) => [0, 1, 2].map((a) => js.reduce((sum, j) => sum + of[(i * S.nJ + j) * 3 + a] * (1 - k) + of[(q * S.nJ + j) * 3 + a] * k, 0) / js.length);
    const [a, b] = [S.J, S.J2].map((of) => mean(of, [9, 10]));
    S.ring.position.set(a[0], 0.006, a[2]); S.ring2.position.set(b[0], 0.006, b[2]);
    S.floorLine.geometry.setPositions([a[0], 0.008, a[2], b[0], 0.008, b[2]]);
    S.plumb.geometry.setPositions([...a, a[0], 0, a[2], ...b, b[0], 0, b[2]]); S.plumb.computeLineDistances();
    [S.J, S.J2].forEach((of, n) => S.palms[n].position.set(...mean(of, [41, 28, 32, 36, 40])));
  } else if (S.gravity.visible) {
    const f = Math.min(Math.max(frame, 0), S.clip.frames - 1), i = Math.floor(f), k = f - i, q = Math.min(i + 1, S.clip.frames - 1), c = [0, 1, 2].map((a) => S.M[3 * i + a] * (1 - k) + S.M[3 * q + a] * k);
    S.bead.position.set(...c); S.ring.position.set(c[0], 0.006, c[2]);
    S.plumb.geometry.setPositions([...c, c[0], 0, c[2]]); S.plumb.computeLineDistances();
    S.arcs.forEach((l, a) => { const w = S.clip.flights[a], pad = 0.25 * S.clip.fps * S.clip.slower; l.visible = f > w.from - pad && f < w.to + pad; });
    const n = (S.clip.frames - 1) * FINE + 1, a = new Float32Array(n * 3), tail = 0.5 * S.clip.fps * S.clip.slower, g = new THREE.Color(GOLD);
    for (let j = 0; j < n; j++) { const age = f - j / FINE, b = age < 0 ? 0 : Math.exp(-age / tail); a[3 * j] = g.r * b; a[3 * j + 1] = g.g * b; a[3 * j + 2] = g.b * b; }
    S.comPath.geometry.setColors(a);
  }
  if (S.trails[0].visible) for (const l of S.trails) {
    const c = l.userData.color, T = (S.clip.frames - 1) * FINE + 1, a = new Float32Array(T * 3), tail = 0.55 * S.clip.fps * S.clip.slower;
    for (let i = 0; i < T; i++) { const age = frame - i / FINE, k = age < 0 ? 0 : Math.exp(-age / tail); a[3 * i] = c.r * k; a[3 * i + 1] = c.g * k; a[3 * i + 2] = c.b * k; }
    l.geometry.setColors(a);
  }
}

// ---------------------------------------------------------------- draw one frame of the current state
function draw() {
  if (!S) return;
  const off = rig.off, r = Math.max(state.reveal, off), frame = state.shown, scanning = state.scan !== null;
  S.bones.uFrame.value = frame;
  const there = show.body && (r > 0.001 || scanning); for (const b of S.bodies) b.mesh.visible = there;
  S.look.uPaint.value = show.paint ? picture.weight : 0; S.look.uMemory.value = show.memory ? 1 : 0;
  S.look.uScanOn.value = scanning ? 1 : 0; S.look.uScan.value = state.scan ?? 0;
  S.cove.material.uniforms.uEmpty.value = show.body ? smooth(0, 0.25, r) : 0;
  S.cove.material.uniforms.uDim.value = 1 - 0.62 * smooth(0.1, 1, r);
  S.cove.material.uniforms.uFade.value = smooth(0.0, 0.7, r);
  floorGrid.material.uniforms.uOpacity.value = 0.55 * smooth(0.3, 1, r);
  shadowFloor.material.opacity = show.body ? 0.55 * smooth(0.1, 0.8, r) : 0;
  S.trails.forEach((l) => { l.visible = show.trails && r > 0.02; l.material.opacity = smooth(0.05, 0.6, r); });
  document.body.classList.toggle('duel', show.rivals && !!S.V);
  S.gravity.visible = show.gravity && !!(S.M || S.J2) && r > 0.05 && !scanning; S.rivals.forEach((l) => { l.visible = show.rivals; });
  S.skeleton.visible = show.skeleton; S.reference.visible = show.reference && !!S.R;
  S.ghosts.forEach((g) => {
    const i = g.userData.i, f = frame - (N_GHOSTS - i) * GHOST_STEP * S.clip.fps * S.clip.slower;
    g.visible = show.ghosts && show.body && f >= 0 && r > 0.05 && !scanning;
    g.material.uniforms.uFrame.value = f; g.material.uniforms.uOpacity.value = smooth(0.1, 0.9, r) * (0.16 + 0.34 * (i / (N_GHOSTS - 1)));
  });
  const h = S.hips[Math.round(Math.min(Math.max(frame, 0), S.clip.frames - 1))];
  sun.position.set(h.x + 2.2, 6, h.z + 2.6); sun.target.position.set(h.x, 0.4, h.z);
  rim.position.set(h.x - 3, 3, h.z - 5); rim.target.position.copy(h);
  placeLines(frame);
  if (there && show.paint) {
    renderer.setRenderTarget(seenTarget); renderer.setClearColor(0xffffff, 1); renderer.clear();
    renderer.render(S.seenScene, S.seenCam); renderer.setRenderTarget(null); renderer.setClearColor(0x0b0f0d, 1);
  }
  renderer.render(scene, camera);
  panel.update(frame, state);
}

// ---------------------------------------------------------------- the automatic sequence, a pure function of its own time
export function sequence(clip) {
  const m = clip.moment, fps = clip.fps, lead = Math.min(1.7, m / fps), REVEAL = 1.1, ORBIT = 9.0, BACK = 0.7;
  const rest = Math.min(1.4, (clip.frames - 1 - m) / fps);
  const slow = 0.22, holdPart = 0.55;                                      // frozen for 55 % of the lap, then slow motion
  const advance = Math.min(ORBIT * (1 - holdPart) * slow, rest * 0.6);     // seconds of the clip that pass during the lap
  const total = lead + REVEAL + ORBIT + BACK + rest - advance + 0.35;
  return { total, at(t) {
    const o = { frame: 0, reveal: 0, scan: null, az: 0, el: 0, phase: 'video' };
    if (t < lead) { o.frame = m - (lead - t) * fps; return o; }
    t -= lead; o.frame = m;
    if (t < REVEAL) { o.phase = 'reveal'; o.scan = -0.08 + 2.35 * smooth(0, 1, t / REVEAL); o.reveal = smooth(0.1, 1, t / REVEAL); }
    else o.reveal = 1;
    const u = Math.min(Math.max((t - REVEAL * 0.45) / (ORBIT + REVEAL * 0.55), 0), 1), k = u * u * u * (u * (6 * u - 15) + 10) * 0.55 + smooth(0, 1, u) * 0.45;
    o.az = TAU * k; o.el = 0.30 * Math.sin(Math.PI * smooth(0, 1, u)) ** 2;
    if (t < REVEAL) return o;
    t -= REVEAL; o.phase = 'orbit';
    o.frame = m + advance * fps * smooth(0, 1, Math.min(Math.max((t / ORBIT - holdPart) / (1 - holdPart), 0), 1));
    if (t < ORBIT) return o;
    t -= ORBIT; o.az = 0; o.el = 0; o.phase = 'back';
    if (t < BACK) { o.scan = 2.27 - 2.35 * smooth(0, 1, t / BACK); o.reveal = 1 - smooth(0.2, 1, t / BACK); return o; }
    t -= BACK; o.reveal = 0; o.phase = 'video';
    o.frame = Math.min(m + (advance + t) * fps, clip.frames - 1);
    return o;
  } };
}

function startSequence() { rig.reset(); state.director = { t: 0, held: 0, seq: sequence(S.clip) }; state.playing = false; video.pause(); buttons(); }
function stopSequence() { if (!state.director) return; state.director = null; state.scan = null; state.reveal = 0; buttons(); }

// ---------------------------------------------------------------- video and time
let seeking = false, wanted = null;
function seekVideo(frame) {                                                // latest request wins; the picture follows as fast as it can
  wanted = Math.min(Math.max(Math.round(frame), 0), S.clip.frames - 1);
  if (seeking) return;
  const target = (wanted + 0.5) / S.clip.fps;
  if (Math.abs(video.currentTime - target) < 0.4 / S.clip.fps) { wanted = null; return; }
  seeking = true; wanted = null; video.currentTime = target;
}
video.addEventListener('seeked', () => { seeking = false; if (wanted !== null) seekVideo(wanted); });

// Which frame the picture really shows. On a slow connection the video lags behind the body; painting the wrong frame onto it would dress
// it in the wall, so until the right one is there the body wears the colours it remembers from the rest of the clip.
const picture = { frame: -1, weight: 1 }, FRAME_CALLBACK = 'requestVideoFrameCallback' in video;
if (FRAME_CALLBACK && !RECORD) { const watch = (_, m) => { if (S) picture.frame = Math.round(m.mediaTime * S.clip.fps); video.requestVideoFrameCallback(watch); }; video.requestVideoFrameCallback(watch); }
function follow(dt) {
  if (RECORD) return;
  if (!FRAME_CALLBACK) picture.frame = video.seeking || video.readyState < 2 ? -1 : video.currentTime * S.clip.fps - 0.5;
  const off = Math.abs(picture.frame - state.shown);
  if (off > 3.5) picture.weight = 0; else if (picture.weight > 0 || off < 1.6) picture.weight = Math.min(picture.weight + 4 * dt, 1);
}

function setPlaying(p) {
  state.playing = p;
  if (p) { if (state.frame >= S.clip.frames - 2) state.frame = 0; video.currentTime = (state.frame + 0.5) / S.clip.fps; video.playbackRate = Math.max(state.speed, 0.0625); video.play().catch(() => {}); }
  else video.pause();
  buttons();
}

function step(dt) {
  if (!S || busy) return;
  const d = state.director;
  if (d) {
    const late = !RECORD && d.held < 4 && d.seq.at(d.t).phase !== 'orbit' && d.seq.at(d.t).phase !== 'back' && Math.abs(picture.frame - state.frame) > 5;
    if (late && d.t > 0) d.held += dt; else d.t += dt;                     // the video is still on its way: wait, but not for ever
    if (d.t > d.seq.total) { d.t = 0; d.held = 0; }
    const o = d.seq.at(d.t);
    state.frame = state.shown = o.frame; state.reveal = o.reveal; state.scan = o.scan; rig.az = o.az; rig.el = o.el; rig.zoom = 1;
    if (o.phase === 'video') {                                             // real time: let the video run and follow it
      if (video.paused && !RECORD) { video.currentTime = (o.frame + 0.5) / S.clip.fps; video.playbackRate = 1; video.play().catch(() => {}); }
      if (!video.paused) { const lag = o.frame - video.currentTime * S.clip.fps; if (Math.abs(lag) > 8 && !video.seeking && video.readyState > 2) video.currentTime = (o.frame + 0.5) / S.clip.fps; }
    } else if (!video.paused) { video.pause(); seekVideo(o.frame); } else if (!RECORD) seekVideo(o.frame);
    rig.apply(state.shown);
  } else {
    if (state.playing) {
      const f = video.currentTime * S.clip.fps - 0.5;
      state.frame = Math.min(Math.max(f, 0), S.clip.frames - 1);
      if (video.ended || state.frame >= S.clip.frames - 1.5) { video.currentTime = 0.5 / S.clip.fps; video.play().catch(() => {}); }
    }
    state.shown = rig.off < 0.02 ? Math.round(state.frame) : state.frame;
    rig.update(dt, state.shown, state.dragging);
  }
  follow(dt); draw();
}

// ---------------------------------------------------------------- interface
function buttons() {
  const auto = !!state.director;
  $('play').textContent = state.playing ? 'Pause' : 'Play'; $('play').setAttribute('aria-pressed', state.playing);
  $('bullet').setAttribute('aria-pressed', auto);
  $('hint').classList.toggle('gone', !auto && rig.off > 0.05);
}
const panel = new Panel($('panel'), $('timeline'), { left: LEFT, right: RIGHT, reference: REFERENCE, onSeek(f) { stopSequence(); setPlaying(false); state.frame = f; seekVideo(f); } });

const canvas = renderer.domElement; let last = null;
canvas.addEventListener('pointerdown', (e) => { stopSequence(); state.dragging = true; last = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener('pointermove', (e) => { if (!state.dragging) return; rig.drag(e.clientX - last[0], e.clientY - last[1]); last = [e.clientX, e.clientY]; buttons(); });
for (const n of ['pointerup', 'pointercancel']) canvas.addEventListener(n, () => { state.dragging = false; });
canvas.addEventListener('wheel', (e) => { e.preventDefault(); stopSequence(); rig.zoom = Math.min(Math.max(rig.zoom * Math.exp(e.deltaY * 0.0011), 0.3), 1.8); }, { passive: false });

$('play').onclick = () => { stopSequence(); setPlaying(!state.playing); };
$('bullet').onclick = startSequence;
$('home').onclick = () => { stopSequence(); rig.goHome(); };
$('speed').onclick = () => { const s = [1, 0.5, 0.25, 0.1]; state.speed = s[(s.indexOf(state.speed) + 1) % s.length]; $('speed').textContent = `${state.speed}×`; video.playbackRate = state.speed; };
for (const key of Object.keys(show)) {
  const b = $(`t-${key}`);
  b.onclick = () => { show[key] = !show[key]; toggles(); };
}
function toggles() { for (const key of Object.keys(show)) $(`t-${key}`).setAttribute('aria-pressed', show[key]); }
addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT' || e.metaKey || e.ctrlKey) return;
  const act = { ' ': () => $('play').click(), b: startSequence, h: () => $('home').click(), g: () => $('t-ghosts').click(), r: () => $('t-reference').click(), c: () => $('t-gravity').click(), m: () => $('t-memory').click(), d: () => $('t-rivals').click(), s: () => $('t-skeleton').click(), p: () => $('t-paint').click(),
    ArrowLeft: () => nudge(-1), ArrowRight: () => nudge(1) }[e.key];
  if (act) { e.preventDefault(); act(); }
});
function nudge(d) { stopSequence(); setPlaying(false); state.frame = Math.min(Math.max(Math.round(state.frame) + d, 0), S.clip.frames - 1); seekVideo(state.frame); }

function resize() {
  const w = $('stage').clientWidth, h = $('stage').clientHeight;
  renderer.setPixelRatio(RECORD ? 1 : Math.min(devicePixelRatio, 2)); renderer.setSize(w, h, false);
  camera.aspect = w / h; camera.updateProjectionMatrix();
  const dock = RECORD ? 0 : $('dock').offsetHeight; rig.pad = Math.min(dock / h, 0.4);
  document.documentElement.style.setProperty('--dock', `${dock}px`);
  panel.resize();
}
new ResizeObserver(resize).observe($('stage'));

async function main() {
  const bones = loadRig(BASE);
  index = await loadIndex(BASE);
  poster(query.get('clip') || index.clips[0].name);
  rigData = await bones;
  for (const c of index.clips) {
    const b = document.createElement('button');
    b.dataset.name = c.name; b.innerHTML = `<img src="${BASE}/${c.name}/poster.jpg" alt=""><span></span>`; b.querySelector('span').textContent = c.title.split(':')[0]; b.title = c.title;
    b.onclick = async () => { stopSequence(); setPlaying(false); await openClip(c.name); startSequence(); };
    $('clips').appendChild(b);
  }
  $('clips').hidden = index.clips.length < 2;
  resize();
  await openClip(query.get('clip') || index.clips[0].name);
  if (RECORD) {                                                            // scripts/record.py drives time itself
    window.bt = { total: (n) => sequence(S.clip).total, clip: () => S.clip, open: openClip, show, state, rig,
      async frame(t) { if (!state.director) state.director = { t: 0, seq: sequence(S.clip) }; const o = state.director.seq.at(t); await exact(o.frame); state.director.t = t; step(0); },
      async free(frame, az, el, zoom = 1) { state.director = null; state.scan = null; state.reveal = 0; state.frame = frame; rig.az = az; rig.el = el; rig.zoom = zoom; rig.vAz = rig.vEl = 0; await exact(frame); step(0); } };
    document.body.classList.add('record');
  } else {
    startSequence();
    let then = performance.now();
    renderer.setAnimationLoop((now) => { const dt = Math.min((now - then) / 1000, 0.1); then = now; step(dt); });
  }
  window.ready = true;
}
async function exact(frame) {                                              // wait until the right picture is really there
  const target = (Math.round(frame) + 0.5) / S.clip.fps;
  if (Math.abs(video.currentTime - target) > 1e-4) {
    const shown = new Promise((ok) => video.requestVideoFrameCallback(ok));
    const done = new Promise((ok) => video.addEventListener('seeked', ok, { once: true }));
    video.currentTime = target; await done; await Promise.race([shown, new Promise((ok) => setTimeout(ok, 250))]);
  }
  videoTexture.needsUpdate = true;
}
main().catch((e) => { $('loading').hidden = false; $('loading').textContent = `Could not start: ${e.message}`; console.error(e); });
