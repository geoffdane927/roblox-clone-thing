# PyStudio

A Python-first, Roblox-Studio-inspired 3D game editor. This is an independent project; it does not load or export Roblox place files.

## Run
```bash
python -m pip install -r requirements.txt
python main.py
```
On Windows, run `run.bat`.

## Editor features
- 3D perspective viewport, grid, orbit/pan/zoom, parts, spheres and spawn locations.\n- Recursive duplication of objects and their child scripts.
- Explorer hierarchy and object-parented Python scripts. A Script's parent is exposed as `Main`.
- Properties for transforms, size, color, transparency, anchoring, collision, mass, gravity scale, friction and restitution.
- Undo/redo and single-file `.rbxpy` project save/load.
- Script trigger selector: **Start**, **Touched**, **Clicked**, **Update**, or **Manual**.
- **Test** starts a temporary Play session with a controllable Player character. Use WASD to move and Space to jump. Stop returns to the edit scene and discards Play-session changes.
- Play physics includes gravity, static/anchored parts, axis-aligned box collisions, floor/side contact, friction, restitution and grounded detection.

## Script API
A script is parented to the object it controls:
```python
# Select Start to run this callback when Test begins.
def on_start():
    print("Hello from", Main.Name)

# Select Touched for this object's touch callback.
def on_touch(other):
    print("Touched by", other.Name)
    Main.Color = (1.0, 0.2, 0.1)

# Select Clicked for this object's click callback.
def on_click():
    Main.Anchored = not Main.Anchored

# Select Manual and press Run Script while testing.\ndef on_manual():\n    print("Manually fired")\n\n# Select KeyPressed to respond to WASD keys.\ndef on_key(key):\n    print("Key:", key)\n\n# Select Update for a per-frame callback.
def update(dt):
    Main.Rotation = (0, Main.Rotation.y + 90 * dt, 0)
```
Available globals include `Main`, `workspace.FindFirstChild(name)`, `Vector3`, `wait(seconds)`, `print(...)`, `math`, and `time`.

## Current limitations
This is an actively developed foundation, not feature parity with Roblox Studio. Physics is an axis-aligned rigid-body approximation (not rotation-aware and not a full constraint solver). The Play character is a simple physics-driven block, not a humanoid rig; the viewport camera does not yet follow it. Click triggers currently use double-click on the matching Explorer object. There is no asset marketplace, terrain editor, animation system, audio engine, networking, GUI runtime, or secure script sandbox. **Only run scripts you trust**: Python execution is not a security boundary.
