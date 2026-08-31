// Historical Three.js experiment retained for reference. It is not loaded by the site.
import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js";

    (() => {
      const staticReference = document.body.classList.contains("static-reference");
      const staticTrinaryArtwork = document.body.classList.contains("static-three-star");
      const canvas = document.getElementById("cosmic-bg");
      if (!canvas) return;

      const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      const isMobile = window.matchMedia("(max-width: 720px)").matches;
      const scene = new THREE.Scene();
      scene.fog = new THREE.FogExp2(0x00040a, 0.021);

      const camera = new THREE.PerspectiveCamera(isMobile ? 54 : 46, window.innerWidth / window.innerHeight, 0.1, 900);
      camera.position.set(0, 0.5, isMobile ? 9 : 7.6);
      camera.lookAt(0, -0.85, -19);
      scene.add(camera);

      const renderer = new THREE.WebGLRenderer({
        canvas,
        antialias: false,
        alpha: true,
        powerPreference: "high-performance",
      });
      renderer.setClearColor(0x000004, staticReference ? 0 : 1);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile ? 1.15 : 1.55));
      renderer.setSize(window.innerWidth, window.innerHeight, false);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.08;

      let planetDepthOccluder = null;
      if (staticReference) {
        planetDepthOccluder = new THREE.Mesh(
          new THREE.CircleGeometry(70, 160),
          new THREE.MeshBasicMaterial({
            colorWrite: false,
            depthWrite: true,
            depthTest: true,
            side: THREE.DoubleSide,
          })
        );
        planetDepthOccluder.position.set(0, isMobile ? -70.3 : -71.25, -30);
        planetDepthOccluder.renderOrder = -100;
        planetDepthOccluder.frustumCulled = false;
        camera.add(planetDepthOccluder);
      }

      document.body.classList.add("cosmic-ready");

      const root = new THREE.Group();
      scene.add(root);

      const makePoints = (count, spread, colorA, colorB, size) => {
        const positions = new Float32Array(count * 3);
        const colors = new Float32Array(count * 3);
        const c1 = new THREE.Color(colorA);
        const c2 = new THREE.Color(colorB);
        const color = new THREE.Color();

        for (let i = 0; i < count; i += 1) {
          const radius = spread * (0.28 + Math.random() * 0.72);
          const theta = Math.random() * Math.PI * 2;
          const phi = Math.acos(THREE.MathUtils.randFloatSpread(2));
          positions[i * 3] = radius * Math.sin(phi) * Math.cos(theta);
          positions[i * 3 + 1] = radius * Math.sin(phi) * Math.sin(theta) * 0.58;
          positions[i * 3 + 2] = -26 - Math.abs(radius * Math.cos(phi)) - Math.random() * 90;

          color.copy(c1).lerp(c2, Math.random());
          const glow = 0.46 + Math.random() * 0.54;
          colors[i * 3] = color.r * glow;
          colors[i * 3 + 1] = color.g * glow;
          colors[i * 3 + 2] = color.b * glow;
        }

        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
        geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));
        const material = new THREE.PointsMaterial({
          size,
          vertexColors: true,
          transparent: true,
          opacity: 0.82,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
        });
        return new THREE.Points(geometry, material);
      };

      const stars = makePoints(isMobile ? 260 : 2400, 88, 0x8bd7ff, 0xffffff, isMobile ? 0.05 : 0.04);
      root.add(stars);

      const galaxyCount = isMobile ? 0 : 2200;
      const galaxyPositions = new Float32Array(galaxyCount * 3);
      const galaxyColors = new Float32Array(galaxyCount * 3);
      const galaxyColorA = new THREE.Color(0x174d78);
      const galaxyColorB = new THREE.Color(0xa4e9ff);
      const galaxyColor = new THREE.Color();

      for (let i = 0; i < galaxyCount; i += 1) {
        const arm = i % 3;
        const r = 3 + Math.random() * 32;
        const angle = r * 0.24 + arm * ((Math.PI * 2) / 3) + THREE.MathUtils.randFloatSpread(0.55);
        galaxyPositions[i * 3] = Math.cos(angle) * r * 1.35;
        galaxyPositions[i * 3 + 1] = 5.2 + Math.sin(angle) * r * 0.18 + THREE.MathUtils.randFloatSpread(1.4);
        galaxyPositions[i * 3 + 2] = -42 - Math.random() * 22 - r * 0.14;
        galaxyColor.copy(galaxyColorA).lerp(galaxyColorB, Math.random() * 0.72);
        galaxyColors[i * 3] = galaxyColor.r;
        galaxyColors[i * 3 + 1] = galaxyColor.g;
        galaxyColors[i * 3 + 2] = galaxyColor.b;
      }

      const galaxyGeometry = new THREE.BufferGeometry();
      galaxyGeometry.setAttribute("position", new THREE.BufferAttribute(galaxyPositions, 3));
      galaxyGeometry.setAttribute("color", new THREE.BufferAttribute(galaxyColors, 3));
      const galaxy = new THREE.Points(
        galaxyGeometry,
        new THREE.PointsMaterial({
          size: isMobile ? 0.075 : 0.06,
          vertexColors: true,
          transparent: true,
          opacity: 0.34,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
        })
      );
      root.add(galaxy);

      const makeStarTexture = () => {
        const size = 128;
        const textureCanvas = document.createElement("canvas");
        textureCanvas.width = size;
        textureCanvas.height = size;
        const ctx = textureCanvas.getContext("2d");
        const gradient = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
        gradient.addColorStop(0, "rgba(255,255,255,1)");
        gradient.addColorStop(0.16, "rgba(255,255,255,0.9)");
        gradient.addColorStop(0.42, "rgba(120,210,255,0.35)");
        gradient.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, size, size);
        return new THREE.CanvasTexture(textureCanvas);
      };

      const starTexture = makeStarTexture();
      const makeFlareTexture = () => {
        const size = 256;
        const textureCanvas = document.createElement("canvas");
        textureCanvas.width = size;
        textureCanvas.height = size;
        const ctx = textureCanvas.getContext("2d");
        const center = size / 2;
        const radial = ctx.createRadialGradient(center, center, 0, center, center, center);
        radial.addColorStop(0, "rgba(255,255,255,1)");
        radial.addColorStop(0.025, "rgba(255,255,255,0.98)");
        radial.addColorStop(0.11, "rgba(255,255,255,0.48)");
        radial.addColorStop(0.34, "rgba(255,255,255,0.11)");
        radial.addColorStop(1, "rgba(255,255,255,0)");
        ctx.fillStyle = radial;
        ctx.fillRect(0, 0, size, size);

        ctx.save();
        ctx.translate(center, center);
        ctx.globalCompositeOperation = "lighter";
        [
          { width: size * 0.94, height: 2.2, alpha: 0.52 },
          { width: 2.2, height: size * 0.94, alpha: 0.52 },
          { width: size * 0.6, height: 1.2, alpha: 0.22, rotation: Math.PI / 4 },
          { width: size * 0.6, height: 1.2, alpha: 0.22, rotation: -Math.PI / 4 },
        ].forEach((ray) => {
          ctx.save();
          ctx.rotate(ray.rotation || 0);
          const rayGradient = ctx.createLinearGradient(-ray.width / 2, 0, ray.width / 2, 0);
          rayGradient.addColorStop(0, "rgba(255,255,255,0)");
          rayGradient.addColorStop(0.46, `rgba(255,255,255,${ray.alpha * 0.14})`);
          rayGradient.addColorStop(0.5, `rgba(255,255,255,${ray.alpha})`);
          rayGradient.addColorStop(0.54, `rgba(255,255,255,${ray.alpha * 0.14})`);
          rayGradient.addColorStop(1, "rgba(255,255,255,0)");
          ctx.fillStyle = rayGradient;
          ctx.fillRect(-ray.width / 2, -ray.height / 2, ray.width, ray.height);
          ctx.restore();
        });
        ctx.restore();

        const texture = new THREE.CanvasTexture(textureCanvas);
        texture.colorSpace = THREE.SRGBColorSpace;
        return texture;
      };
      const flareTexture = makeFlareTexture();
      const makeTrailTexture = () => {
        const width = 384;
        const height = 96;
        const textureCanvas = document.createElement("canvas");
        textureCanvas.width = width;
        textureCanvas.height = height;
        const ctx = textureCanvas.getContext("2d");
        const pixels = ctx.createImageData(width, height);
        for (let y = 0; y < height; y += 1) {
          const vertical = Math.exp(-Math.pow((y / (height - 1) - 0.5) * 3.8, 2));
          for (let x = 0; x < width; x += 1) {
            const progress = x / (width - 1);
            const head = Math.pow(progress, 1.7);
            const index = (y * width + x) * 4;
            pixels.data[index] = 255;
            pixels.data[index + 1] = 255;
            pixels.data[index + 2] = 255;
            pixels.data[index + 3] = Math.round(255 * vertical * head);
          }
        }
        ctx.putImageData(pixels, 0, 0);

        const texture = new THREE.CanvasTexture(textureCanvas);
        texture.colorSpace = THREE.SRGBColorSpace;
        texture.wrapS = THREE.ClampToEdgeWrapping;
        texture.wrapT = THREE.ClampToEdgeWrapping;
        return texture;
      };
      const trailTexture = makeTrailTexture();

      const textureLoader = new THREE.TextureLoader();
      const loadStellarTexture = (source) => textureLoader.load(source, (texture) => {
        texture.colorSpace = THREE.SRGBColorSpace;
        texture.minFilter = THREE.LinearMipmapLinearFilter;
        texture.magFilter = THREE.LinearFilter;
        texture.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
      });
      const stellarTextureSize = isMobile ? 512 : 1024;

      const stellarTextures = staticTrinaryArtwork
        ? [starTexture, starTexture, starTexture]
        : [
            loadStellarTexture(`assets/stars/star-gold-${stellarTextureSize}-alpha.webp?v=20260713c`),
            loadStellarTexture(`assets/stars/star-blue-${stellarTextureSize}-alpha.webp?v=20260713c`),
            loadStellarTexture(`assets/stars/star-red-${stellarTextureSize}-alpha.webp?v=20260713c`),
          ];

      const desktopTrinarySpecs = [
        { color: 0xffc66f, flare: 0xfff4d2, radius: 0.5, nearSize: 3.08, texture: stellarTextures[0] },
        { color: 0x62bfff, flare: 0xe8f8ff, radius: 0.43, nearSize: 2.82, texture: stellarTextures[1] },
        { color: 0xff5138, flare: 0xffc09c, radius: 0.38, nearSize: 3.28, texture: stellarTextures[2] },
      ];

      const bodies = isMobile
        ? [
            { mass: 1.16, color: 0xffc66f, flare: 0xfff4d2, radius: 0.5, nearSize: 1.38, texture: stellarTextures[0], pos: new THREE.Vector3(-1.35, 0.45, 0), vel: new THREE.Vector3(0.2, -0.58, 0) },
            { mass: 0.92, color: 0x62bfff, flare: 0xe8f8ff, radius: 0.43, nearSize: 1.22, texture: stellarTextures[1], pos: new THREE.Vector3(1.28, -0.32, 0), vel: new THREE.Vector3(-0.31, 0.47, 0) },
            { mass: 0.74, color: 0xff5138, flare: 0xffc09c, radius: 0.38, nearSize: 1.46, texture: stellarTextures[2], pos: new THREE.Vector3(0.08, 1.22, 0), vel: new THREE.Vector3(0.64, 0.02, 0) },
          ]
        : desktopTrinarySpecs.map((spec) => ({
            ...spec,
            mass: 1,
            pos: new THREE.Vector3(),
            vel: new THREE.Vector3(),
          }));

      const normalizeBarycentricSystem = () => {
        const center = new THREE.Vector3();
        const momentum = new THREE.Vector3();
        let totalMass = 0;
        bodies.forEach((body) => {
          center.addScaledVector(body.pos, body.mass);
          momentum.addScaledVector(body.vel, body.mass);
          totalMass += body.mass;
        });
        center.divideScalar(totalMass);
        momentum.divideScalar(totalMass);
        bodies.forEach((body) => {
          body.pos.sub(center);
          body.vel.sub(momentum);
        });
      };
      if (isMobile) normalizeBarycentricSystem();

      const lorenzParams = { sigma: 10, rho: 28, beta: 8 / 3 };
      const lorenzDerivative = (state) => new THREE.Vector3(
        lorenzParams.sigma * (state.y - state.x),
        state.x * (lorenzParams.rho - state.z) - state.y,
        state.x * state.y - lorenzParams.beta * state.z
      );
      const stepLorenzRK4 = (state, dt) => {
        const k1 = lorenzDerivative(state);
        const k2 = lorenzDerivative(state.clone().addScaledVector(k1, dt * 0.5));
        const k3 = lorenzDerivative(state.clone().addScaledVector(k2, dt * 0.5));
        const k4 = lorenzDerivative(state.clone().addScaledVector(k3, dt));
        state.addScaledVector(k1, dt / 6);
        state.addScaledVector(k2, dt / 3);
        state.addScaledVector(k3, dt / 3);
        state.addScaledVector(k4, dt / 6);
      };
      const lorenzPath = [];
      const lorenzPhaseOffsets = [0, 1180, 2360];
      let lorenzCursor = 0;
      if (!isMobile) {
        const state = new THREE.Vector3(0.15, 1.05, 1.2);
        for (let i = 0; i < 900; i += 1) stepLorenzRK4(state, 0.006);
        for (let i = 0; i < 4200; i += 1) {
          stepLorenzRK4(state, 0.006);
          lorenzPath.push(state.clone());
        }
      }
      const sampleLorenzPath = (cursor) => {
        const length = lorenzPath.length;
        const wrapped = ((cursor % length) + length) % length;
        const base = Math.floor(wrapped);
        const next = (base + 1) % length;
        const mix = wrapped - base;
        return new THREE.Vector3().lerpVectors(lorenzPath[base], lorenzPath[next], mix);
      };
      const lorenzStateToPosition = (state, index) => {
        const wingBias = (index - 1) * 0.08;
        return new THREE.Vector3(
          state.x / 16 + wingBias,
          (state.z - 25) / 19,
          state.y / 22
        );
      };
      const applyLorenzPosition = (body, cursor, index) => {
        body.pos.copy(lorenzStateToPosition(sampleLorenzPath(cursor), index));
      };
      if (!isMobile) {
        bodies.forEach((body, index) => {
          applyLorenzPosition(body, lorenzCursor + lorenzPhaseOffsets[index], index);
        });
      }

      const trinary = new THREE.Group();
      trinary.renderOrder = 1;
      trinary.visible = !staticTrinaryArtwork;
      root.add(trinary);
      const trailLength = isMobile ? 36 : 72;
      const gravity = isMobile ? 1.1 : 1;
      const softening = isMobile ? 0.34 : 0.32;
      const bodyViews = bodies.map((body) => {
        const surface = new THREE.Sprite(
          new THREE.SpriteMaterial({
            map: body.texture,
            color: 0xffffff,
            transparent: true,
            opacity: 0.92,
            depthTest: true,
            depthWrite: false,
            blending: THREE.NormalBlending,
            toneMapped: false,
          })
        );
        surface.renderOrder = 3;
        trinary.add(surface);

        const surfaceBloom = new THREE.Sprite(
          new THREE.SpriteMaterial({
            map: body.texture,
            color: 0xffffff,
            transparent: true,
            opacity: isMobile ? 0.12 : 0.26,
            depthTest: true,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
            toneMapped: false,
          })
        );
        surfaceBloom.renderOrder = 4;
        trinary.add(surfaceBloom);

        const corona = new THREE.Sprite(
          new THREE.SpriteMaterial({
            map: starTexture,
            color: body.color,
            transparent: true,
            opacity: isMobile ? 0.36 : 0.46,
            depthTest: true,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
            toneMapped: false,
          })
        );
        corona.renderOrder = 2;
        trinary.add(corona);

        const core = new THREE.Sprite(
          new THREE.SpriteMaterial({
            map: starTexture,
            color: body.flare,
            transparent: true,
            opacity: 0.9,
            depthTest: true,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
            toneMapped: false,
          })
        );
        core.renderOrder = 5;
        trinary.add(core);

        const flare = new THREE.Sprite(
          new THREE.SpriteMaterial({
            map: flareTexture,
            color: body.flare,
            transparent: true,
            opacity: 0.82,
            depthTest: true,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
            toneMapped: false,
          })
        );
        flare.renderOrder = 6;
        trinary.add(flare);

        const light = isMobile ? null : new THREE.PointLight(body.color, 0.72, 42);
        if (light) trinary.add(light);

        const trailCenters = new Float32Array(trailLength * 3);
        const trailPositions = new Float32Array(trailLength * 2 * 3);
        const trailUvs = new Float32Array(trailLength * 2 * 2);
        const trailIndices = new Uint16Array((trailLength - 1) * 6);
        for (let i = 0; i < trailLength; i += 1) {
          const t = i / Math.max(trailLength - 1, 1);
          const uvOffset = i * 4;
          trailUvs[uvOffset] = t;
          trailUvs[uvOffset + 1] = 0;
          trailUvs[uvOffset + 2] = t;
          trailUvs[uvOffset + 3] = 1;
          if (i < trailLength - 1) {
            const vertex = i * 2;
            const indexOffset = i * 6;
            trailIndices[indexOffset] = vertex;
            trailIndices[indexOffset + 1] = vertex + 2;
            trailIndices[indexOffset + 2] = vertex + 1;
            trailIndices[indexOffset + 3] = vertex + 2;
            trailIndices[indexOffset + 4] = vertex + 3;
            trailIndices[indexOffset + 5] = vertex + 1;
          }
        }
        const trailGeometry = new THREE.BufferGeometry();
        trailGeometry.setAttribute("position", new THREE.BufferAttribute(trailPositions, 3));
        trailGeometry.setAttribute("uv", new THREE.BufferAttribute(trailUvs, 2));
        trailGeometry.setIndex(new THREE.BufferAttribute(trailIndices, 1));
        const trail = new THREE.Mesh(
          trailGeometry,
          new THREE.MeshBasicMaterial({
            map: trailTexture,
            color: body.color,
            transparent: true,
            opacity: isMobile ? 0.16 : 0.38,
            depthTest: true,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
            side: THREE.DoubleSide,
            toneMapped: false,
          })
        );
        trail.renderOrder = 1;
        trinary.add(trail);

        const meteor = new THREE.Sprite(
          new THREE.SpriteMaterial({
            map: trailTexture,
            color: body.flare,
            transparent: true,
            opacity: 0,
            depthTest: true,
            depthWrite: false,
            blending: THREE.NormalBlending,
            toneMapped: false,
          })
        );
        meteor.renderOrder = 7;
        trinary.add(meteor);

        return {
          surface,
          surfaceBloom,
          corona,
          core,
          flare,
          light,
          trail,
          meteor,
          trailCenters,
          trailPositions,
          trailGeometry,
          previousVisual: new THREE.Vector3(),
          velocity: new THREE.Vector3(1, 0, 0),
        };
      });

      const trinaryOffsetX = isMobile ? 3.65 : (staticReference ? 1.8 : 0);
      const trinaryOffsetY = isMobile ? 5.9 : (staticReference ? 3.7 : 3.25);
      const trinaryAxisX = new THREE.Vector3(1, 0, 0);
      const trinaryAxisY = new THREE.Vector3(0, 1, 0);
      const trinaryAxisZ = new THREE.Vector3(0, 0, 1);
      const trinaryPrecessionAxis = new THREE.Vector3(0.34, 0.93, 0.16).normalize();
      let trinaryElapsed = 0;
      const getDisplayCoordsFromPosition = (position) => {
        const projected = position.clone();
        if (!isMobile) {
          projected.applyAxisAngle(trinaryAxisY, 0.68);
          projected.applyAxisAngle(trinaryAxisX, -0.48);
          projected.applyAxisAngle(trinaryAxisZ, 0.16);
          projected.applyAxisAngle(trinaryPrecessionAxis, trinaryElapsed * 0.018);
        }
        let x = projected.x;
        let y = projected.y;
        const z = projected.z;

        if (!isMobile) {
          const radius = Math.hypot(x, y);
          const displayLimit = 2.25;
          if (radius > displayLimit) {
            const mappedRadius = displayLimit + Math.atan((radius - displayLimit) * 0.82) * 0.62;
            const scale = mappedRadius / radius;
            x *= scale;
            y *= scale;
          }
        }

        return {
          x,
          y,
          z,
          depth: z,
        };
      };
      const getDisplayCoords = (body) => getDisplayCoordsFromPosition(body.pos);
      const mapDisplayCoords = (coords) => new THREE.Vector3(
        coords.x * (isMobile ? 1.75 : 14.2 * Math.min(window.innerWidth / 1440, 1.5)) + trinaryOffsetX,
        coords.y * (isMobile ? 1.15 : 8.6 * Math.min(window.innerHeight / 900, 1.25)) + trinaryOffsetY,
        (isMobile ? -31 : (staticReference ? -43 : -72)) + coords.depth * (isMobile ? 1.2 : (staticReference ? 12.8 : 13.5))
      );
      const mapBodyPosition = (body) => mapDisplayCoords(getDisplayCoords(body));
      const updateTrailRibbon = (view, width) => {
        const centers = view.trailCenters;
        const positions = view.trailPositions;
        for (let i = 0; i < trailLength; i += 1) {
          const previous = Math.max(0, i - 1) * 3;
          const next = Math.min(trailLength - 1, i + 1) * 3;
          const dx = centers[next] - centers[previous];
          const dy = centers[next + 1] - centers[previous + 1];
          const inverseLength = 1 / Math.max(Math.hypot(dx, dy), 0.0001);
          const nx = -dy * inverseLength;
          const ny = dx * inverseLength;
          const taper = 0.12 + Math.pow(i / Math.max(trailLength - 1, 1), 0.72) * 0.88;
          const halfWidth = width * taper;
          const centerOffset = i * 3;
          const vertexOffset = i * 6;
          positions[vertexOffset] = centers[centerOffset] + nx * halfWidth;
          positions[vertexOffset + 1] = centers[centerOffset + 1] + ny * halfWidth;
          positions[vertexOffset + 2] = centers[centerOffset + 2];
          positions[vertexOffset + 3] = centers[centerOffset] - nx * halfWidth;
          positions[vertexOffset + 4] = centers[centerOffset + 1] - ny * halfWidth;
          positions[vertexOffset + 5] = centers[centerOffset + 2];
        }
        view.trailGeometry.attributes.position.needsUpdate = true;
      };
      const fillLorenzTrail = (view, index, sampleStride = 1.25) => {
        const head = lorenzCursor + lorenzPhaseOffsets[index];
        for (let i = 0; i < trailLength; i += 1) {
          const trailCursor = head - (trailLength - 1 - i) * sampleStride;
          const position = lorenzStateToPosition(sampleLorenzPath(trailCursor), index);
          const visual = mapDisplayCoords(getDisplayCoordsFromPosition(position));
          view.trailCenters[i * 3] = visual.x;
          view.trailCenters[i * 3 + 1] = visual.y;
          view.trailCenters[i * 3 + 2] = visual.z;
        }
      };

      const updateTrinary = (delta) => {
        if (staticTrinaryArtwork) return;
        if (!isMobile && !prefersReduced) trinaryElapsed += Math.min(delta, 0.035);
        const updateMobileGravity = () => {
          const computeAccelerations = () => {
          const accelerations = bodies.map(() => new THREE.Vector3());
          for (let i = 0; i < bodies.length; i += 1) {
            for (let j = i + 1; j < bodies.length; j += 1) {
              const direction = new THREE.Vector3().subVectors(bodies[j].pos, bodies[i].pos);
              const distanceSq = direction.lengthSq() + softening * softening;
              const invDistance = 1 / Math.sqrt(distanceSq);
              const forceScale = gravity / distanceSq;
              direction.multiplyScalar(invDistance);
              accelerations[i].addScaledVector(direction, forceScale * bodies[j].mass);
              accelerations[j].addScaledVector(direction, -forceScale * bodies[i].mass);
            }
          }
          return accelerations;
          };

          const recenterSystem = () => {
          const center = new THREE.Vector3();
          const velocityCenter = new THREE.Vector3();
          let totalMass = 0;
          bodies.forEach((body) => {
            center.addScaledVector(body.pos, body.mass);
            velocityCenter.addScaledVector(body.vel, body.mass);
            totalMass += body.mass;
          });
          center.divideScalar(totalMass);
          velocityCenter.divideScalar(totalMass);
          bodies.forEach((body) => {
            body.pos.sub(center);
            body.vel.sub(velocityCenter);
          });
          };

          const substeps = prefersReduced ? 1 : 2;
          const totalDt = Math.min(delta, 0.028) * 0.3;
          const dt = totalDt / substeps;

          for (let step = 0; step < substeps; step += 1) {
            let accelerations = computeAccelerations();
            for (let i = 0; i < bodies.length; i += 1) {
              bodies[i].vel.addScaledVector(accelerations[i], dt * 0.5);
              bodies[i].pos.addScaledVector(bodies[i].vel, dt);
            }
            recenterSystem();

            accelerations = computeAccelerations();
            for (let i = 0; i < bodies.length; i += 1) {
              bodies[i].vel.addScaledVector(accelerations[i], dt * 0.5);
            }
            recenterSystem();

            const maxRadius = Math.max(...bodies.map((body) => body.pos.length()));
            if (maxRadius > 2.8) {
              bodies.forEach((body) => {
                body.pos.multiplyScalar(0.72);
                body.vel.multiplyScalar(0.82);
              });
            }
          }
        };

        if (isMobile) {
          updateMobileGravity();
        } else {
          const speed = prefersReduced ? 2.8 : 8.8;
          lorenzCursor = (lorenzCursor + Math.min(delta, 0.035) * speed) % lorenzPath.length;
          bodies.forEach((body, index) => {
            applyLorenzPosition(body, lorenzCursor + lorenzPhaseOffsets[index], index);
          });
        }

        bodies.forEach((body, index) => {
          const view = bodyViews[index];
          const displayCoords = getDisplayCoords(body);
          const visual = mapDisplayCoords(displayCoords);
          const visualDepth = displayCoords.depth;
          const depth01 = THREE.MathUtils.clamp((visualDepth + 0.6) / 1.12, 0, 1);
          const nearFactor = depth01 * depth01 * (3 - 2 * depth01);
          const farFactor = 1 - nearFactor;
          const perspectiveScale = isMobile
            ? 1
            : THREE.MathUtils.lerp(0.34, 3.72, Math.pow(nearFactor, 1.58));
          const pulse = 1 + Math.sin(clock.elapsedTime * (1.15 + index * 0.17) + index * 2.1) * (0.012 + nearFactor * 0.028);
          const surfaceScale = body.nearSize * perspectiveScale * pulse;

          view.surface.position.copy(visual);
          view.surface.scale.setScalar(surfaceScale);
          view.surface.material.rotation += delta * (0.035 + index * 0.014);
          view.surface.material.opacity = isMobile
            ? 0.9
            : THREE.MathUtils.clamp(0.22 + nearFactor * 1.6, 0.22, 1);

          view.surfaceBloom.position.copy(visual);
          view.surfaceBloom.scale.setScalar(surfaceScale * 1.018);
          view.surfaceBloom.material.rotation = view.surface.material.rotation;
          view.surfaceBloom.material.opacity = isMobile
            ? 0.16
            : THREE.MathUtils.clamp(0.14 + nearFactor * 0.5, 0.14, 0.64);

          view.corona.position.copy(visual);
          view.corona.scale.setScalar(surfaceScale * (1.42 + nearFactor * 0.32 + farFactor * 0.34));
          view.corona.material.opacity = isMobile
            ? 0.42
            : THREE.MathUtils.clamp(0.24 + nearFactor * 0.58 + farFactor * 0.08, 0.26, 0.82);

          view.core.position.copy(visual);
          view.core.scale.setScalar(THREE.MathUtils.lerp(0.94, body.nearSize * 0.24, nearFactor));
          view.core.material.opacity = THREE.MathUtils.clamp(0.62 + farFactor * 0.38, 0.64, 1);

          view.flare.position.copy(visual);
          const farFlareScale = isMobile ? 2.2 : 3.9;
          view.flare.scale.setScalar(THREE.MathUtils.lerp(farFlareScale, surfaceScale * 1.3, nearFactor));
          view.flare.material.rotation = -clock.elapsedTime * (0.025 + index * 0.008) + index * 0.72;
          view.flare.material.opacity = isMobile
            ? 0.42
            : THREE.MathUtils.clamp(0.34 + farFactor * 0.62 + nearFactor * 0.14, 0.36, 0.98);

          if (view.light) view.light.position.copy(visual);
          if (view.light) view.light.intensity = 0.35 + nearFactor * 1.05;

          let instantVelocity = null;
          if (!isMobile) {
            const tangentCursor = lorenzCursor + lorenzPhaseOffsets[index] - 1.4;
            const tangentPosition = lorenzStateToPosition(sampleLorenzPath(tangentCursor), index);
            const tangentVisual = mapDisplayCoords(getDisplayCoordsFromPosition(tangentPosition));
            instantVelocity = new THREE.Vector3().subVectors(visual, tangentVisual);
          } else if (!view.hasPrevious) {
            instantVelocity = new THREE.Vector3(1, 0, 0);
          } else {
            instantVelocity = new THREE.Vector3().subVectors(visual, view.previousVisual);
          }
          if (instantVelocity.lengthSq() > 0.000001) view.velocity.lerp(instantVelocity, isMobile ? 0.24 : 0.62);
          view.previousVisual.copy(visual);
          view.hasPrevious = true;
          const direction = view.velocity.clone();
          direction.z = 0;
          if (direction.lengthSq() < 0.000001) direction.set(1, 0, 0);
          direction.normalize();
          const meteorLength = (isMobile ? 2.4 : 3.4) + farFactor * (isMobile ? 4.2 : 16.8);
          const meteorWidth = (isMobile ? 0.16 : 0.2) + farFactor * (isMobile ? 0.22 : 0.72);
          view.meteor.position.copy(visual).addScaledVector(direction, -meteorLength * 0.505);
          view.meteor.scale.set(meteorLength, meteorWidth, 1);
          view.meteor.material.rotation = Math.atan2(direction.y, direction.x);
          view.meteor.material.opacity = Math.pow(farFactor, 1.55) * (isMobile ? 0.48 : 1);

          view.trail.material.opacity = isMobile
            ? 0.14 + farFactor * 0.22
            : THREE.MathUtils.clamp(0.045 + farFactor * 0.82 + nearFactor * 0.025, 0.05, 0.88);
          if (isMobile) {
            view.trailCenters.copyWithin(0, 3);
            view.trailCenters[view.trailCenters.length - 3] = visual.x;
            view.trailCenters[view.trailCenters.length - 2] = visual.y;
            view.trailCenters[view.trailCenters.length - 1] = visual.z;
          } else {
            fillLorenzTrail(view, index, 0.62 + farFactor * 1.42);
          }
          updateTrailRibbon(view, (isMobile ? 0.038 : 0.05) + farFactor * (isMobile ? 0.07 : 0.29));
        });
      };

      bodies.forEach((body, index) => {
        const visual = mapBodyPosition(body);
        const view = bodyViews[index];
        if (isMobile) {
          for (let i = 0; i < trailLength; i += 1) {
            view.trailCenters[i * 3] = visual.x;
            view.trailCenters[i * 3 + 1] = visual.y;
            view.trailCenters[i * 3 + 2] = visual.z;
          }
        } else {
          fillLorenzTrail(view, index);
        }
        updateTrailRibbon(view, isMobile ? 0.04 : 0.07);
      });

      let horizon = null;
      let atmosphereShell = null;
      const horizonBands = [];
      let horizonGlow = null;
      if (!isMobile && !staticReference) {
        const makeEarthTexture = () => {
          const width = 4096;
          const height = 2048;
          const textureCanvas = document.createElement("canvas");
          textureCanvas.width = width;
          textureCanvas.height = height;
          const ctx = textureCanvas.getContext("2d");
          let seed = 118271;
          const random = () => {
            seed = (seed * 16807) % 2147483647;
            return (seed - 1) / 2147483646;
          };
          const oceanGradient = ctx.createLinearGradient(0, 0, 0, height);
          oceanGradient.addColorStop(0, "#d5e9fa");
          oceanGradient.addColorStop(0.18, "#7aa9d9");
          oceanGradient.addColorStop(0.5, "#255da7");
          oceanGradient.addColorStop(0.82, "#102e72");
          oceanGradient.addColorStop(1, "#dcecf7");
          ctx.fillStyle = oceanGradient;
          ctx.fillRect(0, 0, width, height);

          ctx.save();
          ctx.globalCompositeOperation = "overlay";
          for (let i = 0; i < 260; i += 1) {
            const y = height * (0.1 + random() * 0.78);
            ctx.beginPath();
            ctx.globalAlpha = 0.05 + random() * 0.11;
            ctx.strokeStyle = random() > 0.5 ? "#d9f1ff" : "#091d52";
            ctx.lineWidth = 0.8 + random() * 1.8;
            for (let x = -160; x <= width + 160; x += 48) {
              const wave = Math.sin(x * 0.004 + i * 0.7) * 28 + Math.sin(x * 0.017 + i) * 9;
              if (x === -160) ctx.moveTo(x, y + wave);
              else ctx.lineTo(x, y + wave);
            }
            ctx.stroke();
          }
          ctx.restore();

          const drawLand = (points, fill, alpha = 0.78, stroke = "#e8d5b6") => {
            ctx.save();
            ctx.globalAlpha = alpha;
            ctx.fillStyle = fill;
            ctx.beginPath();
            points.forEach(([x, y], index) => {
              const px = x * width;
              const py = y * height;
              if (index === 0) ctx.moveTo(px, py);
              else {
                const jitter = Math.sin((x + y) * 42) * 10;
                ctx.lineTo(px, py + jitter);
              }
            });
            ctx.closePath();
            ctx.fill();
            ctx.globalAlpha = Math.min(0.7, alpha + 0.08);
            ctx.strokeStyle = stroke;
            ctx.lineWidth = 5.5;
            ctx.stroke();

            ctx.globalAlpha = 0.22;
            ctx.strokeStyle = "#ffffff";
            ctx.lineWidth = 1.4;
            for (let i = 0; i < 18; i += 1) {
              const y = height * (0.18 + random() * 0.64);
              ctx.beginPath();
              for (let x = 0; x <= width; x += 74) {
                const ridge = Math.sin(x * 0.013 + i * 2.2) * 12 + Math.sin(x * 0.041 + i) * 4;
                if (x === 0) ctx.moveTo(x, y + ridge);
                else ctx.lineTo(x, y + ridge);
              }
              ctx.stroke();
            }
            ctx.restore();
          };

          drawLand([[0.0,0.48],[0.08,0.36],[0.19,0.31],[0.31,0.37],[0.37,0.49],[0.3,0.63],[0.16,0.72],[0.03,0.66]], "#aa9872", 0.8);
          drawLand([[0.3,0.53],[0.42,0.42],[0.58,0.45],[0.7,0.58],[0.61,0.72],[0.43,0.72],[0.34,0.64]], "#63845f", 0.68, "#cbdbc1");
          drawLand([[0.65,0.24],[0.8,0.1],[0.98,0.13],[1,0.28],[0.93,0.46],[0.77,0.52],[0.66,0.42]], "#e9f4f7", 0.92, "#ffffff");
          drawLand([[0.75,0.64],[0.88,0.59],[1,0.66],[1,0.81],[0.85,0.86],[0.74,0.77]], "#bed0ba", 0.56, "#edf4ee");
          drawLand([[0.08,0.12],[0.21,0.09],[0.36,0.14],[0.45,0.23],[0.35,0.28],[0.18,0.25]], "#f2f6f7", 0.82, "#ffffff");

          ctx.save();
          ctx.globalCompositeOperation = "screen";
          for (let i = 0; i < 220; i += 1) {
            const x = random() * width;
            const y = height * (0.16 + random() * 0.68);
            const r = 18 + random() * 76;
            const g = ctx.createRadialGradient(x, y, 0, x, y, r);
            g.addColorStop(0, "rgba(255,255,255,0.2)");
            g.addColorStop(1, "rgba(255,255,255,0)");
            ctx.fillStyle = g;
            ctx.beginPath();
            ctx.arc(x, y, r, 0, Math.PI * 2);
            ctx.fill();
          }
          ctx.restore();

          ctx.save();
          ctx.globalCompositeOperation = "screen";
          for (let i = 0; i < 170; i += 1) {
            const x = random() * width;
            const y = height * (0.18 + random() * 0.58);
            const rx = 150 + random() * 440;
            const ry = 8 + random() * 24;
            const rotation = -0.25 + random() * 0.5;
            ctx.globalAlpha = 0.055 + random() * 0.1;
            ctx.fillStyle = "#ffffff";
            ctx.translate(x, y);
            ctx.rotate(rotation);
            ctx.beginPath();
            ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
            ctx.fill();
            ctx.setTransform(1, 0, 0, 1, 0, 0);
          }
          ctx.restore();

          ctx.save();
          ctx.globalAlpha = 0.3;
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(0, 0, width, height * 0.075);
          ctx.fillRect(0, height * 0.895, width, height * 0.105);
          ctx.restore();

          const texture = new THREE.CanvasTexture(textureCanvas);
          texture.colorSpace = THREE.SRGBColorSpace;
          texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
          return texture;
        };

        const makeCloudTexture = () => {
          const width = 2048;
          const height = 1024;
          const textureCanvas = document.createElement("canvas");
          textureCanvas.width = width;
          textureCanvas.height = height;
          const ctx = textureCanvas.getContext("2d");
          let seed = 97;
          const random = () => {
            seed = (seed * 48271) % 2147483647;
            return seed / 2147483647;
          };
          ctx.clearRect(0, 0, width, height);
          ctx.globalCompositeOperation = "screen";
          for (let i = 0; i < 150; i += 1) {
            const x = random() * width;
            const y = height * (0.12 + random() * 0.74);
            const rx = 28 + random() * 120;
            const ry = 3 + random() * 15;
            ctx.globalAlpha = 0.055 + random() * 0.09;
            ctx.fillStyle = "#ffffff";
            ctx.translate(x, y);
            ctx.rotate(-0.38 + random() * 0.76);
            ctx.beginPath();
            ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
            ctx.fill();
            ctx.setTransform(1, 0, 0, 1, 0, 0);
          }
          const texture = new THREE.CanvasTexture(textureCanvas);
          texture.colorSpace = THREE.SRGBColorSpace;
          texture.anisotropy = 8;
          return texture;
        };

        const earthGroup = new THREE.Group();
        earthGroup.position.set(0, -43.2, -50);
        earthGroup.rotation.set(-0.64, -1.18, 0.01);
        earthGroup.renderOrder = 10;
        root.add(earthGroup);

        const earthRadius = 42;
        const earthSurface = new THREE.Mesh(
          new THREE.SphereGeometry(earthRadius, 128, 64),
          new THREE.MeshBasicMaterial({
            map: makeEarthTexture(),
            color: 0xf2f7ff,
          })
        );
        earthSurface.renderOrder = 10;
        earthGroup.add(earthSurface);
        const generatedPlanetTextureLoader = new THREE.TextureLoader();
        const applyPlanetTexture = (texture) => {
          texture.colorSpace = THREE.SRGBColorSpace;
          texture.wrapS = THREE.RepeatWrapping;
          texture.wrapT = THREE.ClampToEdgeWrapping;
          texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
          texture.generateMipmaps = true;
          texture.minFilter = THREE.LinearMipmapLinearFilter;
          texture.magFilter = THREE.LinearFilter;
          earthSurface.material.map = texture;
          earthSurface.material.color.set(0xf7fbff);
          earthSurface.material.needsUpdate = true;
        };
        const maxTextureSize = renderer.capabilities.maxTextureSize || 4096;
        const planetTextureSources = [
          ...(maxTextureSize >= 8192 ? ["assets/duskrain-planet-generated-v3-8192.webp"] : []),
          "assets/duskrain-planet-generated-v3-4096.webp",
          "assets/duskrain-planet-generated-v3-4096.jpg",
          "assets/duskrain-planet-generated-v2-4096.jpg",
        ];
        const loadPlanetTexture = (index = 0) => {
          generatedPlanetTextureLoader.load(
            planetTextureSources[index],
            applyPlanetTexture,
            undefined,
            () => {
              if (index + 1 < planetTextureSources.length) loadPlanetTexture(index + 1);
            }
          );
        };
        loadPlanetTexture();

        const cloudShell = new THREE.Mesh(
          new THREE.SphereGeometry(earthRadius * 1.006, 128, 64),
          new THREE.MeshBasicMaterial({
            map: makeCloudTexture(),
            color: 0xe9f7ff,
            transparent: true,
            opacity: 0.18,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
          })
        );
        cloudShell.renderOrder = 12;
        earthGroup.add(cloudShell);

        atmosphereShell = new THREE.Mesh(
          new THREE.SphereGeometry(earthRadius * 1.026, 128, 64),
          new THREE.ShaderMaterial({
            uniforms: {
              rimColor: { value: new THREE.Color(0x8de8ff) },
              rimOpacity: { value: 0.78 },
            },
            vertexShader: `
              varying vec3 vNormal;
              void main() {
                vNormal = normalize(normalMatrix * normal);
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
              }
            `,
            fragmentShader: `
              uniform vec3 rimColor;
              uniform float rimOpacity;
              varying vec3 vNormal;
              void main() {
                float edge = pow(1.0 - abs(vNormal.z), 2.05);
                float upperBias = smoothstep(-0.45, 0.85, vNormal.y);
                float alpha = edge * (0.42 + upperBias * 0.58) * rimOpacity;
                gl_FragColor = vec4(rimColor, alpha);
              }
            `,
            transparent: true,
            side: THREE.FrontSide,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
          })
        );
        atmosphereShell.renderOrder = 13;
        earthGroup.add(atmosphereShell);

        const horizonGeometry = new THREE.BufferGeometry();
        const horizonPoints = [];
        const horizonSegments = 192;
        for (let i = 0; i <= horizonSegments; i += 1) {
          const a = Math.PI * 0.08 + (i / horizonSegments) * Math.PI * 0.84;
          const x = Math.cos(a) * earthRadius * 1.018;
          const y = Math.sin(a) * earthRadius * 1.018;
          horizonPoints.push(x, y, 0.45);
        }
        horizonGeometry.setAttribute("position", new THREE.Float32BufferAttribute(horizonPoints, 3));
        horizon = new THREE.Line(
          horizonGeometry,
          new THREE.LineBasicMaterial({
            color: 0xd9f7ff,
            transparent: true,
            opacity: 0.96,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
          })
        );
        horizon.rotation.set(0, 0, 0);
        horizon.renderOrder = 14;
        earthGroup.add(horizon);

        const addHorizonGlowArc = (scale, opacity, color, zOffset) => {
          const geometry = new THREE.BufferGeometry();
          const points = [];
          for (let i = 0; i <= horizonSegments; i += 1) {
            const a = Math.PI * 0.055 + (i / horizonSegments) * Math.PI * 0.89;
            points.push(Math.cos(a) * earthRadius * scale, Math.sin(a) * earthRadius * scale, zOffset);
          }
          geometry.setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
          const arc = new THREE.Line(
            geometry,
            new THREE.LineBasicMaterial({
              color,
              transparent: true,
              opacity,
              depthWrite: false,
              blending: THREE.AdditiveBlending,
            })
          );
          arc.renderOrder = 13;
          horizonBands.push(arc);
          earthGroup.add(arc);
        };
        addHorizonGlowArc(1.018, 0.58, 0xb9f2ff, 0.5);
        addHorizonGlowArc(1.026, 0.36, 0x7ee4ff, 0.65);
        addHorizonGlowArc(1.038, 0.22, 0x4fcfff, 0.85);
        addHorizonGlowArc(1.052, 0.12, 0x35a8ff, 1.05);

        const rimCanvas = document.createElement("canvas");
        rimCanvas.width = 2048;
        rimCanvas.height = 512;
        const rimCtx = rimCanvas.getContext("2d");
        rimCtx.clearRect(0, 0, rimCanvas.width, rimCanvas.height);
        rimCtx.globalCompositeOperation = "screen";
        const drawRim = (lineWidth, alpha, color, blur = 0) => {
          rimCtx.save();
          rimCtx.globalAlpha = alpha;
          rimCtx.strokeStyle = color;
          rimCtx.lineWidth = lineWidth;
          rimCtx.shadowColor = color;
          rimCtx.shadowBlur = blur;
          rimCtx.beginPath();
          rimCtx.ellipse(1024, 560, 1010, 295, 0, Math.PI * 1.04, Math.PI * 1.96);
          rimCtx.stroke();
          rimCtx.restore();
        };
        drawRim(72, 0.22, "#36c9ff", 46);
        drawRim(40, 0.3, "#8eeaff", 32);
        drawRim(14, 0.62, "#d9fbff", 18);
        drawRim(4, 0.82, "#ffffff", 6);
        const rimTexture = new THREE.CanvasTexture(rimCanvas);
        rimTexture.colorSpace = THREE.SRGBColorSpace;
        horizonGlow = new THREE.Sprite(
          new THREE.SpriteMaterial({
            map: rimTexture,
            color: 0xffffff,
            transparent: true,
            opacity: 0.82,
            depthTest: false,
            depthWrite: false,
            blending: THREE.AdditiveBlending,
          })
        );
        horizonGlow.position.set(0, -5.25, -30);
        horizonGlow.scale.set(58, 13.5, 1);
        horizonGlow.visible = false;
        horizonGlow.renderOrder = 16;
        root.add(horizonGlow);
      }

      scene.add(new THREE.AmbientLight(0x2b5f92, 1));
      const horizonLight = new THREE.DirectionalLight(0xe5f8ff, 1.9);
      horizonLight.position.set(-9, 12, 7);
      scene.add(horizonLight);

      const rainCount = isMobile ? 0 : 440;
      const rainPositions = new Float32Array(rainCount * 6);
      const rainDrops = [];
      const resetDrop = (drop, first = false) => {
        drop.x = THREE.MathUtils.randFloatSpread(32);
        drop.y = first ? THREE.MathUtils.randFloat(-8, 10) : THREE.MathUtils.randFloat(5, 12);
        drop.z = THREE.MathUtils.randFloat(-2, -26);
        drop.length = THREE.MathUtils.randFloat(0.42, 1.1);
        drop.speed = THREE.MathUtils.randFloat(5.5, 11.5);
        drop.drift = THREE.MathUtils.randFloat(-0.38, -0.12);
      };
      for (let i = 0; i < rainCount; i += 1) {
        const drop = {};
        resetDrop(drop, true);
        rainDrops.push(drop);
      }

      const rainGeometry = new THREE.BufferGeometry();
      rainGeometry.setAttribute("position", new THREE.BufferAttribute(rainPositions, 3));
      const rain = new THREE.LineSegments(
        rainGeometry,
        new THREE.LineBasicMaterial({
          color: 0x91ddff,
          transparent: true,
          opacity: isMobile ? 0.18 : 0.22,
          depthTest: false,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
        })
      );
      scene.add(rain);

      const updateRain = (delta) => {
        rainDrops.forEach((drop, index) => {
          if (!prefersReduced) {
            drop.y -= drop.speed * delta;
            drop.x += drop.drift * delta;
            if (drop.y < -8.6 || drop.x < -18) resetDrop(drop);
          }
          const i = index * 6;
          rainPositions[i] = drop.x;
          rainPositions[i + 1] = drop.y;
          rainPositions[i + 2] = drop.z;
          rainPositions[i + 3] = drop.x - drop.drift * drop.length;
          rainPositions[i + 4] = drop.y + drop.length;
          rainPositions[i + 5] = drop.z - 0.15;
        });
        rainGeometry.attributes.position.needsUpdate = true;
      };

      const pointer = { x: 0, y: 0 };
      const targetPointer = { x: 0, y: 0 };
      window.addEventListener("pointermove", (event) => {
        targetPointer.x = (event.clientX / window.innerWidth - 0.5) * 2;
        targetPointer.y = (event.clientY / window.innerHeight - 0.5) * 2;
      }, { passive: true });

      const clock = new THREE.Clock();
      let running = true;

      document.addEventListener("visibilitychange", () => {
        running = document.visibilityState === "visible";
        if (running) clock.getDelta();
      });

      const render = () => {
        requestAnimationFrame(render);
        if (!running) return;

        const delta = prefersReduced ? 0 : Math.min(clock.getDelta(), 0.033);
        pointer.x += (targetPointer.x - pointer.x) * 0.035;
        pointer.y += (targetPointer.y - pointer.y) * 0.035;

        if (!prefersReduced) {
          stars.rotation.y += delta * 0.006;
          galaxy.rotation.z += delta * 0.012;
          root.rotation.y = pointer.x * 0.025;
          root.rotation.x = -pointer.y * 0.01;
          if (horizon) horizon.material.opacity = 0.9 + Math.sin(clock.elapsedTime * 0.8) * 0.06;
          horizonBands.forEach((band, index) => {
            const baseOpacity = [0.52, 0.32, 0.2, 0.11][index] || 0.12;
            band.material.opacity = baseOpacity + Math.sin(clock.elapsedTime * 0.55 + index * 0.4) * 0.025;
          });
          if (atmosphereShell) atmosphereShell.material.uniforms.rimOpacity.value = 0.72 + Math.sin(clock.elapsedTime * 0.45) * 0.06;
        }

        updateTrinary(delta);
        updateRain(delta || 0.016);

        camera.position.x += (pointer.x * 0.62 - camera.position.x) * 0.035;
        camera.position.y += (0.5 - pointer.y * 0.18 - camera.position.y) * 0.035;
        camera.lookAt(pointer.x * 0.8, -0.85 - pointer.y * 0.22, -19);
        renderer.render(scene, camera);
      };

      const resize = () => {
        camera.aspect = window.innerWidth / window.innerHeight;
        camera.updateProjectionMatrix();
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, window.innerWidth <= 720 ? 1.15 : 1.55));
        renderer.setSize(window.innerWidth, window.innerHeight, false);
      };

      window.addEventListener("resize", resize, { passive: true });
      const warmupSteps = 1;
      for (let i = 0; i < warmupSteps; i += 1) {
        updateTrinary(0.016);
      }
      updateRain(0.016);
      renderer.render(scene, camera);
      render();
    })();
