# 15 — Vehicles (Blender rebuild)

**Goal:** replace the neon-box vehicles with scripted Blender models in style A "Blueprint" (near-black faces, glowing feature edges at 30°), keeping the chase timeline, the park and the wake scene working unchanged.

## Models
`tools/blender/build_vehicles.py -- <out dir>` writes `assets/models/vehicles/`:

| File | What | Key nodes |
|---|---|---|
| `family_car.glb` | Friendly estate/hatchback, 4.4 × 1.9 × 1.55 m, full interior | `Body`, `Int_*` (cabin), `Int_SteeringWheel`, `Int_ChildSeat`, `Glow_*`, `Glass_*`, `Pivot_FL/FR/RL/RR` → `Wheel_*`; empties `DriverEye`, `BackSeat`, `DoorPoint` |
| `family_car_wrecked.glb` | Same car after the rollover: roof crushed, passenger side caved in, bonnet sprung, the passenger rear door torn off (so the empty child seat shows), no glass, a wheel gone, airbag out | same names (no `Glass_*`) |
| `suv.glb` | Big boxy black SUV: push bar, tinted (recessed) windows, one red strip, blank emblem plate | `Body`, `Glow_Strip`, `Glow_Head`, `Glow_Tail`, wheels |
| `motorcycle.glb` | Sport bike + a crouched rider shape (hidden in the chase: `VehicleCrew` seats a real NeonMannequin at `RiderSeat`) | `Body`, `Rider`, `Glow_Strip`, `Glow_Visor`, `Glow_Head`, `Pivot_F/R` → `Wheel_*` |
| `helicopter.glb` | Body, tail boom, fin, skids | `Body`, `MainRotor`, `TailRotor`, `Glow_Strip`, `Glow_Nav*`, empty `Spot` |
| `armored_truck.glb` | Huge: armoured cab (hollow, two-pane windscreen and side windows with glass, crew seats, dash, wheel), plated box, ram bumper (front 5.95 m ahead of origin), headlight bar | `Body`, `Int_Cab`, `Glass_Cab`, `Glow_HeadBar`, `Glow_Head`, `Glow_Strip`, 6 wheels; empties `DriverSeat`, `PassengerSeat` (seated crew, `VehicleCrew`) |

Conventions (spec 11): forward +Y in Blender (= −Z in Godot), up +Z, metres, origin on the ground at the vehicle centre, no materials. The antagonists' vehicles carry a **blank** emblem plate (the organisation's logo is TBD, DECISIONS #18).

## Naming → look in Godot (`VehicleModel`)
| Prefix | Look |
|---|---|
| `Glow_*` | Solid emissive (headlights, tail lights, gauges, radio, red strips); colour from the name (`Head` warm white, `Tail`/`Strip`/`Visor` red, `Gauge` cyan, `Radio` amber, `Nav` green/red) |
| `Glass_*` | Faint transparent sheen, no lines |
| `Int_*` | Interior: `trim_color`, thin lines (0.0035 m) because the camera sits next to it |
| `Wheel_*` | `trim_color`, spun about their local X axis from the vehicle's motion |
| anything else | Body colour, exterior lines (0.009 m car, 0.016–0.02 m for the big vehicles) |

Line meshes are built once per mesh + thickness and cached (four parked cars cost one build).

## Godot
- **`VehicleModel`** (`scripts/props/vehicle_model.gd`, static helper): instantiates a GLB, gives each mesh the neon look by the rules above, returns the root; `find(root, name)` looks up empties.
- **`NeonCar`** (`scripts/props/car.gd`): same API as before (`body`, `driver_eye`, `back_seat`, `door_point`, `collide`, `lights_on`, `body_color`, `trim_color`) plus `wrecked` (loads the wrecked GLB, lights off). Wheels spin from the distance the car moves each frame (world time, so Surge slows them).
- **`VehicleProp`** (`scripts/props/vehicle_prop.gd`): the chase's antagonist vehicles (`model`, `line_color`, `thickness`); spins wheels from motion and rotors at `rotor_speed`.
- **`ChaseDirector`**: `_build_suv/_build_bike/_build_heli/_build_truck` use `VehicleProp`. Timeline, positions and forced Surge beats unchanged. The helicopter now faces its direction of travel (+X) and carries a spotlight (a `SpotLight3D` plus a faint additive beam) that tracks the car. The truck carries two real headlight spots.
- **Wake:** the `CrashedCar` node sets `wrecked = true`.

## Edge cases
- Missing GLB (fresh checkout before running Blender): `NeonCar` falls back to nothing visual but keeps markers at the old positions, so stories still run.
- Markers keep the old positions: `DriverEye (-0.42, 1.28, 0)`, `BackSeat (0.42, 0.75, 0.85)`, `DoorPoint (-1.5, 0, -0.1)` (Godot coords), so `wake_story.gd` (seat/belt offsets) and `park_story.gd` need no change.
- `collide` keeps a 1.9 × 1.5 × 4.4 box.

## Testing
- `tests/test_vehicles.gd`: each GLB loads; the car exposes its markers at the expected positions; wheels exist; the wrecked car has no glass.
- Headless chase run: impact at ~928 m path distance (the cross street off the side street, spec 10), three forced Surges.
- GPU captures: interior drive, bikes over the windscreen, helicopter, truck in the side window, an exterior beauty shot of each vehicle, the wreck (`docs/screenshots/2026-11-02-vehicles-*.png`).
