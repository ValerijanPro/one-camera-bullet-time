// The athlete. The whole clip lives in one float texture (127 bones x frames); the vertex shader skins the rest mesh for any
// frame, in between frames too, so slow motion is smooth and a ghost is just the same mesh with another frame number.
import * as THREE from 'three';

export const BONES = 127;

export function boneTexture(clip) {
  const T = clip.frames, { bone_t: t, bone_q: q, bone_s: s } = clip.data;
  const a = new Float32Array(BONES * 2 * T * 4);
  for (let i = 0; i < BONES * T; i++) {
    a.set([t[3 * i], t[3 * i + 1], t[3 * i + 2], s[i], q[4 * i], q[4 * i + 1], q[4 * i + 2], q[4 * i + 3]], i * 8);
  }
  const tex = new THREE.DataTexture(a, BONES * 2, T, THREE.RGBAFormat, THREE.FloatType);
  tex.needsUpdate = true;
  return tex;
}

export function bodyGeometry(rig, clip) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(clip.data.rest, 3));
  g.setIndex(new THREE.BufferAttribute(rig.faces, 1));
  g.setAttribute('aJoint', new THREE.BufferAttribute(rig.joint, 4));
  g.setAttribute('aWeight', new THREE.BufferAttribute(rig.weight, 4, true));
  const n = rig.joint.length / 4, { paint = new Uint8Array(4 * n), view_uv = new Uint16Array(8 * n), view_w = new Uint8Array(4 * n) } = clip.data;   // a plain body has no colours
  g.setAttribute('aPaint', new THREE.BufferAttribute(paint, 4, true));
  const views = new THREE.InterleavedBuffer(view_uv, 8);
  g.setAttribute('aViewA', new THREE.InterleavedBufferAttribute(views, 4, 0, true));
  g.setAttribute('aViewB', new THREE.InterleavedBufferAttribute(views, 4, 4, true));
  g.setAttribute('aViewW', new THREE.BufferAttribute(view_w, 4, true));
  g.computeVertexNormals();
  return g;
}

const SKIN = /* glsl */`
uniform sampler2D uBones; uniform float uFrame;
attribute vec4 aJoint; attribute vec4 aWeight; attribute vec4 aPaint;
varying vec3 vCam; varying vec3 vCamN; varying vec3 vRest; varying vec4 vPaint;
vec3 qrot(vec4 q, vec3 v) { return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
void skinAt(int f, vec3 rest, vec3 n0, float k, inout vec3 p, inout vec3 n) {
  const vec3 F = vec3(1.0, -1.0, -1.0);                    // MHR axes (y up) -> camera axes (y down, z forward)
  for (int i = 0; i < 4; i++) {
    float w = aWeight[i] * k; if (w <= 0.0) continue;
    int j = int(aJoint[i] + 0.5) * 2;
    vec4 a = texelFetch(uBones, ivec2(j, f), 0), b = texelFetch(uBones, ivec2(j + 1, f), 0);
    p += w * (F * qrot(b, a.w * rest) + a.xyz);
    n += w * (F * qrot(b, n0));
  }
}
void skin(vec3 rest, vec3 n0, out vec3 p, out vec3 n) {
  int last = textureSize(uBones, 0).y - 1;
  float f = clamp(uFrame, 0.0, float(last)), k = fract(f);
  p = vec3(0.0); n = vec3(0.0);
  skinAt(int(f), rest, n0, 1.0 - k, p, n);
  if (k > 0.0) skinAt(min(int(f) + 1, last), rest, n0, k, p, n);
  n = normalize(n);
}
`;

// Adds the skinning to one of three.js's own materials, so lights, shadows and tone mapping keep working.
function skinned(material, uniforms, fragment) {
  material.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, uniforms);
    const std = sh.vertexShader.includes('#include <beginnormal_vertex>') && !material.isMeshDepthMaterial;
    sh.vertexShader = SKIN + sh.vertexShader;
    if (std) {
      sh.vertexShader = sh.vertexShader
        .replace('#include <beginnormal_vertex>', 'vec3 sP, sN; skin(position, normal, sP, sN); vec3 objectNormal = sN; vCamN = sN;')
        .replace('#include <begin_vertex>', 'vec3 transformed = sP; vCam = sP; vRest = position; vPaint = aPaint;');
    } else {
      sh.vertexShader = sh.vertexShader
        .replace('#include <begin_vertex>', 'vec3 sP, sN; skin(position, normal, sP, sN); vec3 transformed = sP; vCam = sP; vCamN = sN; vRest = position; vPaint = aPaint;');
    }
    if (fragment) fragment(sh);
  };
  material.customProgramCacheKey = () => material.type + (fragment ? fragment.name : '');
  return material;
}

export const PROJECT = /* glsl */`
uniform sampler2D uVideo; uniform vec4 uK; uniform vec2 uSize;
vec3 videoAt(vec2 uv) { vec3 c = texture2D(uVideo, uv).rgb; return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c)); }   // three.js leaves video in sRGB
vec2 toVideo(vec3 p) { return vec2((uK.x * p.x / p.z + uK.z) / uSize.x, 1.0 - (uK.y * p.y / p.z + uK.w) / uSize.y); }
`;

// "Paint" throws the video back onto the body from where the camera stood. Skin the camera cannot see right now takes the colour it
// had at another moment of the clip (uMemory: pictures of a few good frames, uViews, and one colour per vertex for the rest, both from paint.py). What was never seen stays a striped suit. uScan (metres above ground) is the height of the reveal sweep.
export function bodyMaterial(uniforms) {
  const m = new THREE.MeshStandardMaterial({ color: 0xc9c6bd, roughness: 0.78, metalness: 0.0 });
  return skinned(m, uniforms, function paint(sh) {
    sh.vertexShader = 'attribute vec4 aViewA, aViewB, aViewW; varying vec4 vViewA, vViewB, vViewW;\n'
      + sh.vertexShader.replace('vPaint = aPaint;', 'vPaint = aPaint; vViewA = aViewA; vViewB = aViewB; vViewW = aViewW;');
    sh.fragmentShader = `
      uniform sampler2D uViews; varying vec4 vViewA, vViewB, vViewW;
      vec3 picture(vec2 uv) { return texture2D(uViews, vec2(uv.x, 1.0 - uv.y)).rgb; }
      uniform float uPaint, uMemory, uScan, uScanOn, uTall; uniform vec3 uCentre, uUp, uScanColor, uSuit, uSuitLine; uniform float uGround; uniform sampler2D uSeen, uPlate;
      varying vec3 vCam; varying vec3 vCamN; varying vec3 vRest; varying vec4 vPaint;
      ${PROJECT}
    ` + sh.fragmentShader.replace('#include <color_fragment>', /* glsl */`#include <color_fragment>
      // a motion-capture suit: dark from ankle to neck and wrist, with contour lines that travel with the skin
      float up = vRest.y / uTall, side = abs(vRest.x) / uTall;
      float suit = smoothstep(0.050, 0.054, up) * (1.0 - smoothstep(0.858, 0.862, up)) * (1.0 - smoothstep(0.288, 0.291, side));
      float soft = fwidth(vRest.y), ring = abs(fract(vRest.y / 0.05) - 0.5) * 0.05;
      float line = (1.0 - smoothstep(0.35 * soft, 1.35 * soft, ring)) * (1.0 - smoothstep(0.006, 0.016, soft));
      diffuseColor.rgb = mix(diffuseColor.rgb, mix(uSuit, uSuitLine, line * 0.55), suit);
      diffuseColor.rgb *= mix(1.0, 0.28, uMemory * (1.0 - suit));             // a pale head next to real skin would look like something the camera saw
      vec3 kept = mix(vPaint.rgb / 12.92, pow((vPaint.rgb + 0.055) / 1.055, vec3(2.4)), step(0.04045, vPaint.rgb));
      float known = dot(vViewW, vec4(1.0));
      vec3 sharp = (vViewW.x * picture(vViewA.xy) + vViewW.y * picture(vViewA.zw) + vViewW.z * picture(vViewB.xy) + vViewW.w * picture(vViewB.zw)) / max(known, 1e-3);
      kept = mix(kept, sharp, smoothstep(0.1, 0.9, known));
      diffuseColor.rgb = mix(diffuseColor.rgb, kept, uMemory * smoothstep(0.25, 0.75, max(vPaint.a, known)));
    `).replace('#include <opaque_fragment>', /* glsl */`
      vec3 cam = vCam + uCentre;
      vec2 uv = toVideo(cam);
      float facing = dot(normalize(vCamN), normalize(-cam));
      float seen = step(vCam.z + 8.0, texture2D(uSeen, uv).r + 0.035) * smoothstep(0.20, 0.48, facing);
      float height = dot(uUp, cam) + uGround;
      vec3 video = videoAt(uv);
      vec3 off = abs(sqrt(video) - sqrt(texture2D(uPlate, uv).rgb));       // the mesh is never exactly the athlete: what looks like the empty scene is not skin
      seen *= mix(1.0, smoothstep(0.05, 0.14, max(off.r, max(off.g, off.b))), uMemory * step(0.5, vPaint.a));
      float above = uScanOn * step(uScan, height);                 // not reached by the sweep yet: still pure video
      outgoingLight = mix(outgoingLight, video * mix(1.0, 0.75 + 0.5 * dot(outgoingLight, vec3(0.333)), 0.6), seen * uPaint * (1.0 - above));
      outgoingLight = mix(outgoingLight, video, above);
      outgoingLight += uScanColor * uScanOn * exp(-pow((height - uScan) / 0.018, 2.0)) * 2.2;
      #include <opaque_fragment>
    `);
  });
}

export function shadowMaterial(uniforms) {
  return skinned(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }), uniforms);
}

// Depth seen from the source camera, to know which skin it could see. Relative to the clip's centre and shifted by 8 m: accurate to
// 8 mm in half floats, which phones can render to, and the cleared value (1) means "nothing here".
export function seenMaterial(uniforms) {
  return new THREE.ShaderMaterial({
    uniforms, side: THREE.DoubleSide,
    vertexShader: `${SKIN}
      void main() { vec3 p, n; skin(position, normal, p, n); vCam = p; vCamN = n; gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0); }`,
    fragmentShader: 'varying vec3 vCam; varying vec3 vCamN; void main() { gl_FragColor = vec4(vCam.z + 8.0, 0.0, 0.0, 1.0); }',
  });
}

export function ghostMaterial(uniforms, color) {
  return new THREE.ShaderMaterial({
    uniforms: { ...uniforms, uColor: { value: new THREE.Color(color) }, uOpacity: { value: 0 } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `${SKIN} varying vec3 vN, vV;
      void main() { vec3 p, n; skin(position, normal, p, n); vCam = p; vCamN = n;
        vec4 mv = modelViewMatrix * vec4(p, 1.0); vN = normalMatrix * n; vV = -mv.xyz; gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `uniform vec3 uColor; uniform float uOpacity; varying vec3 vN, vV; varying vec3 vCam, vCamN;
      void main() { float f = 1.0 - abs(dot(normalize(vN), normalize(vV)));
        gl_FragColor = vec4(uColor * (0.10 + 1.1 * pow(f, 2.2)), uOpacity); }`,
  });
}
