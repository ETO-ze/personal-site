# DuskRain Rain Core

This directory is intentionally isolated from the existing static homepage.
It contains the deterministic SVG source, preview tooling, and visual tests for
the Rain Core experiment. Its Vite output will later be written to
`../site/rain-core/`, the deployable `/rain-core/` test route.

V1 is limited to the Boundary layer. No Anime.js code, homepage replacement, or
other Rain Core layer belongs here until the Boundary review passes.

The Node generator uses SVG.js with svgdom. The local SVG document helper keeps
the namespace declarations serializable with the pinned svgdom release.
