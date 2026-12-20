# PyStudio

A Python-first, Roblox-Studio-inspired 3D game editor. This is an independent project; it does not load or export Roblox place files.

## Run

```bash
python -m pip install -r requirements.txt
python main.py
```

On Windows, run `run.bat`.

Run the automated engine and offscreen editor tests with:

```bash
python -m unittest discover -s tests -v
```

## Editor features

- Grid-free 3D perspective editor viewport with orbit, pan and zoom.
- Parts, spheres, spawn locations, Explorer hierarchy and object properties.
- Recursive duplication of objects and child scripts.
- Parent-object script model: a Script's parent is exposed as `Main`. Runtime API: `workspace.SpawnPart`, `SpawnSphere`, `SpawnNPC`, `SpawnProjectile` / `SpawnInDirection`, `FindFirstChild`, `FindAll`, `GetChildren`, `GetPartsInRadius`, and `Destroy`. Objects expose `Health`, `TakeDamage`, `Heal`, `ApplyForce`, `ApplyImpulse`, `SetVelocity`, and `Destroy`. NPCs have health/death events; projectiles damage NPCs on physics contact.
- Properties for transforms, size, color, transparency, anchoring, collision, mass, gravity scale, friction and restitution.
- Undo/redo and single-file `.rbxpy` project save/load.
- Explorer context menu for inserting, duplicating and deleting objects.
- Script triggers: **Start**, **Touched**, **Clicked**, **GlobalClicked**, **Used**, **Damaged**, **Died**, **Spawned**, **Update**, **Manual**, and **KeyPressed**. `game` exposes event flags (`Started`, `Touched`, `Clicked`, `GlobalClicked`, `Used`, `Damaged`, `Died`, `Spawned`, `Update`, `KeyPressed`, `Manual`), plus `game.Key` and `game.DeltaTime`, live camera vectors, and a shared `Money` balance with `AddMoney()` / `SpendMoney()`. Scripts also get Vector3 arithmetic and the `math`, `random`, and `time` modules.
- **Test** starts a temporary Play session with first-person mouse look (no mouse button held), camera-relative WASD movement, Shift sprint and Space jump. Mouse tracking is enabled immediately; Esc releases the mouse and a click recaptures it. The default Play floor is off unless **Test → Spawn default ground on Play** is enabled. Stop restores the edit scene and discards Play-session changes.
- Position-based Verlet integration with acceleration, gravity, mass-aware forces and impulses, continuous swept oriented-box (OBB) collision detection, SAT contact normals and penetration depths, friction, restitution and grounded detection.
- Constraint editor: create and configure **hinges, motorized hinges, ball sockets, weld-style links, ropes and springs** between two physical parts. Select a part and use **Joint / Rope…**; choose the second endpoint and constraint settings. Double-click a constraint in Explorer to edit it; a rope can be changed into a spring without deleting it.
- Constraint guides are drawn in the 3D viewport; springs are displayed as coils, ropes as lines, and hinge/motor axes as markers.
- Iterative inverse-mass constraint solving, slack/tension-only ropes, compliant spring stiffness and damping, hinge-axis motor drive, torque caps and optional angular limits. Dynamic-vs-dynamic contacts receive iterative OBB contact patches (up to four points), inverse-inertia angular impulses, restitution and Coulomb friction; off-centre impacts can spin and tip bodies. Asymmetric bodies also include torque-free gyroscopic precession using world-space inertia tensors.
- Test menu with live render-distance, shaded lighting, MSAA anti-aliasing, Low/Medium/High/Ultra mesh quality and 30/60/120 FPS settings; load a saved `.rbxpy` game directly into Test mode. The viewport requests a 4x multisampled, 24-bit depth framebuffer and uses smooth-lit meshes with higher sphere tessellation at higher quality levels.

See [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for installation, controls, scripting and troubleshooting.\n\n## Script API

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

# Select Manual and press Run Script while testing.
def on_manual():
    print("Manually fired")

# Select KeyPressed to respond to WASD or Space.
def on_key(key):
    print("Key:", key)

# Select Update for a per-frame callback.
def update(dt):
    Main.Rotation = (0, Main.Rotation.y + 90 * dt, 0)
```

Available globals include `Main`, `workspace.FindFirstChild(name)`, `Vector3`, `wait(seconds)`, `print(...)`, `math`, `time`, common collection helpers and common exception types. Scripts parented to a constraint can read and write `ConnectedTo`, `Axis`, `AttachmentA`, `AttachmentB`, `Length`, `Stiffness`, `Damping`, `MotorSpeed`, `MaxTorque`, `LimitsEnabled`, `LowerLimit`, `UpperLimit` and `MotorEnabled` through `Main`. `Start` and `Update` callbacks run on the script worker; interaction and Manual callbacks currently run synchronously and should be short. Script top-level code executes during Test startup.

## Validation and safety

- Scene loading repairs missing parents and hierarchy cycles, ignores malformed/duplicate object records, and bounds object counts.
- Project archives are checked for size, entry count, duplicate names, format/version and oversized scripts.
- Script property writes reject non-finite values and clamp bounded properties.
- Project saving uses a temporary file and atomic replacement.
- Python scripts are **not sandboxed**. They can access capabilities beyond the intended game API. Only open and run projects from sources you trust.

## Current limitations

This is an actively developed foundation, not feature parity with Roblox Studio. Translational free-body motion uses position-Verlet integration; angular acceleration uses a velocity-Verlet update with Euler-angle orientation storage. Joints use an iterative inverse-mass solver; hinges constrain attachment points and allow rotation around a configured axis, motors apply a torque-limited angular drive, ropes are tension-only, and springs use implicit, mass-weighted Hooke/damper impulses. This is not yet a production-grade rigid-body engine: collision shapes use oriented boxes and 15-axis Separating Axis Theorem tests (including translational swept SAT to reduce tunnelling); collision response now builds bounded multi-point contact patches and applies angular impulses using each box's world-space inverse inertia tensor; face contacts use incident-polygon clipping against the reference face; edge-edge contacts use a single support-feature approximation, and gyroscopic precession is approximated with Euler-angle orientation integration rather than a quaternion-based Lie-group integrator, hinge axis alignment is approximate, and welds currently constrain anchor positions rather than fully locking orientation. Very stiff springs may require smaller time steps or more solver iterations. Character movement is a basic controller, not a humanoid rig with animation. Touch events fire for newly detected collidable body-pair contacts; non-collidable trigger detection is still player-centric, and contact begin/stay/end phases are not yet exposed. Viewport clicks raycast against physical objects; hidden first-person avatar meshes are excluded. Mouse look remains locked until Esc without holding a mouse button. Mark an object as a pickup item with `Main.Item = True`; click to pick it up, click again to use it, and press Q to drop it. Only one item can be held at a time. Global left-click events are also dispatched while Test runs. There are no transform gizmos, terrain, asset import, animation, audio, GUI runtime, networking or secure scripting model.
