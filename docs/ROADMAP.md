# Engine roadmap

This repository starts with the editor shell and scene/project foundation. The following are explicit engine milestones, not features that should be assumed to exist yet.

## Editor essentials
- [x] Explorer hierarchy and parented Script objects
- [x] Properties panel, transforms, appearance, physics metadata
- [x] Single-file project container
- [x] Python script editor and object-scoped `Main` proxy
- [x] Basic undo/redo
- [ ] Mouse picking, transform gizmos, multi-select, clipboard, grouping
- [ ] Multi-tab script editing, diagnostics, breakpoints, script lifecycle callbacks
- [ ] Asset browser, import pipeline, texture/material editor

## Runtime
- [ ] Deterministic rigid-body physics, broadphase/narrowphase collision, joints and constraints
- [ ] Character controller, camera controller, raycasts, triggers
- [ ] Scene lifecycle, event signals, timers, coroutines, input mapping
- [ ] Audio, animation, particles, UI canvas
- [ ] Networking, replication, authority model and multiplayer testing

## Reliability and scale
- [ ] Project schema migrations and recovery from corrupt archives
- [ ] Autosave, crash recovery, incremental undo and redo
- [ ] Automated GUI tests and cross-platform packaging
- [ ] Large-scene performance profiling and spatial indexing
- [ ] Script resource limits and a real process/container security boundary

The script runner is intentionally documented as **not a security sandbox**. Do not execute untrusted projects.
