# Rain Core V4 — Phase 3 Practice Sectors

## Result

The 24-module mechanical skeleton now carries four service sectors mounted to
the fixed casing.  They are structural additions, not visual quadrants.

| Sector | Location on casing | Structural vocabulary | Boundary | Meaning |
| --- | --- | --- | --- | --- |
| `P01_TOOLS_OPEN_SERVICE` | 24°–72° | Exposed modular rail, three removable cartridges, clamps and clamp pins | `B01_OPEN` | Tools can be visibly accessed and exchanged |
| `P02_RESEARCH_QUIET_CALIBRATION` | 108°–154° | Recessed calibration track, resolver dial, datum pointer, measurement stops and shield | `B02_QUIET` | Research is repeatable and shielded from the open service rail |
| `P03_UI_OPEN_BRIDGE` | 197°–243° | Thin smooth bridge, two light supports and a negative-space frame | `B01_OPEN` | UI is a light reading/routing zone, not a heavy enclosure |
| `P04_DEPLOY_PRIVATE_INTERLOCK` | 286°–340° | Inner/outer double shell, two latches, latch pins, interlock bridge and hard stop | `B03_PRIVATE` | Deploy is structurally closed, constrained and positively latched |

## Mechanical rules preserved

- All sectors parent to `PRACTICE_SERVICE_SECTORS` and are attached to the
  fixed casing; none becomes a radial spoke or an independent animation layer.
- The single existing motion chain remains intact: actuator → crank → shared
  bus → 24 links → 24 pivots → 24 rain fins.
- Sector forms explain their access levels through aperture, shielding, depth,
  latching and stops—not colour alone.

## Verification

The exported GLB was re-imported into a clean Blender scene.

- One root: `RCV4_PHASE3_PRACTICE_SECTORS`
- Four named sector roots verified
- Required rail, calibration track, UI bridge, deploy shell and hard stop
  nodes verified
- Total meshes: 280

## Deliverables

- `RainCore_V4_Phase3_PracticeSectors.blend`
- `rain_core_v4_phase3_practice_sectors.glb`
- `build_phase3_practice_sectors.py`
- `renders/phase3_front_overview.png`
- `renders/phase3_hero_overview.png`
- `renders/phase3_tools_research_detail.png`
- `renders/phase3_ui_deploy_detail.png`

## Phase 3 stop condition

Phase 3 is complete.  The next work is static presentation and review: improve
component hierarchy, materials, labels and exploded/working-state legibility
before building a web scene or adding Anime.js.
