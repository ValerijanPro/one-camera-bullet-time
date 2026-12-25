// The place. The video is not a flat backdrop: it is projected from the recovered camera position onto a floor and a wall, like
// a photographer's cove. From the original viewpoint that is exactly the video; from anywhere else the picture falls apart
// into the two planes and the reconstructed athlete is left standing between them.
import * as THREE from 'three';
import { PROJECT } from './body.js';

export function worldFromCamera(clip) {
  const up = new THREE.Vector3(...clip.ground.normal).normalize();
  const fwd = new THREE.Vector3(0, 0, 1).addScaledVector(up, -up.z).normalize();
  const right = new THREE.Vector3().crossVectors(fwd, up);
  const c = new THREE.Vector3(...clip.bone_centre);
  const origin = c.clone().addScaledVector(up, -(up.dot(c) + clip.ground.height));
  const R = new THREE.Matrix4().set(right.x, right.y, right.z, 0, up.x, up.y, up.z, 0, -fwd.x, -fwd.y, -fwd.z, 0, 0, 0, 0, 1);
  return R.multiply(new THREE.Matrix4().makeTranslation(-origin.x, -origin.y, -origin.z));
}

// far, near: world z of the wall and of the front edge of the floor
export function cove(clip, W, uniforms, { far, near }) {
  const inv = W.clone().invert();
  const m = new THREE.ShaderMaterial({
    uniforms: { ...uniforms, uPlate: { value: null }, uEmpty: { value: 0 }, uDim: { value: 1 }, uFade: { value: 0 }, uInv: { value: inv } },
    transparent: true, depthWrite: false,                                   // one-sided: from behind, the wall is not there
    vertexShader: `uniform mat4 uInv; varying vec3 vCam;
      void main() { vec4 w = modelMatrix * vec4(position, 1.0); vCam = (uInv * w).xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `${PROJECT} uniform sampler2D uPlate; uniform float uEmpty, uDim, uFade; varying vec3 vCam;
      void main() {
        if (vCam.z < 0.5) discard;
        vec2 uv = toVideo(vCam);
        if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) discard;
        vec3 c = mix(videoAt(uv), texture2D(uPlate, uv).rgb, uEmpty);
        vec2 e = smoothstep(vec2(0.0), vec2(0.16, 0.20), min(uv, 1.0 - uv));
        gl_FragColor = vec4(c * uDim, mix(1.0, e.x * e.y, uFade));
        #include <colorspace_fragment>
      }`,
  });
  const wide = 40;
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(wide, near - far).rotateX(-Math.PI / 2).translate(0, 0, (near + far) / 2), m);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(wide, 14).translate(0, 7, far), m);
  const g = new THREE.Group();
  g.add(floor, wall);
  g.renderOrder = -2; floor.renderOrder = wall.renderOrder = -2;
  return { group: g, material: m };
}

export function grid() {
  const m = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, uniforms: { uOpacity: { value: 0 }, uColor: { value: new THREE.Color(0x9fb3a6) } },
    vertexShader: 'varying vec2 vP; void main() { vP = position.xz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `varying vec2 vP; uniform float uOpacity; uniform vec3 uColor;
      float lines(float step_, float w) { vec2 q = abs(fract(vP / step_ - 0.5) - 0.5) * step_; vec2 d = fwidth(vP) * w;
        vec2 l = 1.0 - smoothstep(d * 0.5, d * 1.5, q); return max(l.x, l.y); }
      void main() { float r = length(vP); float a = max(lines(1.0, 1.0) * 0.55, lines(0.25, 0.7) * 0.10);
        gl_FragColor = vec4(uColor, a * uOpacity * exp(-r * r / 22.0)); }`,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(24, 24).rotateX(-Math.PI / 2), m);
  mesh.position.y = 0.002; mesh.renderOrder = -1;
  return mesh;
}
