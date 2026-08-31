# Rain Core V3 — Assembly 0

This is the source-of-truth topology for V3. It replaces the prior visual-layer approach.

## Rule

The grounded backplate is the only fixed world part. Every other part is defined by an interface with a parent part. An exploded view is a named state of those interfaces: pins withdraw along pin axes; rails slide along rail axes; apertures lift along the spindle axis; boundary segments leave through their own stand-offs.

## What the references change

- Use the full-master / neutral-export / render-export separation used by public open-hardware projects. The Blender master is the editable assembly; GLB is only the web delivery format.
- Use a grounded component, local coordinate systems and two-part joints as in constraint-based assembly workflows. A curve, fin, carrier or boundary segment may not be positioned without a parent interface.

## Non-negotiable checks

1. Each `PRT_*` has one parent interface and one assembled transform.
2. `explode = 0` yields the full, connected assembly.
3. Each explode vector in `assembly_contract.json` is local to the mating frame, never a generic scene-depth offset.
4. The web renderer consumes the same component IDs and explode metadata as the Blender master.
