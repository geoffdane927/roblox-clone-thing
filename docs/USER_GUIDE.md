# PyStudio user guide

PyStudio is a Python-first, Roblox-Studio-inspired 3D game editor. It is an independent project and does not load or export Roblox place files.

## Installation

Python 3.10 or newer is recommended.

```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

On Windows, `run.bat` provides a launcher. On Linux/macOS, activate the virtual environment and run `python main.py`.

## Editing

- **Part**, **Sphere**, and **Spawn** create physical scene objects.
- Explorer displays the parent/child hierarchy. Select an item to edit it in Properties.
- Properties edits transforms, size, appearance, mass, gravity, friction, restitution, anchoring and collision.
- Duplicate, delete, anchor, undo and redo are available from the toolbar/context menu.
- Save projects as `.rbxpy`, a single validated archive containing the scene and scripts.
- The editor viewport intentionally has no grid.

## Play mode

Press **Test** to run the current scene. The camera switches to first person and the mouse is captured.

| Input | Action |
|---|---|
| W / A / S / D | Move relative to camera direction |\n| Shift | Sprint |
| Mouse | Look around |
| Space | Jump |
| Esc | Release the mouse |
| Click viewport | Capture the mouse again |
| F1 | Graphics settings |

Movement uses a normalized horizontal direction, so diagonal movement is not faster. Jump input has a short buffer and coyote-time window. The player spawns at the active SpawnLocation (or world origin); a temporary floor is created for an otherwise empty scene. Press **Stop** to discard runtime changes and return to the edit scene.

The Play graphics dialog controls render distance, shaded lighting and frame-rate cap.

## Scripting

Scripts are parented to scene objects. The parent object is exposed as `Main`. Supported callbacks include `on_start`, `on_touch(other)`, `on_click`, `on_key(key)`, `update(dt)` and manual callbacks. The Script panel selects the trigger.

```python
def on_start():
    Main.Anchored = False

def on_touch(other):
    print(Main.Name, "touched", other.Name)

def update(dt):
    Main.Rotation = (0, Main.Rotation.y + 45 * dt, 0)
```

The runtime exposes an object-oriented API, but Python scripts are **not sandboxed** and may access capabilities outside that API. Only run projects and scripts from sources you trust.

## Tests and troubleshooting

Run the automated tests:

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
```

If the OpenGL viewport is blank, update your graphics driver and verify that Qt can create an OpenGL context. On headless CI, set `QT_QPA_PLATFORM=offscreen`.

If the mouse is released with Esc, click the viewport to recapture it. If the player falls through a floor, verify that the floor is anchored and `Can Collide` is enabled.

## Architecture

- `main.py`: PySide6 editor, Test-mode character controller, input and UI.
- `engine/scene.py`: scene objects and hierarchy.
- `engine/viewport.py`: OpenGL renderer and camera.
- `engine/collision.py`: oriented-box collision detection.
- `engine/physics.py`: Verlet-based rigid-body integration and constraints.
- `engine/script_runtime.py`: object proxies and script callbacks.
- `engine/project_file.py`: validated project archive read/write.
- `tests/`: regression and editor tests.

See [ROADMAP.md](ROADMAP.md) for known limitations and planned work.
