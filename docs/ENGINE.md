# Milestone 1: hardware inspection and engine selection

## Target machine (inspected 2026-12-06)

| Part | Value |
|---|---|
| CPU | Intel Core i5-8350U, 4 cores / 8 threads, 1.7 GHz base (15 W laptop part) |
| GPU | Intel UHD Graphics 620 (integrated, about 1 GB of shared memory) |
| RAM | 24 GB |
| Free disk | about 155 GB |
| OS | Windows 11 Pro |

## Candidates

### Unreal Engine 5: rejected

- **Lumen and Nanite:** UE5's headline features need a discrete GPU with Shader Model 6 and DX12-class performance. UHD 620 is far below Epic's minimum spec for the editor, which recommends a GTX 970 or better.
- **Fallback rendering:** with Lumen and Nanite turned off, UE5 falls back to forward or mobile rendering. Even then, expect the editor to run at single-digit frame rates and shader compiles that take hours.
- **Disk:** the engine plus a project needs 100+ GB.
- **Conclusion:** we could not iterate on it here, and a packaged game would not hold 30 fps on this GPU.

### Godot 4: viable but not chosen

- **Renderers:** the Compatibility renderer (OpenGL 3.3) runs on UHD 620, and the Mobile renderer is borderline. The Forward+ renderer (SDFGI, volumetrics) is too heavy.
- **Cost of switching:** the game already exists as about 10,000 lines of working Panda3D code. Porting it would mean rewriting every system before adding a single new feature.

### Panda3D (current engine): kept

- **Performance:** measured on this machine at medium quality, it runs at about 41 fps by day, 32 at night and 109 on the menu.
- **Features:** it already ships shadows, reflections, weather, LOD and procedural assets, and has a working smoke test.
- **Workflow:** everything is code and builds in seconds, so each new feature can be tested and pushed right away.

**Decision:** stay on Panda3D and grow the existing game milestone by milestone.

## Honest scope note

- **AAA expectations:** a "commercial AAA" game normally takes a studio of 100+ people several years, with scanned actors and licensed film assets. That is not achievable here.
- **What this project does instead:**
  - it builds every system for real (nothing is faked);
  - it keeps every asset procedural and original;
  - it measures frame rate on this laptop after each milestone.
