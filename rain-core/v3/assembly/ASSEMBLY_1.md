# Rain Core V3 — Assembly 1 / Functional Mechanism

Assembly 1 replaces the decorative radial layout with a coherent, fictional but mechanically legible machine: a four-channel precipitation-signal conditioner.

## What each layer does

1. **Ground** — the base plate and housing provide the only fixed reference.
2. **Drive** — two bearings support one main shaft. A keyed rotor and locknut transmit and retain torque.
3. **Manifold** — a dowel-indexed, bolted flange distributes that rotation and the protected routes to four repeated stations.
4. **Stations** — each station is a yoke, retained pivot, linkage, twin-rail slider, carriage, and replaceable tool. The tool identity differs by channel; its attachment mechanics do not.
5. **Boundary** — the guard ring is held by visible standoffs and therefore has a reason to exist: it protects the working envelope and routes runoff toward one drain.

## Non-negotiable modelling rules

- A disc is never merely a disc: it is a bearing seat, pulley/rotor, locknut, flange or tool face.
- A line is never merely a line: it is a link, rail, cable, guard or fastener with two named endpoints.
- A moving part exposes its permitted DOF, its stop and its retention hardware.
- A visible seam requires a fastening or locating reason.
- The explode sequence is the exact reverse of assembly: covers, connectors, fasteners, pins, modules, then core.

The canonical machine data is `assembly_contract_a1.json`. It is deliberately separate from Assembly 0 so no visual concept can overwrite the accepted V3 without review.
