// bob.html: the 3D tab turns bob's --scene GLB, loaded with the vendored
// Three.js GLTFLoader as anim.html loads its rigs (nothing from another
// site). The GLB carries bob's PBR materials; when it carries no lights or
// camera (the sweep's GLBs do not), the viewer stands in with studio-like
// lights and a camera framing the model. The page's inline script shows
// and hides the panes; this module builds a viewer the first time a
// pane[data-glb] is shown. window.bobView holds the state for tests.
import * as THREE from "three";
import { GLTFLoader } from "./vendor/three/loaders/GLTFLoader.js";

const state = { viewers: 0, errors: [] };
window.bobView = state;

const loader = new GLTFLoader();
const loadGLB = (url) => new Promise((ok, fail) => loader.load(url, ok, undefined, fail));
const rad = (d) => (d * Math.PI) / 180;

// A camera turning about a target: drag to turn, wheel to zoom (anim.js's).
class Orbit {
  constructor(camera, dom, { target, distance, azimuth = 35, elevation = 22 }) {
    Object.assign(this, { camera, target: target.clone(), distance, azimuth, elevation });
    let down = null;
    dom.addEventListener("pointerdown", (e) => {
      down = { x: e.clientX, y: e.clientY, az: this.azimuth, el: this.elevation };
      dom.setPointerCapture(e.pointerId);
    });
    dom.addEventListener("pointermove", (e) => {
      if (!down) return;
      this.azimuth = down.az - (e.clientX - down.x) * 0.3;
      this.elevation = Math.max(-20, Math.min(85, down.el + (e.clientY - down.y) * 0.3));
    });
    dom.addEventListener("pointerup", () => { down = null; });
    dom.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.distance = Math.max(this.min, Math.min(this.max, this.distance * Math.exp(e.deltaY * 0.001)));
    }, { passive: false });
  }
  update() {
    const a = rad(this.azimuth), e = rad(this.elevation);
    const off = new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e));
    this.camera.position.copy(this.target).addScaledVector(off, this.distance);
    this.camera.lookAt(this.target);
  }
}

async function build(pane) {
  const canvas = document.createElement("canvas");
  pane.appendChild(canvas);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x262a32);
  const gltf = await loadGLB(pane.dataset.glb);
  scene.add(gltf.scene);

  // Frame the model: bob's GLB is y up; look at the bounding sphere.
  const box = new THREE.Box3().setFromObject(gltf.scene);
  const center = box.getCenter(new THREE.Vector3());
  const radius = Math.max(box.getSize(new THREE.Vector3()).length() / 2, 1e-6);
  let camera = gltf.cameras?.[0];
  if (!camera) camera = new THREE.PerspectiveCamera(40, 1, radius / 100, radius * 40);

  let lights = 0;
  gltf.scene.traverse((o) => { if (o.isLight) lights++; });
  if (!lights) {
    scene.add(new THREE.HemisphereLight(0xeef4ff, 0x59503f, 1.5));
    const key = new THREE.DirectionalLight(0xfff2e0, 2.6);
    key.position.copy(center).add(new THREE.Vector3(radius * 2, radius * 3, radius * 2));
    const rim = new THREE.DirectionalLight(0xdfe8ff, 1.1);
    rim.position.copy(center).add(new THREE.Vector3(-radius * 2, radius * 1.5, -radius * 2.5));
    scene.add(key, rim);
  }

  const orbit = new Orbit(camera, canvas, { target: center, distance: radius * 2.4 });
  orbit.min = radius * 0.3;
  orbit.max = radius * 12;
  const draw = () => {
    const w = canvas.clientWidth, h = canvas.clientHeight, r = renderer.getPixelRatio();
    if (canvas.width !== Math.floor(w * r) || canvas.height !== Math.floor(h * r)) {
      renderer.setSize(w, h, false);
      camera.aspect = w / Math.max(1, h);
      camera.updateProjectionMatrix();
    }
    orbit.update();
    renderer.render(scene, camera);
  };
  const loop = () => {
    if (!pane.hidden) draw();
    requestAnimationFrame(loop);
  };
  loop();
  state.viewers++;
}

for (const pane of document.querySelectorAll('.pane[data-pane="3d"][data-glb]')) {
  const btn = pane.closest(".views").querySelector('.tabs button[data-view="3d"]');
  btn.addEventListener("click", () => {
    if (pane.dataset.started) return;
    pane.dataset.started = "1";
    build(pane).catch((e) => {
      state.errors.push(`${pane.dataset.glb}: ${e.message || e}`);
      const p = document.createElement("p");
      p.className = "note";
      p.textContent = `could not load ${pane.dataset.glb}: ${e.message || e}`;
      pane.appendChild(p);
    });
  });
}
