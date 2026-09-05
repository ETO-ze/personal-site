# Rain Core V4 — Phase 4 Static Presentation

## Presentation states

| State | Intent | Output |
| --- | --- | --- |
| Assembled / mid-drive | Read the finished overall silhouette and the four service sectors | `phase4_assembled_hero.png` |
| Working / drive 0 | Show the closed endpoint of the single kinematic law | `phase4_working_drive_000.png` |
| Working / drive 1 | Show the open endpoint of the same kinematic law | `phase4_working_drive_100.png` |
| Exploded / hero | Read the subassembly separation in perspective | `phase4_exploded_hero.png` |
| Exploded / front | Inspect clear names and leader destinations | `phase4_exploded_front.png` |

## Exploded assembly order

The exploded state moves whole subassemblies, not arbitrary decorative layers:

```text
fixed chassis / guide / case
  → identity drive
    → shared bus ring
      → 24 rain-fin pivot modules
        → Practice service sectors
```

This preserves the intended assembly argument: the fixed chassis establishes
the datum; the actuator enters through the chassis; the bus is guided above it;
the repeated mechanisms attach to that bus; sector hardware is then serviced
from the casing.

## Annotation policy

Seven callouts are exported as mesh geometry under
`ASSEMBLY_DOCUMENTATION`. They point only to meaningful subassemblies:

- Identity drive
- Shared bus
- 24-fin array
- P01 Tools / Open
- P02 Research / Quiet
- P03 UI / Open
- P04 Deploy / Private

They are static documentation leaders, not a generic HUD and not planned as
permanently visible website furniture.

## Verification

The exploded GLB was re-imported into a clean Blender scene.

- One root: `RCV4_PHASE4_EXPLODED_PRESENTATION`
- Required fixed, drive, bus, 24-module, sector and annotation groups present
- First and last callout label meshes verified
- Meshes: 294

## Deliverables

- `RainCore_V4_Phase4_ExplodedPresentation.blend`
- `rain_core_v4_phase4_exploded_presentation.glb`
- `build_phase4_static_presentation.py`
- five rendered review states in `renders/`

## Next phase

The model is ready for a static web-composition pass.  That pass should use the
authored assembly/working/exploded states as a design source, then add the
browser interaction layer only after a static composition review.
