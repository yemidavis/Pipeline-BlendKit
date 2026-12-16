# Pipeline BlendKit

> **Heads up — Work in Progress!**  
> Pipeline BlendKit is actively being built and refined. Everything listed below works and is tested in Blender 4.5 LTS, and I'll be adding more modules, presets, and quality-of-life tools over time as the workflow grows.

**Pipeline BlendKit** is a modular Blender 4.2+ extension built to take the repetitive, tedious stuff out of product visualisation, CAD/hardware prep, and 3D printing workflows.

Instead of juggling half a dozen loose scripts (or clicking through the same 20 menus on every project), it bundles four focused tools into a single **Pipeline BlendKit** tab in the 3D Viewport N-panel.

---

## What's Inside

All four panels can be toggled on or off individually in the add-on preferences if you only want parts of the toolkit.

### 1. CAD Prep (`cad_prep`)
Imported STEP, OBJ, FBX, or PCB files are usually a mess of nested empties, duplicate materials, and weird transforms. This module cleans them up in a few clicks:
* **Auto-Cleanup Pipeline:** Merges duplicate vertices, clears loose/degenerate geometry, recalculates normals, bakes rotation & scale (including `QUATERNION` and `AXIS_ANGLE` imports), and optionally sets up smooth shading + Weighted Normals.
  * *CAD-safe by default:* Automatically detects NURBS-baked **Custom Split Normals** and skips destructive mesh ops so you don't wreck your shading.
* **Hierarchy Flattener & Renamer:** Strips out redundant Empty parents while keeping exact world transforms intact, consolidates meshes into a target collection, and standardises names (`GEO_`, `PCB_`, `CTRL_`, or custom prefixes).
* **Material Deduplicator:** Consolidates `.001` / `.002` duplicate materials by actually hashing their Principled BSDF settings and texture paths first (so two different colours that happen to share a base name don't get merged by mistake), then purges unused leftovers.

### 2. Studio Staging (`studio_staging`)
Fast viewport lookdev and shot setup before you hit render:
* **Studio Lighting Preset Switcher:** One-click switching between built-in setups (**High-Key Studio**, **Dark Moody**, **Clay / Wireframe**) or your own saved JSON presets. Automatically scales built-in light rigs to your product's size, wires optional HDRIs, and updates AgX color management.
* **Clay / Wireframe Override:** Instant view-layer material override toggle with a wireframe mix slider—leaves your actual object materials completely untouched.
* **Auto-Framed Camera:** Calculates your product's tight world-space bounding sphere and places the active camera at the exact distance to fill your chosen percentage of the frame.
* **360° Linear Turntable:** Builds a seamless looping turntable rig (`Orbit Camera` or `Rotate Product` mode) with constant-speed linear keyframes (Blender 4.5 Slotted Actions ready).

### 3. Batch Delivery (`batch_delivery`)
Built for commercial product viz handoffs where clients want every colorway in every aspect ratio and file format:
* **SKU / Colorway Variant Matrix:** Define product variants (material swaps, exclusive collection toggles, and optional per-SKU lighting presets) and batch-render all of them in one go.
* **Multi-Format & Aspect Ratio Delivery:** Export combinations of **PNG, JPEG, TIFF, and OpenEXR** across standard aspect ratios (`16:9`, `1:1`, `4:5`, `3:2`, `9:16`, or custom), with a one-click **Standard Client Pack** and saveable JSON **Client Delivery Profiles**.
* **EXR Master-Render Cache:** Renders once per SKU/background group to a 32-bit linear OpenEXR, then crops, resizes, and exports all derived formats from memory—cutting batch render times dramatically.
* **Contact Sheet & Delivery Reports:** Automatically stitches delivered renders into a clean `contact_sheet.png` proof grid and writes both `delivery_report.md` and `delivery_report.json`, while safely restoring your scene state afterwards.

### 4. Print Exporter (`print_exporter`)
Fast, non-destructive batch exporting for 3D printing:
* **Batch STL & 3MF Export:** Iterates a collection (or your current selection) and exports each part individually using a fast NumPy binary STL writer and a zero-dependency pure-Python **3MF** writer.
* **Non-Destructive Modifiers:** Evaluates modifiers via Blender's dependency graph without touching your original objects or scene layout.
* **Slicer-Ready Out of the Box:** Auto-converts Blender scene units to millimetres, fixes normals on negative-scale mirrored parts, drops each part centered on the `Z=0` build plane, sanitizes filenames, and organises files into `stl/` and `3mf/` subfolders.

---

## Requirements

* **Blender 4.2 or newer** (developed and tested on **Blender 4.5 LTS**).
* **No external Python packages needed** — everything uses Blender's built-in `bpy`, `bmesh`, `mathutils`, `numpy`, and Python's standard library.

---

## Setup & Installation

### Build & Install as a Blender Extension

1. Clone or download this repository.
2. Build the installable `.zip` extension using Blender's CLI:

```bash
# macOS example (adjust the Blender path for Windows/Linux)
/Applications/Blender.app/Contents/MacOS/Blender \
  --command extension build \
  --source-dir pipeline_blendkit \
  --output-dir .
```

3. Open Blender and go to **Edit → Preferences → Get Extensions**.
4. Click the **▾** dropdown in the top-right corner and select **Install from Disk…**.
5. Pick the generated `pipeline_blendkit-0.1.0.zip` file.
6. Press `N` in the 3D Viewport and open the **Pipeline BlendKit** tab—you're good to go!

---

## Repo Layout

```text
pipeline_blendkit/            # Installable Blender 4.2+ Extension
├── blender_manifest.toml     # Extension manifest
├── __init__.py               # Root registration & add-on preferences
├── core/                     # Shared depsgraph, bmesh, path, preset & UI helpers
└── modules/
    ├── cad_prep/             # 1. CAD & Mesh Import Cleanup
    ├── studio_staging/       # 2. Studio Lighting Switcher & Turntable
    ├── batch_delivery/       # 3. SKU Matrix, Multi-Format Delivery & Contact Sheet
    └── print_exporter/       # 4. Batch STL / 3MF Print Exporter
```

---

## Roadmap / What's Coming Next

Since this is an ongoing project, here's a rough idea of what's on the radar for future updates:
* Non-blocking modal render queue with live progress bar & `Esc` cancellation for long Cycles batches
* CSV / JSON import for bulk SKU variant tables
* Additional pre-flight checks and print-prep utilities (e.g., build-volume checks & part splitting)
* More built-in studio lighting rigs and client delivery presets

---

## License

Licensed under **GPL-3.0-or-later** (standard for Blender extensions).
