# Rain Core V4 — Phase 2 Full Skeleton

## Result

Phase 2 expands the verified Phase 1 motion grammar into an original 24-module
annular skeleton.  This is a functional topology pass: every extra part either
grounds a load, guides the moving bus, connects a local module, or expresses a
visible motion constraint.

## What changed from the six-module proof

| Layer | Phase 2 implementation | Why it exists |
| --- | --- | --- |
| Grounded chassis | Three serviceable case arcs, inner guide, outer guide rail, pivot mounting rail | Establishes fixed boundary and local attachment surfaces |
| Input | Single left-side actuator, crank, bus coupler, two ground braces, interface guide shoe | Makes the asymmetric load path explicit |
| Shared distribution | Two-level unison bus ring with 24 lugs | One motion command is visibly distributed around the assembly |
| Local repeat stage | 24 clevis plates, bushings, pivots, levers, links, pinned bus joints and tapered rain fins | Gives every rain fin a mechanical reason and a repeatable hierarchy |
| Constraints | Four centralizers and four travel stops | Explains how the moving bus remains guided and bounded |

## Single-drive state law

The only external variable remains `drive ∈ [0, 1]`:

```text
drive → actuator rod travel → crank/coupler → bus angle
      → 24 bus lugs → 24 pinned links → 24 levers/pivots → 24 rain fins
```

At `drive = 0.50`, the saved source and GLB carry the central state.  The
generator also renders `drive = 0.00` and `drive = 1.00`; all 24 mechanism
chains change from the same variable.  No module is independently animated.

## Verification

The exported GLB was re-imported into a clean Blender scene.

- Roots: one (`RCV4_PHASE2_FULL_SKELETON`)
- Repeated modules: 24
- Rain fins: 24
- Links: 24
- Pivots: 24
- Meshes: 245
- Required hierarchy nodes verified: fixed system, identity drive, shared bus,
  24-module group, controller, upper/lower bus rings, actuator rod and drive
  crank.

## Deliverables

- `RainCore_V4_Phase2_FullSkeleton.blend`
- `rain_core_v4_phase2_full_skeleton.glb`
- `build_phase2_full_skeleton.py`
- `renders/phase2_front_mid.png`
- `renders/phase2_hero_mid.png`
- `renders/phase2_grayscale_mid.png`
- `renders/phase2_quarter_scale_mid.png`
- `renders/phase2_drive_000.png`
- `renders/phase2_drive_100.png`

## Phase 2 stop condition

Phase 2 is complete.  Practice sectors, project cartridges, boundary logic,
homepage integration, Three.js and Anime.js remain intentionally out of scope
until the 24-module topology is approved.
