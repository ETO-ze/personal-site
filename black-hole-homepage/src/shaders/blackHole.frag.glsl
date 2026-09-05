precision highp float;

uniform vec2 uResolution;
uniform vec2 uCenter;
uniform vec2 uPointer;
uniform float uTime;
uniform float uQuality;

varying vec2 vUv;

#define PI 3.141592653589793

float hash12(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}

float hash13(vec3 p3) {
  p3 = fract(p3 * 0.1031);
  p3 += dot(p3, p3.zyx + 31.32);
  return fract((p3.x + p3.y) * p3.z);
}

float noise3(vec3 p) {
  vec3 i = floor(p);
  vec3 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);

  float n000 = hash13(i + vec3(0.0, 0.0, 0.0));
  float n100 = hash13(i + vec3(1.0, 0.0, 0.0));
  float n010 = hash13(i + vec3(0.0, 1.0, 0.0));
  float n110 = hash13(i + vec3(1.0, 1.0, 0.0));
  float n001 = hash13(i + vec3(0.0, 0.0, 1.0));
  float n101 = hash13(i + vec3(1.0, 0.0, 1.0));
  float n011 = hash13(i + vec3(0.0, 1.0, 1.0));
  float n111 = hash13(i + vec3(1.0, 1.0, 1.0));

  float nx00 = mix(n000, n100, f.x);
  float nx10 = mix(n010, n110, f.x);
  float nx01 = mix(n001, n101, f.x);
  float nx11 = mix(n011, n111, f.x);
  return mix(mix(nx00, nx10, f.y), mix(nx01, nx11, f.y), f.z);
}

float fbm(vec3 p) {
  float value = 0.0;
  float amplitude = 0.52;
  for (int i = 0; i < 4; i++) {
    value += noise3(p) * amplitude;
    p = p * 2.03 + vec3(13.7, 9.2, 5.8);
    amplitude *= 0.48;
  }
  return value;
}

vec2 sphereUv(vec3 direction) {
  direction = normalize(direction);
  return vec2(
    atan(direction.z, direction.x) / (2.0 * PI) + 0.5,
    asin(clamp(direction.y, -1.0, 1.0)) / PI + 0.5
  );
}

vec3 starLayer(vec2 uv, vec2 scale, float threshold, float radius) {
  vec2 scaled = uv * scale;
  vec2 cell = floor(scaled);
  vec2 local = fract(scaled);
  float seed = hash12(cell);
  vec2 offset = vec2(hash12(cell + 17.1), hash12(cell + 61.7));
  vec2 point = mix(vec2(0.24), vec2(0.76), offset);
  float core = (1.0 - smoothstep(0.0, radius, length(local - point))) * step(threshold, seed);
  float temperature = hash12(cell + 93.4);
  vec3 warm = vec3(1.0, 0.64, 0.36);
  vec3 cool = vec3(0.47, 0.72, 1.0);
  vec3 color = mix(warm, cool, temperature);
  float flicker = 0.92 + 0.08 * sin(uTime * 0.5 + seed * 19.0);
  return color * core * flicker;
}

vec3 backgroundField(vec3 direction) {
  vec2 uv = sphereUv(direction);
  float sparseThreshold = mix(0.998, 0.995, uQuality);
  vec3 stars = starLayer(uv, vec2(620.0, 310.0), sparseThreshold, 0.092) * 1.45;
  stars += starLayer(uv + 0.217, vec2(190.0, 95.0), 0.998, 0.065) * 3.2;

  vec3 bandAxis = normalize(vec3(-0.18, 0.76, 0.63));
  float bandDistance = abs(dot(direction, bandAxis) + 0.04);
  float band = exp(-pow(bandDistance / 0.145, 2.0));
  float cloud = fbm(direction * 3.15 + vec3(1.7, 4.2, -2.5));
  float detail = fbm(direction * 8.4 + vec3(-3.1, 1.2, 5.8));
  float nebulaMask = band * smoothstep(0.38, 0.83, cloud * 0.72 + detail * 0.28);
  vec3 nebula = mix(vec3(0.018, 0.044, 0.065), vec3(0.056, 0.02, 0.032), detail);

  float dust = band * smoothstep(0.58, 0.78, fbm(direction * 5.7 + 12.0));
  vec3 sky = vec3(0.0007, 0.0011, 0.0024);
  sky += nebula * nebulaMask * 0.28;
  sky *= 1.0 - dust * 0.58;
  sky += stars * (1.0 - dust * 0.74);
  return sky;
}

vec4 sampleAccretionDisk(vec3 hitPoint, vec3 cameraPosition, vec3 rayDirection) {
  const float innerRadius = 1.72;
  const float outerRadius = 9.8;

  float radius = length(hitPoint.xz);
  float radialPosition = (radius - innerRadius) / (outerRadius - innerRadius);
  float edge = smoothstep(0.0, 0.035, radialPosition)
    * (1.0 - smoothstep(0.72, 1.0, radialPosition));
  if (edge <= 0.0) return vec4(0.0);

  float angle = atan(hitPoint.z, hitPoint.x);
  float differentialSpin = uTime * 0.115 / pow(max(radius, innerRadius), 1.34);
  float warpedAngle = angle - differentialSpin * 7.0;
  vec3 flow = vec3(cos(warpedAngle), sin(warpedAngle), radialPosition * 3.7);

  float broadNoise = fbm(flow * vec3(2.7, 2.7, 1.45) + vec3(0.0, 0.0, uTime * 0.014));
  float fineNoise = fbm(flow * vec3(6.1, 6.1, 2.8) + vec3(7.2, -4.7, -uTime * 0.026));
  float spiral = 0.5 + 0.5 * sin(
    warpedAngle * 14.0 - radialPosition * 39.0 + broadNoise * 10.5 + fineNoise * 4.5
  );
  float turbulence = smoothstep(0.32, 0.82, broadNoise * 0.58 + fineNoise * 0.42);
  float filaments = smoothstep(0.26, 0.84, turbulence * 0.82 + spiral * 0.18);
  float brokenLanes = smoothstep(0.3, 0.76, fineNoise + broadNoise * 0.2);
  float density = edge * (0.12 + pow(filaments, 1.72) * 1.04)
    * (0.66 + spiral * 0.28) * (0.56 + brokenLanes * 0.52);

  float heat = pow(1.0 - clamp(radialPosition, 0.0, 1.0), 1.35);
  vec3 rust = vec3(0.24, 0.028, 0.009);
  vec3 amber = vec3(1.38, 0.24, 0.038);
  vec3 whiteHot = vec3(3.65, 3.0, 1.82);
  vec3 color = mix(rust, amber, smoothstep(0.0, 0.72, heat));
  color = mix(color, whiteHot, pow(heat, 4.6) * 0.72);

  vec3 tangent = normalize(vec3(-hitPoint.z, 0.0, hitPoint.x));
  vec3 towardObserver = normalize(cameraPosition - hitPoint);
  float approach = dot(tangent, towardObserver);
  float orbitalSpeed = 0.72 / sqrt(max(radius, innerRadius));
  float doppler = clamp(1.0 + approach * orbitalSpeed, 0.5, 1.65);
  color *= pow(doppler, 2.3);
  float blueShift = smoothstep(1.12, 1.54, doppler);
  color = mix(color, color * vec3(0.68, 1.1, 1.62), blueShift * 0.5);

  float opacity = clamp(density * (0.38 + heat * 0.76), 0.0, 0.88);
  return vec4(color, opacity);
}

void main() {
  float aspect = uResolution.x / max(uResolution.y, 1.0);
  vec2 screenPosition = vUv * 2.0 - 1.0;
  screenPosition.x *= aspect;
  screenPosition -= vec2(uCenter.x * aspect, uCenter.y);

  float cameraOrbit = sin(uTime * 0.025) * 0.035 + uPointer.x * 0.022;
  vec3 cameraPosition = vec3(
    sin(cameraOrbit) * 14.2,
    2.65 + uPointer.y * 0.16,
    cos(cameraOrbit) * 14.2
  );
  vec3 forward = normalize(-cameraPosition);
  vec3 right = normalize(cross(forward, vec3(0.0, 1.0, 0.0)));
  vec3 up = normalize(cross(right, forward));
  vec3 rayDirection = normalize(
    forward * 1.48 + right * screenPosition.x + up * screenPosition.y
  );

  vec3 rayPosition = cameraPosition;
  vec3 accumulatedColor = vec3(0.0);
  float transmission = 1.0;
  float minimumRadius = 1000.0;
  float captured = 0.0;

  for (int stepIndex = 0; stepIndex < RAY_STEPS; stepIndex++) {
    float radius = length(rayPosition);
    minimumRadius = min(minimumRadius, radius);

    if (radius < 0.98) {
      captured = 1.0;
      break;
    }

    if (stepIndex > 12 && radius > 21.0 && dot(rayPosition, rayDirection) > 0.55) {
      break;
    }

    float stepLength = clamp(radius * 0.024, 0.032, 0.31);
    vec3 previousPosition = rayPosition;
    vec3 gravityDirection = -rayPosition / max(radius, 0.001);
    float gravity = 1.78 * stepLength / max(radius * radius, 0.52);
    rayDirection = normalize(rayDirection + gravityDirection * gravity);
    rayPosition += rayDirection * stepLength;

    if (previousPosition.y * rayPosition.y <= 0.0 && abs(previousPosition.y - rayPosition.y) > 0.0001) {
      float crossing = previousPosition.y / (previousPosition.y - rayPosition.y);
      vec3 diskHit = mix(previousPosition, rayPosition, crossing);
      vec4 diskSample = sampleAccretionDisk(diskHit, cameraPosition, rayDirection);
      accumulatedColor += transmission * diskSample.rgb * diskSample.a;
      transmission *= 1.0 - diskSample.a;
    }

    float diskRadius = length(rayPosition.xz);
    if (diskRadius > 1.72 && diskRadius < 9.8 && abs(rayPosition.y) < 0.24) {
      float diskPosition = (diskRadius - 1.72) / 8.08;
      float volumeEdge = smoothstep(0.0, 0.08, diskPosition)
        * (1.0 - smoothstep(0.58, 1.0, diskPosition));
      float arc = 0.5 + 0.5 * sin(
        atan(rayPosition.z, rayPosition.x) * 15.0 - diskPosition * 34.0 + uTime * 0.08
      );
      float vertical = exp(-abs(rayPosition.y) / mix(0.04, 0.15, diskPosition));
      float haze = volumeEdge * vertical * (0.14 + arc * 0.26) * stepLength * 0.065;
      vec3 hazeColor = mix(vec3(0.82, 0.08, 0.018), vec3(0.09, 0.012, 0.012), diskPosition);
      accumulatedColor += transmission * hazeColor * haze;
    }
  }

  if (captured < 0.5) {
    accumulatedColor += transmission * backgroundField(rayDirection);
  }

  float ringWidth = mix(0.035, 0.022, uQuality);
  float ringStrength = mix(0.05, 0.045, uQuality);
  float primaryRing = exp(-pow((minimumRadius - 1.31) / ringWidth, 2.0));
  float ringAngle = atan(screenPosition.y, screenPosition.x);
  float ringShift = 0.5 + 0.5 * cos(ringAngle - 0.45);
  vec3 ringColor = mix(vec3(1.05, 0.53, 0.2), vec3(0.8, 0.96, 1.18), ringShift * 0.38);
  accumulatedColor += ringColor * primaryRing * ringStrength;

  // A static compact viewport cannot resolve the same sub-pixel photon ring reliably.
  float compactFallback = 1.0 - smoothstep(0.66, 0.94, uQuality);
  float screenRadius = length(screenPosition);
  float compactShadow = 1.0 - smoothstep(0.168, 0.202, screenRadius);
  accumulatedColor *= 1.0 - compactShadow * compactFallback * 0.96;
  float compactRing = exp(-pow((screenRadius - 0.207) / 0.0065, 2.0)) * compactFallback;
  float upperArc = mix(0.08, 1.0, smoothstep(-0.075, 0.13, screenPosition.y));
  float ringTexture = 0.62 + 0.38 * noise3(vec3(cos(ringAngle), sin(ringAngle), 1.7) * 5.0);
  vec3 compactRingColor = mix(vec3(0.45, 0.16, 0.065), vec3(0.38, 0.58, 0.78), ringShift);
  accumulatedColor += compactRingColor * compactRing * upperArc * ringTexture * 0.16;

  float vignette = 1.0 - smoothstep(0.55, 1.55, length((vUv * 2.0 - 1.0) * vec2(0.72, 1.0)));
  accumulatedColor *= mix(0.68, 1.0, vignette);
  gl_FragColor = vec4(accumulatedColor, 1.0);
}
