# Rain Core V4 — Reference Decomposition

## Audit scope

This is a Phase 0 read-only reference audit.  The packaged Markdown and
machine-readable contract were read in full, the supplied GLB was imported
and inspected in Blender, and the supplied generator sources were traced.

The STEP file was not opened because no local STEP/CAD reader (FreeCAD or
equivalent) is installed.  The package's own validation records a successful
186-solid STEP import; the GLB inspection independently confirms the intended
named assembly structure below.

The reference is an original educational annular unison / guide-vane assembly.
It is useful for studying mechanical causality only.  V4 must be freshly
modelled: no reference mesh, exact dimensions, vane profiles, pin locations,
or exterior silhouette may be copied into production assets.  It must never be
described as OEM, certified, or engine CAD.

## What was actually inspected

- Assembly root: `ANNULAR_UNISON_GUIDEVANE_REFERENCE`
- Named functional meshes: fixed case, inner guide ring, unison ring, ring
  tabs, four centralizers, actuator body/mount/rod/pins, drive crank, datum
  hub, and `VANE_ASSEMBLY_00` through `VANE_ASSEMBLY_23`.
- Observed repeat count: 24 vane assemblies.
- Observed global envelope: approximately 820 × 820 × 56 units, annular in
  the XY plane.  These measurements are audit observations, **not** V4
  production dimensions.
- Source parameters corroborate the named topology: 24 equal-pitch repeated
  stages, a single actuator at one azimuth, a moving annular ring, four
  centralizers, and pin-linked vane mechanisms.

## Part and constraint map

| Reference part/group | Fixed or moving | Joint / constraint | DoF | What it drives or receives | DuskRain analogy |
| --- | --- | --- | --- | --- | --- |
| `FIXED_CASE` | Fixed | Ground datum | 0 | Receives actuator mount and radial supports | System boundary / grounded annular chassis |
| `INNER_GUIDE_RING` | Fixed | Concentric fixed constraint | 0 | Defines inner void and guide clearance | Inner datum / deliberate negative space |
| `ACTUATOR_BODY` + `ACTUATOR_MOUNT` | Fixed | Rigidly mounted to case | 0 | Grounds the one asymmetric input | Identity drive housing, visibly attached to chassis |
| `ACTUATOR_ROD` | Moving | Prismatic slider | 1, coupled | Converts normalized input into linear travel | Identity drive stroke |
| `ACTUATOR_ROD_PIN_*` | Moving interfaces | Revolute pins | Coupled | Allow rod/crank and rod/ring articulation | Explicit semantic pin interfaces |
| `DRIVE_CRANK` | Moving | Revolute about its grounded pivot | 1, coupled | Converts rod travel to tangential ring input | Direction-changing drive link |
| `UNISON_RING` | Moving | Concentric guided rotation | 1, master bus | Receives crank input; carries all repeat-stage commands | Shared system bus |
| `UNISON_RING_TABS` | Moving with ring | Rigid to ring; pin interfaces outward | 0 relative | Provide 24 attachment/pin locations | Distributed routing lugs, not decorative ticks |
| `VANE_ASSEMBLY_00…23` | Moving repeated stages | Vane spindle revolute; lever rigid to spindle; link pin-jointed at both ends | 1 each, all coupled | Ring tab → link → lever → spindle → vane angle | 24 rain-fin pivot systems |
| `CENTRALIZER_1…4` | Fixed support/constraint | Radial guide / support contact | 0 in the intended motion | Keeps the ring's path legible and constrained | Datum/constraint stations |
| `CENTER_DATUM_HUB` | Fixed | Central datum | 0 | Establishes visual and assembly reference | Camera/datum anchor, not a generic hub ornament |

## Causal chain and degree-of-freedom statement

The assembly is meaningful because it has one authoritative motion input,
not independent layer animation:

```text
normalized drive x (0…1)
  → actuator rod travel
  → drive-crank angle
  → unison-ring rotation
  → ring-tab displacement
  → link rotation
  → lever / vane-spindle angle
  → 24 rain-fin states and their semantic routes
```

For V4, `x` will be the only externally controlled parameter.  Each following
state must be a deterministic function of `x`; no fin, label, route, or sector
may be animated as an unrelated flourish.  The final sizes and response curve
will be invented for DuskRain in Phase 1 rather than inherited from this
reference.

## Mechanical reading

1. The outer case is the ground.  It is not an arbitrary framing circle: it
   carries the actuator and makes the moving ring's clearance intelligible.
2. The actuator is deliberately off-axis.  Its asymmetric location explains
   where energy enters the system.
3. The crank changes a local linear stroke into an annular command.
4. The unison ring distributes one command around the circumference, making
   the 24 repeated stages a coordinated system rather than radial decoration.
5. Every vane stage contains a local reason for its placement: a spindle near
   the inner guide, a lever fixed to that spindle, and a link returning to the
   moving ring through pinned joints.
6. Four centralizers make the ring's guided path believable; the datum hub and
   inner ring make the concentric assembly legible even when motion is absent.

This is the grammar V4 needs to retain: ground → input → transmission → bus →
repeated local mechanism → visible output.

## DuskRain translation rules

### May be carried forward

- An original annular chassis with a large meaningful void.
- One clearly attached asymmetric identity actuator.
- One shared moving bus ring, visibly distinct from its fixed guide.
- Twenty-four original rain-fin modules, each showing pivot, lever/link, and
  bus attachment before any decorative detailing.
- Four fixed datum/constraint stations.
- Four Practice sectors located on the casing, never presented as four spokes.
- Boundary states expressed structurally: open, quiet, and private differ by
  aperture, shielding, latching, routing, or depth rather than by colour only.

### Must not be carried forward

- Any packaged GLB/STEP/STL mesh or a modified derivative of it.
- The reference's exact radii, 24-stage placement, actuator azimuth, blade
  outline, ring thickness, pin locations, or exterior silhouette.
- Engine, turbine, airfoil, OEM, certification, or performance claims.
- Random radial lines, fake fasteners, tubes, gauges, RGB accents, HUD noise,
  or independent animation that has no place in the drive chain.

## Downstream build sequence after approval

Phase 1 will create a separate fresh V4 kinematic proof only:

- grounded annular case;
- one asymmetric identity actuator;
- one moving shared bus ring;
- six original rain-fin pivot / lever / link stages;
- a deterministic `0…1` drive path and two static endpoint reviews.

It will not yet add 24 stages, Practice sectors, homepage implementation,
Three.js, Anime.js, or deployment.  The V2 and V3 directories remain
unchanged.

## Audit images

- [Front orthographic](reference-audit/renders/01_front_orthographic.png)
- [Hero perspective](reference-audit/renders/02_hero_perspective.png)
- [Unison-ring isolation](reference-audit/renders/03_unison_ring_isolated.png)
- [Vane / lever / link isolation](reference-audit/renders/04_vane_linkage_isolated.png)

## Phase 0 stop condition

Phase 0 is complete.  No DuskRain geometry, website, interaction, or animation
has been created.  Proceed only after visual and mechanical-direction review.
