// Scene three.js mô phỏng thiết bị thật trên trang chủ: hộp nhựa, LED, còi, hai servo, ESP32-CAM và HC-SR04.
import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'

const INK = 0x111827
const WHITE = 0xffffff
const PAPER = 0xf3f4f6
const LINE = 0xe5e7eb
const BLUE = 0x0ea5e9
const RED = 0xdc2626
const YELLOW = 0xeab308
const GREEN = 0x059669

const BOX_W = 1.5
const BOX_H = 0.5
const BOX_D = 1.9
const FRONT_Z = BOX_D / 2
const BACK_Z = -BOX_D / 2
const BB_FACE = BOX_H - 0.01 - 0.09
const PLATE_TOP = BOX_H + 0.056
const PAN_Z = 0.12
const ORBIT_R = 1.45

type Vec3 = [number, number, number]
type Materials = ReturnType<typeof createMaterials>

const m4 = new THREE.Matrix4()

// Tạo bộ vật liệu dùng chung cho mọi chi tiết.
function createMaterials() {
  return {
    glass: new THREE.MeshStandardMaterial({ color: BLUE, roughness: 0.08, transparent: true, opacity: 0.14, depthWrite: false }),
    edge: new THREE.LineBasicMaterial({ color: INK, transparent: true, opacity: 0.35 }),
    pcb: new THREE.MeshStandardMaterial({ color: 0x1f2937, roughness: 0.7 }),
    blue: new THREE.MeshStandardMaterial({ color: BLUE, roughness: 0.45 }),
    white: new THREE.MeshStandardMaterial({ color: WHITE, roughness: 0.35 }),
    card: new THREE.MeshStandardMaterial({ color: PAPER, roughness: 0.95 }),
    hole: new THREE.MeshStandardMaterial({ color: LINE, roughness: 0.8 }),
    silver: new THREE.MeshStandardMaterial({ color: LINE, roughness: 0.25, metalness: 0.85 }),
    ink: new THREE.MeshStandardMaterial({ color: INK, roughness: 0.6 }),
    lens: new THREE.MeshStandardMaterial({ color: INK, emissive: BLUE, emissiveIntensity: 0.6, roughness: 0.15 }),
    eye: new THREE.MeshStandardMaterial({ color: BLUE, emissive: BLUE, emissiveIntensity: 1, roughness: 0.3 }),
    flash: new THREE.MeshStandardMaterial({ color: WHITE, emissive: WHITE, emissiveIntensity: 0.4 }),
    leds: [RED, YELLOW, GREEN].map(
      (c) => new THREE.MeshStandardMaterial({ color: c, emissive: c, emissiveIntensity: 0.15, roughness: 0.25, transparent: true, opacity: 0.92 }),
    ),
  }
}

// Tạo khối hộp bo góc.
function rbox(w: number, h: number, d: number, r = 0.03): THREE.BufferGeometry {
  return new RoundedBoxGeometry(w, h, d, 3, r)
}

// Tạo khối hộp vuông góc.
function box(w: number, h: number, d: number): THREE.BufferGeometry {
  return new THREE.BoxGeometry(w, h, d)
}

// Tạo khối trụ đứng.
function cyl(r: number, h: number, seg = 40): THREE.BufferGeometry {
  return new THREE.CylinderGeometry(r, r, h, seg)
}

// Tạo mesh, đặt vị trí và thêm vào nhóm cha.
function part(geo: THREE.BufferGeometry, m: THREE.Material, parent: THREE.Object3D, x = 0, y = 0, z = 0): THREE.Mesh {
  const mesh = new THREE.Mesh(geo, m)
  mesh.position.set(x, y, z)
  parent.add(mesh)
  return mesh
}

// Tạo khối trụ nằm ngang hướng ra phía trước.
function cylZ(r: number, h: number, m: THREE.Material, parent: THREE.Object3D, x: number, y: number, z: number, seg = 40): THREE.Mesh {
  const mesh = part(cyl(r, h, seg), m, parent, x, y, z)
  mesh.rotation.x = Math.PI / 2
  return mesh
}

// Vẽ một sợi dây cắm cong đi qua các điểm cho trước.
function wire(points: Vec3[], m: THREE.Material, parent: THREE.Object3D): void {
  const curve = new THREE.CatmullRomCurve3(points.map(([x, y, z]) => new THREE.Vector3(x, y, z)))
  part(new THREE.TubeGeometry(curve, 48, 0.012, 8), m, parent)
}

// Dựng vỏ hộp nhựa trong suốt có viền cạnh.
function buildShell(robot: THREE.Group, mat: Materials): void {
  const shell = part(rbox(BOX_W, BOX_H, BOX_D, 0.03), mat.glass, robot, 0, BOX_H / 2, 0)
  shell.renderOrder = 2
  const edges = new THREE.LineSegments(new THREE.EdgesGeometry(box(BOX_W, BOX_H, BOX_D)), mat.edge)
  edges.position.set(0, BOX_H / 2, 0)
  robot.add(edges)
}

// Dựng breadboard dán úp dưới nắp cùng linh kiện và dây cắm.
function buildBreadboard(robot: THREE.Group, mat: Materials): void {
  const circuit = new THREE.Group()
  circuit.rotation.y = Math.PI / 2
  circuit.position.z = -0.2
  robot.add(circuit)
  part(rbox(1.24, 0.09, 0.5, 0.02), mat.white, circuit, 0, BB_FACE + 0.045, 0)
  for (const s of [-1, 1]) {
    part(box(1.14, 0.004, 0.014), mat.blue, circuit, 0, BB_FACE, s * 0.215)
    part(box(1.14, 0.004, 0.014), mat.ink, circuit, 0, BB_FACE, s * 0.185)
  }
  const holes = new THREE.InstancedMesh(box(0.018, 0.004, 0.018), mat.hole, 22 * 6)
  let n = 0
  for (let i = 0; i < 22; i++) {
    for (let j = 0; j < 6; j++) {
      m4.makeTranslation(-0.54 + i * 0.0514, BB_FACE, -0.13 + j * 0.052)
      holes.setMatrixAt(n++, m4)
    }
  }
  circuit.add(holes)
  part(cyl(0.04, 0.12), mat.blue, circuit, -0.12, BB_FACE - 0.06, -0.1)
  part(box(0.22, 0.04, 0.08), mat.ink, circuit, 0.12, BB_FACE - 0.02, -0.02)
  const colors = [mat.blue, mat.white, mat.ink]
  const jumpers: [number, number, number, number][] = [
    [-0.5, -0.12, -0.2, -0.05],
    [-0.3, 0.12, 0.05, 0.1],
    [0.0, -0.12, 0.25, 0.05],
    [0.22, 0.12, 0.5, -0.1],
  ]
  jumpers.forEach(([x1, z1, x2, z2], i) => {
    const h = 0.07 + (i % 3) * 0.04
    const points: Vec3[] = [
      [x1, BB_FACE, z1],
      [x1 + (x2 - x1) * 0.25, BB_FACE - h, z1 + (z2 - z1) * 0.25],
      [x1 + (x2 - x1) * 0.75, BB_FACE - h, z1 + (z2 - z1) * 0.75],
      [x2, BB_FACE, z2],
    ]
    wire(points, colors[i % 3]!, circuit)
  })
}

// Dựng ba LED đỏ, vàng, xanh ở mặt trước và trả về phần chóp để làm hiệu ứng sáng.
function buildLeds(robot: THREE.Group, mat: Materials): THREE.Mesh[] {
  const y = 0.16
  const colors = [mat.blue, mat.white, mat.ink]
  return mat.leds.map((m, i) => {
    const x = (i - 1) * 0.38
    part(new THREE.TorusGeometry(0.1, 0.014, 10, 36), m, robot, x, y, FRONT_Z + 0.006)
    cylZ(0.09, 0.07, m, robot, x, y, FRONT_Z + 0.035)
    const dome = part(new THREE.SphereGeometry(0.09, 28, 18, 0, Math.PI * 2, 0, Math.PI / 2), m, robot, x, y, FRONT_Z + 0.07)
    dome.rotation.x = Math.PI / 2
    const points: Vec3[] = [
      [-0.05 + i * 0.05, BB_FACE, 0.35],
      [-0.04 + i * 0.04, BB_FACE - 0.15, 0.55],
      [x, y + 0.03, FRONT_Z - 0.15],
      [x, y, FRONT_Z - 0.01],
    ]
    wire(points, colors[i]!, robot)
    return dome
  })
}

// Dựng còi chíp ở hông phải gần góc trước.
function buildBuzzer(robot: THREE.Group, mat: Materials): void {
  const z = FRONT_Z - 0.17
  const x = BOX_W / 2
  part(cyl(0.12, 0.06, 12), mat.ink, robot, x + 0.03, 0.2, z).rotation.z = Math.PI / 2
  part(new THREE.TorusGeometry(0.045, 0.006, 8, 28), mat.white, robot, x + 0.061, 0.2, z).rotation.y = Math.PI / 2
  part(new THREE.CircleGeometry(0.015, 16), mat.white, robot, x + 0.061, 0.2, z).rotation.y = Math.PI / 2
  wire([[0.1, BB_FACE, 0.3], [0.45, BB_FACE - 0.12, 0.6], [x - 0.02, 0.2, z]], mat.ink, robot)
}

// Dựng lỗ khoét mặt sau, cổng cắm bên trong và jack nguồn trên nắp.
function buildPorts(robot: THREE.Group, mat: Materials): void {
  const z = BACK_Z - 0.002
  const outline = [[0.07, 0.002], [0.07, 0.28], [0.45, 0.28], [0.45, 0.002]].map(([x, y]) => new THREE.Vector3(x, y, z))
  robot.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(outline), mat.edge))
  part(box(0.36, 0.025, 0.06), mat.silver, robot, 0.26, 0.26, BACK_Z + 0.04)
  const jack = { x: -0.67, z: -0.53 }
  part(rbox(0.15, 0.19, 0.22, 0.015), mat.ink, robot, jack.x, BOX_H + 0.095, jack.z)
  part(new THREE.TorusGeometry(0.04, 0.01, 10, 28), mat.silver, robot, jack.x, BOX_H + 0.1, jack.z - 0.111)
  part(new THREE.CircleGeometry(0.032, 24), mat.pcb, robot, jack.x, BOX_H + 0.1, jack.z - 0.111).rotation.y = Math.PI
  part(cyl(0.008, 0.02), mat.silver, robot, jack.x, BOX_H + 0.1, jack.z - 0.105).rotation.x = Math.PI / 2
}

// Dựng tấm bìa đế trên nắp, thân servo pan và bó dây đi lên servo.
function buildBase(robot: THREE.Group, mat: Materials): void {
  const plateZ = 0.07
  part(box(1.19, 0.056, 1.22), mat.card, robot, 0, BOX_H + 0.028, plateZ)
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) part(cyl(0.022, 0.058, 20), mat.ink, robot, sx * 0.53, BOX_H + 0.028, plateZ + sz * 0.55)
  }
  part(rbox(0.2, 0.19, 0.31, 0.02), mat.blue, robot, 0, PLATE_TOP + 0.095, PAN_Z)
  ;[mat.blue, mat.white, mat.ink].forEach((m, i) => {
    const x = -0.05 + i * 0.05
    const points: Vec3[] = [
      [x, BB_FACE, -0.15],
      [x, BB_FACE - 0.08, -0.08],
      [x, BOX_H - 0.08, -0.06],
      [x, PLATE_TOP + 0.02, -0.06],
      [x * 0.6, PLATE_TOP + 0.08, PAN_Z - 0.16],
    ]
    wire(points, m, robot)
  })
}

// Dựng nhóm xoay ngang gồm tai servo pan, bracket bìa và servo tilt.
function buildPan(robot: THREE.Group, mat: Materials): THREE.Group {
  const pan = new THREE.Group()
  pan.position.set(0, PLATE_TOP + 0.19, PAN_Z)
  robot.add(pan)
  part(box(0.21, 0.06, 0.44), mat.blue, pan, 0, 0.03, 0.03)
  const baseTop = 0.06 + 0.057
  part(box(0.65, 0.057, 0.66), mat.card, pan, 0, 0.06 + 0.0285, 0.05)
  const tri = new THREE.Shape()
  tri.moveTo(0.38, 0)
  tri.lineTo(0.38, 0.575)
  tri.lineTo(-0.28, 0)
  tri.closePath()
  for (const s of [-1, 1]) {
    const geo = new THREE.ExtrudeGeometry(tri, { depth: 0.04, bevelEnabled: false })
    geo.rotateY(-Math.PI / 2)
    geo.translate(0.02, 0, 0)
    part(geo, mat.card, pan, s * 0.305, baseTop, 0)
  }
  part(rbox(0.3, 0.25, 0.19, 0.02), mat.blue, pan, 0, 0.7, 0.28)
  part(cyl(0.07, 0.03), mat.white, pan, -0.165, 0.7, 0.3).rotation.z = Math.PI / 2
  return pan
}

// Dựng mạch ESP32-CAM có camera, cáp, hàng chân và đèn flash.
function buildCamera(tilt: THREE.Group, mat: Materials): void {
  const y = -0.214
  const f = 0.14
  part(rbox(0.49, 0.64, 0.04, 0.012), mat.pcb, tilt, 0, y, 0.12)
  part(box(0.28, 0.25, 0.012), mat.silver, tilt, 0, y + 0.17, f + 0.006)
  part(box(0.15, 0.15, 0.03), mat.ink, tilt, 0, y + 0.17, f + 0.027)
  cylZ(0.05, 0.05, mat.ink, tilt, 0, y + 0.17, f + 0.06)
  part(new THREE.TorusGeometry(0.045, 0.008, 10, 36), mat.silver, tilt, 0, y + 0.17, f + 0.085)
  part(new THREE.CircleGeometry(0.036, 36), mat.lens, tilt, 0, y + 0.17, f + 0.086)
  part(box(0.09, 0.09, 0.006), mat.blue, tilt, 0, y + 0.05, f + 0.003)
  part(box(0.28, 0.08, 0.014), mat.white, tilt, 0, y - 0.03, f + 0.007)
  part(box(0.22, 0.022, 0.016), mat.ink, tilt, 0, y - 0.025, f + 0.008)
  part(box(0.05, 0.05, 0.012), mat.flash, tilt, 0.19, y - 0.13, f + 0.006)
  const pins = new THREE.InstancedMesh(box(0.022, 0.022, 0.008), mat.white, 16)
  for (let i = 0; i < 8; i++) {
    for (const [k, s] of [-1, 1].entries()) {
      m4.makeTranslation(s * 0.205, y + 0.03 + i * 0.034, f + 0.004)
      pins.setMatrixAt(i * 2 + k, m4)
    }
  }
  tilt.add(pins)
}

// Dựng cảm biến HC-SR04 với hai đầu dò như đôi mắt.
function buildSonar(tilt: THREE.Group, mat: Materials): void {
  const y = 0.356
  const z = 0.075
  part(box(0.83, 0.38, 0.03), mat.blue, tilt, 0, y, z)
  for (const sx of [-1, 1]) {
    for (const sy of [-1, 1]) part(new THREE.CircleGeometry(0.014, 16), mat.white, tilt, sx * 0.38, y + sy * 0.15, z + 0.016)
  }
  for (const x of [-0.25, 0, 0.25]) part(box(0.12, 0.06, 0.02), mat.ink, tilt, x, y + 0.05, z - 0.025)
  part(new THREE.CapsuleGeometry(0.028, 0.1, 6, 16), mat.silver, tilt, 0, y + 0.13, z + 0.03).rotation.z = Math.PI / 2
  for (let i = 0; i < 4; i++) {
    const x = -0.06 + i * 0.04
    part(box(0.024, 0.1, 0.02), mat.ink, tilt, x, y - 0.11, z + 0.025)
    part(box(0.008, 0.06, 0.008), mat.silver, tilt, x, y - 0.19, z + 0.025)
  }
  const eyeY = 0.326
  const can = 0.19
  for (const x of [-0.25, 0.25]) {
    cylZ(0.15, 0.02, mat.silver, tilt, x, eyeY, z + 0.025, 8).rotation.y = Math.PI / 8
    cylZ(0.12, can, mat.silver, tilt, x, eyeY, z + 0.015 + can / 2)
    const tip = z + 0.015 + can
    part(new THREE.CircleGeometry(0.1, 36), mat.ink, tilt, x, eyeY, tip + 0.001)
    part(new THREE.ConeGeometry(0.045, 0.04, 32), mat.silver, tilt, x, eyeY, tip + 0.02).rotation.x = Math.PI / 2
    part(new THREE.TorusGeometry(0.072, 0.009, 10, 36), mat.eye, tilt, x, eyeY, tip + 0.003)
  }
}

// Dựng nhóm gật lên xuống gồm tấm bìa đứng, ESP32-CAM và HC-SR04.
function buildTilt(pan: THREE.Group, mat: Materials): THREE.Group {
  const tilt = new THREE.Group()
  tilt.position.set(0, 0.68, 0.38)
  pan.add(tilt)
  part(box(0.57, 0.727, 0.09), mat.card, tilt, 0, -0.1975, 0.045)
  buildCamera(tilt, mat)
  buildSonar(tilt, mat)
  return tilt
}

// Dựng vòng quỹ đạo trên sàn và trả về chấm chạy theo vòng.
function buildOrbit(scene: THREE.Scene): THREE.Mesh {
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(ORBIT_R - 0.006, ORBIT_R + 0.006, 160),
    new THREE.MeshBasicMaterial({ color: BLUE, transparent: true, opacity: 0.55, side: THREE.DoubleSide }),
  )
  ring.rotation.x = -Math.PI / 2
  scene.add(ring)
  const dot = new THREE.Mesh(new THREE.SphereGeometry(0.035, 16, 12), new THREE.MeshBasicMaterial({ color: BLUE }))
  scene.add(dot)
  return dot
}

// Chọn LED đang sáng theo chu kỳ 12 giây: xanh, rồi đỏ, rồi vàng.
function activeLed(t: number): number {
  const p = t % 12
  return p < 7 ? 2 : p < 10 ? 0 : 1
}

// Gắn scene vào phần tử host và trả về hàm dọn dẹp.
export function mountRobot(host: HTMLElement): () => void {
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  Object.assign(renderer.domElement.style, { display: 'block', width: '100%', height: '100%' })
  host.appendChild(renderer.domElement)

  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(28, 1, 0.1, 100)
  const look = new THREE.Vector3(0, 0.95, 0)
  scene.add(new THREE.HemisphereLight(WHITE, 0xcbd5e1, 1.5))
  const keyLight = new THREE.DirectionalLight(WHITE, 2.4)
  keyLight.position.set(3, 5, 4)
  scene.add(keyLight)
  const rimLight = new THREE.DirectionalLight(BLUE, 1.6)
  rimLight.position.set(-4, 2.5, -3)
  scene.add(rimLight)

  const mat = createMaterials()
  const robot = new THREE.Group()
  scene.add(robot)
  buildShell(robot, mat)
  buildBreadboard(robot, mat)
  const leds = buildLeds(robot, mat)
  buildBuzzer(robot, mat)
  buildPorts(robot, mat)
  buildBase(robot, mat)
  const pan = buildPan(robot, mat)
  const tilt = buildTilt(pan, mat)
  const dot = buildOrbit(scene)

  // Đặt tư thế của toàn bộ scene tại thời điểm t giây.
  function pose(t: number): void {
    robot.rotation.y = -0.5 + Math.sin(t * 0.22) * 0.5
    pan.rotation.y = Math.sin(t * 0.7) * 0.6
    tilt.rotation.x = Math.sin(t * 1.05 + 1) * 0.08
    mat.lens.emissiveIntensity = 0.5 + Math.sin(t * 2.4) * 0.25
    mat.eye.emissiveIntensity = 0.8 + Math.sin(t * 1.7) * 0.25
    const on = activeLed(t)
    mat.leds.forEach((m, i) => (m.emissiveIntensity = i === on ? 1.3 : 0.12))
    leds.forEach((l, i) => l.scale.setScalar(i === on ? 1.06 : 1))
    const a = t * 0.6
    dot.position.set(Math.cos(a) * ORBIT_R, 0.01, Math.sin(a) * ORBIT_R)
    camera.position.set(Math.sin(t * 0.15) * 0.7, 1.6 + Math.sin(t * 0.21) * 0.08, 6.8)
    camera.lookAt(look)
  }

  let running = false
  let raf = 0
  const clock = new THREE.Clock()

  // Cập nhật kích thước khung vẽ theo phần tử host.
  function resize(): void {
    const w = host.clientWidth
    const h = host.clientHeight
    if (!w || !h) return
    renderer.setSize(w, h, false)
    camera.aspect = w / h
    camera.updateProjectionMatrix()
    if (!running) renderer.render(scene, camera)
  }

  // Vẽ một khung hình rồi hẹn khung tiếp theo.
  function frame(): void {
    pose(clock.getElapsedTime() + 1.2)
    renderer.render(scene, camera)
    raf = requestAnimationFrame(frame)
  }

  // Bắt đầu chuyển động nếu người dùng không tắt hiệu ứng.
  function start(): void {
    if (running || reduceMotion) return
    running = true
    clock.start()
    raf = requestAnimationFrame(frame)
  }

  // Dừng chuyển động.
  function stop(): void {
    running = false
    cancelAnimationFrame(raf)
  }

  const ro = new ResizeObserver(resize)
  ro.observe(host)
  const io = new IntersectionObserver(([e]) => (e?.isIntersecting ? start() : stop()))
  io.observe(host)
  pose(1.2)
  resize()
  renderer.render(scene, camera)

  return () => {
    stop()
    ro.disconnect()
    io.disconnect()
    scene.traverse((o) => {
      if (o instanceof THREE.Mesh || o instanceof THREE.Line) {
        o.geometry.dispose()
        const ms = Array.isArray(o.material) ? o.material : [o.material]
        ms.forEach((m) => m.dispose())
      }
    })
    renderer.dispose()
    renderer.domElement.remove()
  }
}
