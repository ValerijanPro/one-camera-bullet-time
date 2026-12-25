// Loads what bullettime/export.py wrote: one shared rig, and per clip a JSON plus a packed binary.
const TYPES = { int16: Int16Array, uint16: Uint16Array, uint8: Uint8Array };

function unpack(buffer, layout) {
  const out = {};
  for (const [name, e] of Object.entries(layout)) {
    const n = e.shape.reduce((a, b) => a * b, 1);
    const raw = new TYPES[e.type](buffer, e.offset, n);
    out[name] = e.scale ? Float32Array.from(raw, (v) => v * e.scale) : raw;
    out[name].shape = e.shape;
  }
  return out;
}

const get = async (url, kind) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r[kind]();
};

export async function loadRig(base) {
  const [layout, bin] = await Promise.all([get(`${base}/rig.json`, 'json'), get(`${base}/rig.bin`, 'arrayBuffer')]);
  return unpack(bin, layout);
}

export async function loadClip(base, name) {
  const [info, bin] = await Promise.all([get(`${base}/${name}/clip.json`, 'json'), get(`${base}/${name}/clip.bin`, 'arrayBuffer')]);
  return { ...info, url: `${base}/${name}`, data: unpack(bin, info.layout) };
}

export const loadIndex = (base) => get(`${base}/index.json`, 'json');
