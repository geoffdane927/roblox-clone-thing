# Engine roadmap

This is an actively developed Python-first 3D editor. Checked items are implemented; partial items are intentionally not described as full Roblox parity.

## Editor essentials
- [x] Explorer hierarchy and parented Script objects
- [x] Properties panel, transforms, appearance and physics metadata
- [x] Single-file project container with size and schema validation
- [x] Python script editor and object-scoped `Main` proxy
- [x] Basic undo/redo, script edits, object duplication and SpawnLocation creation
- [ ] Mouse picking, transform gizmos, multi-select, clipboard and grouping
- [ ] Multi-tab script editing, diagnostics, breakpoints and autocomplete
- [ ] Asset browser, import pipeline, texture/material editor

## Runtime
- [~] Script triggers: Start, Touched, Clicked, Update, Manual and KeyPressed; more lifecycle events remain
- [~] Position-Verlet integration, force/impulse accumulation, gravity, substeps, swept AABB contacts, friction and restitution; no rotated collision or full rigid-body solver
- [~] Basic assembled player rig, WASD/space controls, SpawnLocation, follow camera and Test-mode graphics/load menu; no articulated animation controller
- [ ] Raycasts, proximity prompts, robust collision signals and trigger volumes
- [ ] Joints, constraints, audio, animation, particles and UI canvas
- [ ] Networking, replication, authority model and multiplayer testing

## Reliability and scale
- [x] Defensive scene deserialization, duplicate-ID rejection, linear-time hierarchy cycle repair and project archive limits
- [x] Regression tests for hierarchy depth, project persistence/atomicity, script events, physics edge cases and editor workflows
- [ ] Project schema migrations and recovery from corrupt archives
- [ ] Autosave, crash recovery and incremental undo/redo
- [~] Offscreen editor workflow and viewport mesh smoke tests; no interactive screenshot-level GUI automation
- [ ] Cross-platform packaging
- [ ] Large-scene performance profiling and spatial indexing
- [ ] Script resource limits and a real process/container security boundary

The script runner is intentionally documented as **not a security sandbox**. Do not execute untrusted projects.
