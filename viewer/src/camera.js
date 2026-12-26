// One camera with two ends: exactly the camera that filmed the video, and a free one a few metres from the athlete. In between,
// distance and field of view trade off so the athlete stays the same size on screen (a dolly zoom).
import * as THREE from 'three';

const smooth = (a, b, x) => { const t = Math.min(Math.max((x - a) / (b - a), 0), 1); return t * t * (3 - 2 * t); };
export const TAU = Math.PI * 2;
const NEAR_DISTANCE = 5.2, NEAR_HALF_HEIGHT = 1.28;

export class Rig {
  constructor(camera) { this.camera = camera; this.az = 0; this.el = 0; this.zoom = 1; this.vAz = 0; this.vEl = 0; this.home = null; this.pad = 0; }

  setClip(clip, W, hipsWorld, top = 1.9, wide = 0) {                       // top: how high the athlete reaches; wide: metres that have to fit across
    this.wide = wide;
    this.half = Math.max(NEAR_HALF_HEIGHT, top / 2 + 0.22); this.middle = Math.max(0.98, top / 2 + 0.02);
    const c = clip.camera, axis = (x, y, z) => new THREE.Vector3(x, y, z).transformDirection(W);
    this.source = new THREE.Vector3().applyMatrix4(W);
    this.sourceTurn = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(axis(1, 0, 0), axis(0, -1, 0), axis(0, 0, -1)));
    this.sourceTan = c.height / 2 / c.fy * 0.998; this.sourceAspect = c.width / c.height;
    this.clip = c;
    this.path = hipsWorld;                                                 // smoothed athlete position per frame
    const back = W.clone().invert(), pixel = hipsWorld.map((h) => { const q = h.clone().applyMatrix4(back); return [q.x / q.z * c.fx + c.cx, q.y / q.z * c.fy + c.cy]; });
    this.athleteU = pixel.map((q) => q[0]);
    this.athleteV = pixel.map((q) => q[1]).sort((a, b) => a - b)[pixel.length >> 1];
    this.reset();
  }

  reset() { this.az = this.el = this.vAz = this.vEl = 0; this.zoom = 1; this.home = null; }
  goHome() { this.home = { az: this.az, el: this.el, to: Math.round(this.az / TAU) * TAU, t: 0 }; this.vAz = this.vEl = 0; }

  // 0 at the original viewpoint, 1 from about 30 degrees away
  get off() { const a = this.az - Math.round(this.az / TAU) * TAU; return smooth(0.01, 0.55, Math.hypot(a, this.el)); }

  drag(dx, dy) { this.home = null; this.vAz = -dx * 0.0062; this.vEl = dy * 0.0042; this.az += this.vAz; this.el += this.vEl; this.clamp(); }
  clamp() { this.el = Math.min(Math.max(this.el, -0.04), 1.35); }

  update(dt, frame, dragging) {
    if (this.home) {
      const h = this.home; h.t = Math.min(h.t + dt / 0.9, 1);
      const k = smooth(0, 1, h.t);
      this.az = h.az + (h.to - h.az) * k; this.el = h.el * (1 - k); this.zoom += (1 - this.zoom) * k;
      if (h.t === 1) this.reset();
    } else if (!dragging) {
      const f = Math.exp(-dt * 4.5);
      this.az += this.vAz * dt * 60 * f; this.el += this.vEl * dt * 60 * f; this.vAz *= f; this.vEl *= f; this.clamp();
    }
    this.apply(frame);
  }

  apply(frame) {
    const cam = this.camera, s = this.off, n = this.path.length;
    const f = Math.min(Math.max(frame, 0), n - 1), i = Math.floor(f), t = new THREE.Vector3().lerpVectors(this.path[i], this.path[Math.min(i + 1, n - 1)], f - i);
    t.y = this.middle;
    const v = this.source.clone().sub(t), far = v.length();
    const az = Math.atan2(v.x, v.z) + this.az, el = Math.asin(v.y / far) + this.el;
    const dist = Math.exp(Math.log(far) * (1 - s) + Math.log(NEAR_DISTANCE * this.half / NEAR_HALF_HEIGHT) * s);
    const m = new THREE.Matrix4(), up = new THREE.Vector3(0, 1, 0), turn = new THREE.Quaternion();
    // how the source camera is turned compared with one that looks straight at the athlete; fades out with s
    const own = turn.setFromRotationMatrix(m.lookAt(this.source, t, up)).invert().multiply(this.sourceTurn).clone().slerp(new THREE.Quaternion(), s);
    cam.position.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).multiplyScalar(dist).add(t);
    cam.position.y = Math.max(cam.position.y, 0.06);
    cam.quaternion.setFromRotationMatrix(m.lookAt(cam.position, t, up)).multiply(own);
    // source end: the video covers the window and follows the athlete if the window is too narrow or too flat to show all of it;
    // free end: narrow windows crop the sides, not the athlete. pad: share of the window's height that the controls cover.
    const c = this.clip, pad = this.pad, clamp = (x, lo, hi) => (lo > hi ? (lo + hi) / 2 : Math.min(Math.max(x, lo), hi));
    const sourceTan = Math.max(this.sourceTan * Math.min(1, this.sourceAspect / cam.aspect), Math.min(this.wide / 2 / far, this.sourceTan * this.sourceAspect) / cam.aspect);
    const half = (sourceTan * far * (1 - s) + this.half * Math.max(1, 1.05 / cam.aspect) / (1 - pad) * s) * this.zoom, tan = half / dist;
    const hv = sourceTan * c.fy, hu = sourceTan * cam.aspect * c.fy, u = this.athleteU[i] + (this.athleteU[Math.min(i + 1, n - 1)] - this.athleteU[i]) * (f - i);
    const x = (clamp(u, hu, c.width - hu) - c.cx) / c.fx, y = -(clamp(this.athleteV + hv * pad, hv, c.height - hv + 2 * hv * pad) - c.cy) / c.fy;
    cam.fov = THREE.MathUtils.radToDeg(2 * Math.atan(tan));
    cam.near = Math.max(dist * 0.2, 0.05); cam.far = dist + 60;
    cam.updateProjectionMatrix();
    const stretch = 1 + (c.fx / c.fy - 1) * (1 - s);                       // real lenses: fx and fy differ by about 1 %
    cam.projectionMatrix.elements[0] *= stretch;
    cam.projectionMatrix.elements[8] = x * (1 - s) / (tan * cam.aspect) * stretch;   // lens shift: the picture is an off-centre crop of the frame
    cam.projectionMatrix.elements[9] = y * (1 - s) / tan - pad * s;
    cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
    cam.updateMatrixWorld();
  }
}
export { smooth };
