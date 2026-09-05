<script setup>
import { onMounted, onUnmounted, ref } from 'vue'

const canvas = ref(null)
let THREE
let renderer
let scene
let camera
let points
let frameId
let resizeTimer
let running = true
let disposed = false
let reducedMotion = false
const pointer = { x: 0, y: 0 }

function seededRandom(seed) {
  let value = seed % 2147483647
  return () => {
    value = (value * 16807) % 2147483647
    return (value - 1) / 2147483646
  }
}

function buildScene() {
  if (!canvas.value) return

  reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  scene = new THREE.Scene()
  camera = new THREE.PerspectiveCamera(48, 1, 0.1, 100)
  camera.position.z = 9

  renderer = new THREE.WebGLRenderer({
    canvas: canvas.value,
    alpha: true,
    antialias: false,
    powerPreference: 'low-power',
  })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5))

  const random = seededRandom(8242026)
  const count = window.innerWidth < 760 ? 70 : 150
  const positions = new Float32Array(count * 3)
  const colors = new Float32Array(count * 3)

  for (let index = 0; index < count; index += 1) {
    const radius = 4.2 + random() * 8
    const angle = random() * Math.PI * 2
    positions[index * 3] = Math.cos(angle) * radius
    positions[index * 3 + 1] = (random() - 0.5) * 9
    positions[index * 3 + 2] = (random() - 0.5) * 7

    const tone = 0.45 + random() * 0.5
    colors[index * 3] = tone * 0.64
    colors[index * 3 + 1] = tone * 0.78
    colors[index * 3 + 2] = tone
  }

  const starGeometry = new THREE.BufferGeometry()
  starGeometry.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  starGeometry.setAttribute('color', new THREE.BufferAttribute(colors, 3))
  const starMaterial = new THREE.PointsMaterial({
    size: 0.028,
    transparent: true,
    opacity: 0.55,
    vertexColors: true,
    depthWrite: false,
  })
  points = new THREE.Points(starGeometry, starMaterial)
  scene.add(points)

  resize()
  render(0)
}

function resize() {
  if (!renderer || !camera) return
  const width = window.innerWidth
  const height = window.innerHeight
  renderer.setSize(width, height, false)
  camera.aspect = width / height
  camera.updateProjectionMatrix()
}

function handleResize() {
  window.clearTimeout(resizeTimer)
  resizeTimer = window.setTimeout(resize, 100)
}

function handlePointer(event) {
  pointer.x = event.clientX / window.innerWidth - 0.5
  pointer.y = event.clientY / window.innerHeight - 0.5
}

function handleVisibility() {
  running = !document.hidden
  if (running && !reducedMotion) render(performance.now())
}

function render(time) {
  if (!renderer || !scene || !camera || !running) return
  if (!reducedMotion) {
    points.rotation.y = time * 0.000012 + pointer.x * 0.045
    points.rotation.x = pointer.y * 0.02
    camera.position.x += (pointer.x * 0.11 - camera.position.x) * 0.025
    camera.position.y += (-pointer.y * 0.08 - camera.position.y) * 0.025
  }
  renderer.render(scene, camera)
  if (!reducedMotion) frameId = window.requestAnimationFrame(render)
}

onMounted(() => {
  window.addEventListener('resize', handleResize, { passive: true })
  window.addEventListener('pointermove', handlePointer, { passive: true })
  document.addEventListener('visibilitychange', handleVisibility)
  import('three').then((module) => {
    if (disposed) return
    THREE = module
    buildScene()
  })
})

onUnmounted(() => {
  disposed = true
  window.cancelAnimationFrame(frameId)
  window.clearTimeout(resizeTimer)
  window.removeEventListener('resize', handleResize)
  window.removeEventListener('pointermove', handlePointer)
  document.removeEventListener('visibilitychange', handleVisibility)
  points?.geometry.dispose()
  points?.material.dispose()
  renderer?.dispose()
})
</script>

<template>
  <canvas ref="canvas" class="cosmos-scene" aria-hidden="true"></canvas>
</template>
