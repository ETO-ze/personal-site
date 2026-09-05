<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import * as THREE from 'three'
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js'
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js'
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js'
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js'
import fragmentShader from '../shaders/blackHole.frag.glsl?raw'
import vertexShader from '../shaders/blackHole.vert.glsl?raw'

const canvas = ref(null)
const heroActive = ref(true)

let renderer
let composer
let material
let geometry
let animationFrame = 0
let resizeTimer = 0
let heroObserver
let contextLost = false
let pageVisible = true
let lastFrame = 0
let startTime = 0

const pointerTarget = new THREE.Vector2()
const pointerCurrent = new THREE.Vector2()
const isCompact = window.matchMedia('(max-width: 720px), (pointer: coarse)').matches
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
const staticMode = isCompact || reduceMotion

const uniforms = {
  uResolution: { value: new THREE.Vector2(1, 1) },
  uCenter: { value: new THREE.Vector2(0.34, -0.08) },
  uPointer: { value: pointerCurrent },
  uTime: { value: 0 },
  uQuality: { value: staticMode ? 0.52 : 1 },
}

function updateCenter(width) {
  if (width <= 720) {
    uniforms.uCenter.value.set(0, 0.02)
  } else if (width <= 1100) {
    uniforms.uCenter.value.set(0.23, -0.15)
  } else {
    uniforms.uCenter.value.set(0.4, -0.12)
  }
}

function resize() {
  if (!renderer || !composer) return

  const width = Math.max(window.innerWidth, 1)
  const height = Math.max(window.innerHeight, 1)
  const pixelBudget = staticMode ? 850_000 : 2_300_000
  const renderScale = Math.min(1, Math.sqrt(pixelBudget / (width * height)))
  const renderWidth = Math.max(1, Math.round(width * renderScale))
  const renderHeight = Math.max(1, Math.round(height * renderScale))

  renderer.setPixelRatio(1)
  renderer.setSize(renderWidth, renderHeight, false)
  composer.setPixelRatio(1)
  composer.setSize(renderWidth, renderHeight)
  uniforms.uResolution.value.set(renderWidth, renderHeight)
  updateCenter(width)

  renderOnce()
}

function renderFrame(now) {
  if (!composer || contextLost) return
  pointerCurrent.lerp(pointerTarget, 0.045)
  uniforms.uTime.value = (now - startTime) / 1000
  composer.render()
}

function loop(now) {
  animationFrame = 0
  if (!heroActive.value || !pageVisible || staticMode || contextLost) return

  if (now - lastFrame >= 1000 / 30) {
    lastFrame = now
    renderFrame(now)
  }
  animationFrame = requestAnimationFrame(loop)
}

function startAnimation() {
  if (animationFrame || staticMode || !heroActive.value || !pageVisible || contextLost) return
  animationFrame = requestAnimationFrame(loop)
}

function stopAnimation() {
  if (!animationFrame) return
  cancelAnimationFrame(animationFrame)
  animationFrame = 0
}

function renderOnce() {
  requestAnimationFrame((now) => renderFrame(now))
}

function handlePointerMove(event) {
  if (staticMode) return
  pointerTarget.set(
    THREE.MathUtils.clamp((event.clientX / window.innerWidth) * 2 - 1, -1, 1),
    THREE.MathUtils.clamp(1 - (event.clientY / window.innerHeight) * 2, -1, 1),
  )
}

function handleVisibilityChange() {
  pageVisible = document.visibilityState === 'visible'
  if (pageVisible) {
    renderOnce()
    startAnimation()
  } else {
    stopAnimation()
  }
}

function handleResize() {
  window.clearTimeout(resizeTimer)
  resizeTimer = window.setTimeout(resize, 120)
}

function handleContextLost(event) {
  event.preventDefault()
  contextLost = true
  stopAnimation()
}

function handleContextRestored() {
  contextLost = false
  resize()
  startAnimation()
}

onMounted(() => {
  startTime = performance.now()
  try {
    renderer = new THREE.WebGLRenderer({
      canvas: canvas.value,
      antialias: false,
      alpha: false,
      depth: false,
      stencil: false,
      powerPreference: 'high-performance',
    })
  } catch {
    return
  }
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 0.74
  renderer.setClearColor(0x000000, 1)

  const scene = new THREE.Scene()
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1)
  geometry = new THREE.PlaneGeometry(2, 2)
  material = new THREE.ShaderMaterial({
    uniforms,
    vertexShader,
    fragmentShader,
    defines: { RAY_STEPS: staticMode ? 96 : 112 },
    depthTest: false,
    depthWrite: false,
  })
  scene.add(new THREE.Mesh(geometry, material))

  composer = new EffectComposer(renderer)
  composer.addPass(new RenderPass(scene, camera))
  composer.addPass(
    new UnrealBloomPass(new THREE.Vector2(1, 1), staticMode ? 0.32 : 0.42, 0.34, 1.08),
  )
  composer.addPass(new OutputPass())

  heroObserver = new IntersectionObserver(
    ([entry]) => {
      heroActive.value = entry.isIntersecting
      if (heroActive.value) {
        renderOnce()
        startAnimation()
      } else {
        stopAnimation()
      }
    },
    { threshold: 0.04 },
  )
  const hero = document.querySelector('#home')
  if (hero) heroObserver.observe(hero)

  resize()
  if (staticMode) renderOnce()
  else startAnimation()

  window.addEventListener('resize', handleResize, { passive: true })
  window.addEventListener('pointermove', handlePointerMove, { passive: true })
  document.addEventListener('visibilitychange', handleVisibilityChange)
  canvas.value.addEventListener('webglcontextlost', handleContextLost)
  canvas.value.addEventListener('webglcontextrestored', handleContextRestored)
})

onBeforeUnmount(() => {
  stopAnimation()
  window.clearTimeout(resizeTimer)
  heroObserver?.disconnect()
  window.removeEventListener('resize', handleResize)
  window.removeEventListener('pointermove', handlePointerMove)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  canvas.value?.removeEventListener('webglcontextlost', handleContextLost)
  canvas.value?.removeEventListener('webglcontextrestored', handleContextRestored)
  geometry?.dispose()
  material?.dispose()
  composer?.dispose()
  renderer?.dispose()
})
</script>

<template>
  <canvas
    ref="canvas"
    class="black-hole-scene"
    :class="{ 'is-beyond-hero': !heroActive }"
    aria-hidden="true"
  ></canvas>
</template>
