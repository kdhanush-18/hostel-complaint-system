(() => {
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reducedMotion || typeof THREE === "undefined") return;

  const isMobile = window.innerWidth < 768;

  const canvas = document.createElement("canvas");
  canvas.id = "bg-3d-canvas";
  Object.assign(canvas.style, {
    position: "fixed",
    inset: "0",
    width: "100vw",
    height: "100vh",
    zIndex: "-1",
    pointerEvents: "none",
  });
  document.body.prepend(canvas);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(
    60,
    window.innerWidth / window.innerHeight,
    0.1,
    1000
  );
  camera.position.z = 28;

  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: !isMobile });
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile ? 1.25 : 2));

  const group = new THREE.Group();
  scene.add(group);

  // 3D Agentic Network Nodes (Student -> LLM -> LangGraph -> Warden/Staff)
  const nodeCount = isMobile ? 18 : 36;
  const nodes = [];
  const palette = [0x38bdf8, 0x6366f1, 0x22d3ee, 0x818cf8];
  const nodeGeo = new THREE.IcosahedronGeometry(0.45, 1);

  for (let i = 0; i < nodeCount; i++) {
    const nodeMat = new THREE.MeshBasicMaterial({
      color: palette[i % palette.length],
      wireframe: true,
      transparent: true,
      opacity: 0.78,
    });
    const mesh = new THREE.Mesh(nodeGeo, nodeMat);
    mesh.position.set(
      (Math.random() - 0.5) * 38,
      (Math.random() - 0.5) * 22,
      (Math.random() - 0.5) * 18
    );
    mesh.userData.vel = new THREE.Vector3(
      (Math.random() - 0.5) * 0.015,
      (Math.random() - 0.5) * 0.015,
      (Math.random() - 0.5) * 0.015
    );
    group.add(mesh);
    nodes.push(mesh);
  }

  const lineMat = new THREE.LineBasicMaterial({
    color: 0x6366f1,
    transparent: true,
    opacity: 0.25,
  });
  const lineGeo = new THREE.BufferGeometry();
  const lines = new THREE.LineSegments(lineGeo, lineMat);
  group.add(lines);

  let mouseX = 0;
  let mouseY = 0;
  if (!isMobile) {
    window.addEventListener("mousemove", (e) => {
      mouseX = (e.clientX / window.innerWidth - 0.5) * 2;
      mouseY = (e.clientY / window.innerHeight - 0.5) * 2;
    });
  }

  window.addEventListener("resize", () => {
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
  });

  let rafId = null;
  let lastFrame = 0;
  const frameInterval = isMobile ? 1000 / 24 : 1000 / 60;

  function animate(now = 0) {
    rafId = requestAnimationFrame(animate);
    if (document.hidden || now - lastFrame < frameInterval) return;
    lastFrame = now;

    const positions = [];
    for (let i = 0; i < nodes.length; i++) {
      const n = nodes[i];
      n.position.add(n.userData.vel);
      n.rotation.x += 0.01;
      n.rotation.y += 0.01;

      if (Math.abs(n.position.x) > 20) n.userData.vel.x *= -1;
      if (Math.abs(n.position.y) > 12) n.userData.vel.y *= -1;
      if (Math.abs(n.position.z) > 10) n.userData.vel.z *= -1;

      for (let j = i + 1; j < nodes.length; j++) {
        if (n.position.distanceTo(nodes[j].position) < 9.5) {
          positions.push(
            n.position.x, n.position.y, n.position.z,
            nodes[j].position.x, nodes[j].position.y, nodes[j].position.z
          );
        }
      }
    }

    lineGeo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    group.rotation.y += (mouseX * 0.25 - group.rotation.y) * 0.04;
    group.rotation.x += (-mouseY * 0.15 - group.rotation.x) * 0.04;

    renderer.render(scene, camera);
  }

  animate();

  window.addEventListener("beforeunload", () => {
    if (rafId !== null) cancelAnimationFrame(rafId);
    renderer.dispose();
  });
})();
