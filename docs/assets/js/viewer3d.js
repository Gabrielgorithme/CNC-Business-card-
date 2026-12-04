/* CubeSat accelerometer, interactive 3D (three.js, self-hosted). Loaded only when "View in 3D" is pressed.
   Model: docs/assets/models/cubesat.glb, built by site/cubesat3d.py from the Fusion export, PCB faces textured
   with the KiCad renders. Fusion is Z-up, three.js is Y-up. */
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";

export function open(host, modelUrl, t, opts) {
  opts = opts || {};
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const stage = host.querySelector(".v3d-stage"), status = host.querySelector(".v3d-status"), cutBtn = host.querySelector(".v3d-cut");
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ antialias: true, stencil: true }); }
  catch (e) { status.textContent = t.nogl; return; }
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.localClippingEnabled = true;
  stage.appendChild(renderer.domElement);
  renderer.domElement.setAttribute("aria-label", t.canvas);

  const scene = new THREE.Scene(); scene.background = new THREE.Color(0xd4d7db);
  const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  const sun = new THREE.DirectionalLight(0xffffff, 1.1); sun.position.set(0.3, 0.6, 0.5); scene.add(sun);
  const cam = new THREE.PerspectiveCamera(30, 1, 0.001, 5);
  const controls = new OrbitControls(cam, renderer.domElement);
  controls.enableDamping = true; controls.enablePan = false; controls.autoRotate = !reduce; controls.autoRotateSpeed = 1.1;
  controls.addEventListener("start", () => { controls.autoRotate = false; });
  renderer.domElement.style.touchAction = "pan-y";   // a vertical swipe still scrolls the page on phones

  const cut = new THREE.Plane(new THREE.Vector3(0, 0, -1), 0);
  let root, home;
  function size() {
    const w = stage.clientWidth, h = stage.clientHeight;
    renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix();
  }
  new ResizeObserver(size).observe(stage); size();

  status.textContent = t.loading;
  const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
  loader.load(modelUrl, (g) => {
    root = g.scene; root.rotation.x = -Math.PI / 2; scene.add(root);
    const box = new THREE.Box3().setFromObject(root), c = box.getCenter(new THREE.Vector3()), r = box.getSize(new THREE.Vector3()).length();
    cut.constant = c.z;
    // clear parts (tank, oil) must not hide what's inside them: no depth writes, drawn after the opaque parts, and
    // pushed slightly back in depth, because the oil's surface lies exactly on the spring's (Fusion cut the spring out of it)
    root.traverse((o) => { if (o.material) { o.material.clippingPlanes = []; if (o.material.transparent) { o.material.depthWrite = false; o.material.polygonOffset = true; o.material.polygonOffsetFactor = 2; o.material.polygonOffsetUnits = 8; o.renderOrder = 1; } } });
    // the spring and magnet are what this sensor is about: drawn after the oil and tank so they show at full strength
    // (opaque parts in front still hide them, through the depth they wrote)
    ["spring", "magnet"].forEach((n) => { const o = root.getObjectByName(n); if (o) o.traverse((m) => { if (m.material) { m.material = m.material.clone(); m.material.transparent = true; m.material.opacity = 1; m.material.depthWrite = true; m.renderOrder = 2; } }); });
    controls.target.copy(c); controls.minDistance = r * 0.6; controls.maxDistance = r * 3;
    const az = 35 * Math.PI / 180, el = 22 * Math.PI / 180, d = r * 1.55;
    home = new THREE.Vector3(c.x + d * Math.cos(el) * Math.sin(az), c.y + d * Math.sin(el), c.z + d * Math.cos(el) * Math.cos(az));
    cam.position.copy(home); controls.update();
    status.textContent = t.hint; cutBtn.disabled = false;
    if (opts.onReady) opts.onReady({ cam, controls, root, center: c, radius: r });
  }, (e) => {
    // GitHub Pages sends the model gzipped: e.total is then the compressed size while e.loaded counts unpacked bytes,
    // so measure against the file's real size (given by the page) and never show more than 99 % before it's ready
    const total = opts.size || e.total;
    if (total) status.textContent = t.loading + " " + Math.min(99, Math.round(100 * e.loaded / total)) + " %";
  },
  () => { status.textContent = t.error; });

  // Section caps, the stencil method: for each group of bodies sharing a cap colour, their back faces add 1 and
  // their front faces subtract 1 in the stencil buffer (both clipped by the cut). A pixel left non-zero looks
  // into a cut solid, so a plane lying on the cut is drawn there in that colour, which also resets the stencil
  // for the next group. Caps are flat, exactly on the cut plane, and filled even for bodies split into several
  // meshes by material. Clear parts (tank, oil) stay open.
  let caps = null;
  function makeCaps() {
    caps = [];
    root.updateMatrixWorld(true);
    const groups = new Map();
    root.children.forEach((body) => {
      const meshes = []; body.traverse((o) => { if (o.isMesh) meshes.push(o); });
      if (!meshes.length || meshes.some((o) => o.material.transparent && o.material.opacity < 1)) return;
      if (body.userData.cap === false) return;   // not a closed solid (the seal, the board's texture sheets): no fill
      const main = meshes.reduce((a, b) => (b.geometry.attributes.position.count > a.geometry.attributes.position.count ? b : a));
      const col = main.material.map ? new THREE.Color(0x1f3f9e) : main.material.color.clone();
      const key = col.getHexString();
      if (!groups.has(key)) groups.set(key, { col, meshes: [] });
      groups.get(key).meshes.push(...meshes);
    });
    const size = new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3()).length() * 2;
    let order = 10;
    groups.forEach(({ col, meshes }) => {
      for (const [side, op] of [[THREE.BackSide, THREE.IncrementWrapStencilOp], [THREE.FrontSide, THREE.DecrementWrapStencilOp]]) {
        const m = new THREE.MeshBasicMaterial({ side, clippingPlanes: [cut], depthWrite: false, depthTest: false, colorWrite: false,
          stencilWrite: true, stencilFunc: THREE.AlwaysStencilFunc, stencilFail: op, stencilZFail: op, stencilZPass: op });
        meshes.forEach((o) => { const sm = new THREE.Mesh(o.geometry, m); sm.renderOrder = order; sm.visible = false; o.add(sm); caps.push(sm); });
      }
      const pm = new THREE.MeshStandardMaterial({ color: col.clone().multiplyScalar(0.8), metalness: 0, roughness: 0.9,
        stencilWrite: true, stencilRef: 0, stencilFunc: THREE.NotEqualStencilFunc,
        stencilFail: THREE.ReplaceStencilOp, stencilZFail: THREE.ReplaceStencilOp, stencilZPass: THREE.ReplaceStencilOp });
      const plane = new THREE.Mesh(new THREE.PlaneGeometry(size, size), pm);
      plane.renderOrder = order + 1; plane.visible = false; plane.onAfterRender = (r) => r.clearStencil();
      scene.add(plane); caps.push(plane); plane.userData.cap = true;
      order += 2;
    });
  }
  function placeCaps() {
    // the cap planes lie on the cut plane (world z = cut.constant), facing the kept side
    caps.forEach((c) => { if (c.userData.cap) { c.position.set(controls.target.x, controls.target.y, cut.constant); c.lookAt(controls.target.x, controls.target.y, cut.constant + 1); } });
  }

  cutBtn.addEventListener("click", () => {
    if (!root) return;
    const on = cutBtn.getAttribute("aria-pressed") !== "true";
    cutBtn.setAttribute("aria-pressed", String(on));
    if (on && !caps) { makeCaps(); placeCaps(); }
    root.traverse((o) => {
      if (!o.material || o.material.colorWrite === false) return;
      o.material.clippingPlanes = on ? [cut] : [];
      o.material.side = on && !(o.material.transparent && o.material.opacity < 1) ? THREE.FrontSide : THREE.DoubleSide;
      o.material.needsUpdate = true;
    });
    caps.forEach((c) => { c.visible = on; });
  });

  let visible = true;
  new IntersectionObserver((es) => { visible = es[0].isIntersecting; }).observe(stage);
  (function loop() { requestAnimationFrame(loop); if (!visible) return; controls.update(); renderer.render(scene, cam); })();
}
