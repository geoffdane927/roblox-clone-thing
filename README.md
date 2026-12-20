# PyStudio

A Python-first, Roblox-Studio-inspired 3D game editor. This is an independent project and does not load or export Roblox place files.

## Run
```bash
python -m pip install -r requirements.txt
python main.py
```

## Included in this first editor build
- 3D perspective viewport with grid, orbit/pan/zoom, selectable scene objects.
- Create parts, cubes, spheres, and object-parented scripts.
- Explorer hierarchy with nesting, rename, delete, and selection.
- Left-side properties for transforms, color, physics, collision, anchoring, mass, gravity scale, friction, and transparency.
- Python script editor. A script parented to an object receives that object as `Main`; `Main.Position`, `Main.Color`, and `Main.Anchored` address the parent directly.
- Run/stop script execution in daemon threads with a deliberately limited API.
- Undo/redo for editor scene changes.
- Save/load a complete project as one `.rbxpy` file (ZIP container containing JSON scene data, scripts, and assets).

## Script example
```python
# Main is the object that owns this Script.
Main.Color = (1.0, 0.2, 0.1)
Main.Position = (0, 2, 0)

def update(dt):
    Main.Position = (Main.Position.x, Main.Position.y + dt, Main.Position.z)
```

Scripts can also use `workspace`, `Vector3`, `wait(seconds)`, and `print(...)`. The runtime is not a security boundary: only run scripts you trust. The editor is a foundation, not a complete Roblox replacement; advanced networking, terrain sculpting, animation, audio, asset importing, and production-grade physics are planned extensions.
