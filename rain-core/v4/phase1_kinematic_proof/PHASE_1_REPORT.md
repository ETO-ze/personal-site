# Rain Core V4 — Phase 1 Kinematic Proof

## Delivered scope

This phase is a fresh, original six-fin proof only.  It does not import the
reference model and does not create a website, animation layer, Practice sector,
or 24-fin final assembly.

| Deliverable | Purpose |
| --- | --- |
| `RainCore_V4_Phase1_KinematicProof.blend` | Inspectable source scene at normalized drive `0.50` |
| `rain_core_v4_phase1_kinematic_proof.glb` | Portable inspection asset with named hierarchy |
| `renders/phase1_front_mid.png` | Orthographic structural review at `0.50` |
| `renders/phase1_hero_mid.png` | Perspective review at `0.50` |
| `renders/phase1_drive_000.png` | Fully closed state |
| `renders/phase1_drive_100.png` | Fully open state |
| `build_phase1_kinematic_proof.py` | Deterministic original source generator |

## Authoritative motion path

`drive ∈ [0, 1]` is the only input.  In the generator it controls:

```text
drive
  → actuator rod x = -7.35 + 0.92 × drive
  → bus angle = -20° + 40° × drive
  → each bus lug position
  → each link's two endpoint positions
  → each lever angle = local base + (28° - 33° × drive)
  → each rain-fin angle = local base + 180° + (-19° + 38° × drive)
```

The same bus angle drives all six local modules.  Links are rebuilt from their
actual bus-lug and lever-tip endpoints, so each shown bar has a defined reason
to exist and no fin state is independently decorated or animated.

## Named hierarchy

```text
RCV4_PHASE1_KINEMATIC_PROOF
├─ FIXED_SYSTEM
│  ├─ CASE_ARC_* / INNER_GUIDE / CENTER_DATUM
│  └─ CENTRALIZER_1…4
├─ IDENTITY_DRIVE
│  ├─ ACTUATOR_BODY / ACTUATOR_MOUNT / ACTUATOR_ROD
│  └─ DRIVE_CRANK / CRANK_TO_BUS_COUPLER / BUS_DRIVE_PIN
├─ SHARED_SYSTEM_BUS
│  └─ UNISON_BUS_RING
└─ RAIN_FIN_MODULES
   └─ RAIN_FIN_MODULE_01…06
      ├─ BUS_LUG / PIN_BUS
      ├─ LINK / LEVER / PIN_LEVER / PIVOT
      └─ RAIN_FIN
```

## Mechanical review result

- The outer chassis is fixed and split around the actuator interface.
- The left-side actuator is a single asymmetric input rather than a decorative
  side object.
- The teal unison bus is separate from the grounded chassis and moves from one
  input parameter.
- Every one of the six fins has its own pivot, lever, two pinned link endpoints
  and a bus lug.
- The endpoint stills visibly change rod travel, bus-lug positions, links,
  levers, and fin angles together.

## Phase 1 stop condition

Phase 1 is complete and awaiting visual review.  Do not expand to 24 fins,
Practice sectors, web delivery, Three.js, or Anime.js until this proof is
accepted.
