---
name: cliptude-3d
description: Build premium 3D scenes and renders in Blender with Cliptude's 3D scene tools (create_3d_scene, edit_3d_scene, query_3d_scene, search_3d_assets, run_local_blender). Use when the user wants a 3D render, product shot, car or rocket shot, turntable, or Blender scene built by their agent. Covers the premium recipe (studio kit, licence-cleared assets, Cliptude's film library), the look checks to make before showing a render, and what each step costs.
---

# Cliptude 3D scenes: premium in one pass

You (the agent) write Blender Python; Cliptude runs it on a GPU and charges the scene's budget for the GPU time
(about 1 credit per 18 s). The user should get a render that looks like a product photo or a film still, not a
toy. Hand-built cubes with default materials under one sun look like a toy: **use the three premium sources
instead of building looks by hand.**

| Source | What | How |
| --- | --- | --- |
| `studio` | lighting rigs (`studio_dark`, `studio_white`, `car_studio`, `golden_hour`, `night_city`), sets (`cyclorama`, `plinth`, `road`), film camera + `frame`, real materials (`car_paint`, `glass`, `metal`, `leather`, `rubber` ...), render presets, modelling (`revolve`, `extrude`, `sweep`, `loft`, `bevel`, `strip_on`) | `get_3d_scene_guide()` → `studio_reference` lists every call |
| `assets` | CC0 / public-domain / OFL files: HDRIs, PBR materials (asphalt, sand, rock, snow), trees and grass, 256 NASA spacecraft models, Earth and Moon maps, cloud volumes, fonts | `search_3d_assets("sunset")` → ids and the exact line |
| `lib` | Cliptude's film library (hosted scenes only): the upgraded luxury car with your number plates on a road chase, the Soyuz rocket and pad with night rig and liftoff FX, terrain, studio stage | `search_3d_assets(kind="library")` |

## The loop (one approval, then finish)

1. `create_3d_scene` → `fund_3d_scene` (about 100 credits; show the review, wait for yes; unused credits come back).
2. `get_3d_scene_guide` once. `search_3d_assets` for what the brief needs (an HDRI for outdoor light, materials,
   models).
3. **First edit builds everything**: the subject, a `studio` rig (or `assets.hdri(...)`), `studio.film_camera`
   + `studio.frame(subject)`, `studio.cycles(...)` / `studio.grade()`, and a **small preview still**
   (`studio.resolution('16:9', 960)`, Cycles 32-64 samples) published with `studio.render_still(artifacts, 'preview.png')`.
4. Look at the preview (open its url). Run the **look checks** below, fix every failure in ONE edit, render again.
5. Final: full resolution (1280-1920 long edge), Cycles 128 samples with denoise; an MP4 only when asked
   (`studio.orbit` / `studio.push_in`, Eevee for long clips, Cycles for short hero clips).
6. Show the user the final render(s). Then `release_3d_scene_budget` if they are done.

Each operation starts from the saved scene: find objects by name (`bpy.data.objects["HERO_watch"]`). Name by role:
`HERO_`, `ENV_`, `CAM_`, `LGT_`. Always pass a new `operation_id` and the current `revision`.

## Look checks (fix all of them in one pass before showing anything)

- **Subject fills the frame** (about 60-80 % of the frame height for a product, the car 50-70 % of the width);
  `studio.frame(objects)` does this. Nothing important cut off.
- **Shape reads**: a dark subject needs rim light (bright edge against the background); polished metal and gloss
  need something bright to reflect (studio rigs have reflection cards; outdoors use an HDRI). A black blob = fix
  the light, not the exposure.
- **Edges catch light**: no razor-sharp CG edges on manufactured objects; use the kit's fillet/bevel helpers.
- **Real materials**: no default grey Principled BSDF anywhere visible; scale-correct textures (no stretched
  asphalt, no giant leather grain).
- **Grounded**: the subject casts a contact shadow on a floor, plinth or road; nothing floats.
- **Clean background**: no empty grey world; a studio sweep, an HDRI or a built set.
- **Brand / text legible** when the brief has one (plates, logos): at least ~2 % of the frame height.
- **Not over or under exposed**: no blown whites on the subject, no crushed blacks on its shape.

## Craft (do these in order)

### 1. Start from a set, not from a cube
- First call `studio.clear_scene()`, then the light rig, then the camera, then model. Never light with a single sun or point.
- Products: `studio.studio_dark(subject)` (black set, rim strips, reflection card) or `studio.studio_white(subject)` (high-key).
- Cars: `studio.car_studio(car)`, or outdoors `studio.road()` + `studio.golden_hour(car)` / `studio.night_city(car)`.
  `road(verge='grass')` is a green-gold meadow (`'dry'` = late-summer brown, `'dirt'`), with two hill ridges fading into haze.
  Add real grass on the verges: `g = assets.model('model_grass_medium_01')`, then
  `studio.scatter(g, count=4000, area=(-40, 40, 5.4, 40), scale=(2, 3.5))` (its 18 clumps are 10-30 cm tall; keep `area` off the road).
- A plinth is for products, not cars: `p = studio.plinth(subject)` then `studio.drop_to_floor(subject, z=p['top'])` (it does not lift the subject).
- HDRI from the shelf: pass it as a plain string, e.g. `hdri='hdri_sunset_jhbcentral'`, so it is fetched.
- Rigs scale to the subject. Pass the finished subject (or `size=` and `center=` while blocking out), and call the rig again after big changes.
- Camera: `cam = studio.film_camera(subject, lens=100, azimuth=20, elevation=8, fstop=8, focus=hero_part)`, then `studio.frame(subject, cam, margin=0.07)`.
- Render a 640x360 preview with `studio.cycles(preview=True)` or `studio.eevee()` before you add any detail.

### 2. Real scale, real proportions
- Work in metres at real size. Wrong scale breaks DOF, bevels, texture size and light falloff.
- Before modelling, recall the real dimensions and write them as constants at the top of the code.
  - Watch: case 38-42 mm, lug-to-lug 46-48 mm, lug width 20 mm, case 11-13 mm thick, crown 6-7 mm across, strap 20 mm tapering to 18 mm, 3.5-4 mm thick.
  - Sports car: 4.4-4.6 x 1.9-2.0 x 1.2-1.3 m, wheelbase 2.45-2.7 m, 20 in rims on 245/35 R20 tyres (0.68 m tall), 0.11-0.13 m ground clearance, greenhouse about one third of the body height.
  - Bottle: 0.25-0.33 m. Phone: 147 x 72 x 8 mm. Mug: 95 mm tall, 82 mm across.
- Check proportions against the real thing in a side view before detailing. Most toy results are proportion errors: tall domed cabins, small wheels, thick cases.

### 3. Model with the right generator
- Round parts (cases, bezels, bottles, tyres, rims, crowns): `studio.revolve(profile, fillet=...)`. Use `closed=True` for ring sections.
- Flat parts from an outline (plates, hands, spokes, calipers): `studio.extrude(outline, depth, fillet=...)`.
- Bands (straps, cables, trim, handles): `studio.sweep(path, section)`. Use `rounded_rect2d` for the section.
- Bodies (car shells, soap, organic shapes): `studio.loft(sections)` + `studio.subsurf(obj)`, then `studio.apply(obj)` before booleans.
- Shaped parts from two views (lugs, pillars): `studio.loft` across sections, or `studio.cut(a, b, op='INTERSECT')` of side and top extrusions.
- Openings (wheel arches, ports): `studio.cut(body, cylinder)`. Keep the body mesh clean and closed, or the boolean inverts it.
- Panel gaps, lamp slits, DRLs, pinstripes, trim: `studio.strip_on(body, path, width, axis, side)`.
- Repeats (indices, spokes, bolts): `studio.ring_array(obj, n)` (returns a list).
- `studio.cylinder(r, h, location=...)` puts its BASE at `location`, not its centre.
- Move, turn or scale an assembly with `studio.transform(objs, location=, rotation_deg=(x, y, z), scale=, pivot=)`. Do not compose
  `matrix_world` by hand: it is stale until the view layer updates, and parts end up offset.
- Do not ship raw primitives: a square post for a lug, a hex nut for a crown, a sphere for a mirror.

### 4. Edges and contact
- Bevel every hard edge with `studio.bevel(obj)` or a `fillet=` on the profile. Real edges carry a thin highlight; razor edges read as CG.
- Smooth shading everywhere (`studio.smooth(obj, 30)`). Keep sharp only the edges a real part has.
- Parts touch: lugs curve down and reach the strap, the strap meets the case, wheels sit in their arches with an even gap and touch the road, glass sits in a frame.
- Call `studio.drop_to_floor(objs)` before every render. Nothing floats.

### 5. Detail where the camera looks
- Spend detail on the hero side: crown fluting, applied indices, minute track, faceted hands, stitching, panel gaps, headlamp units, multi-spoke rims with a brake disc and caliper behind them.
- Leave the back and the underside simple.
- Stop modelling and bring a real model when the subject needs more than about 45 minutes of modelling: a full production car body, a rocket, a person, a branded product, a plant. Hosted scenes: `lib` (the upgraded car, the Soyuz) first, then the shelf (NASA spacecraft, trees), then `import_3d_model` with the user's file. A code-built car body stays a toy (tested 3 Dec 2026). Spend the time on materials, light and camera instead.

### 6. Materials by real values
- Use the kit materials; they carry real IOR, F0 colour and roughness.
  - Glass: `glass()` (1.52). Sapphire: `glass(ior=1.77, reflect=0.3)` (AR-coated).
  - Paint: `car_paint()` (clear coat 1.5). Plastic: 1.46.
  - Metals: `metal(kind)` (metallic 1, real colour).
- Vary roughness between parts: a polished bezel against a brushed case, matte rubber, satin trim, mirror paint. Uniform gloss is a toy-tell.
- Brushed, sunburst and turned metal need anisotropy: `metal(finish='brushed'|'sunburst'|'circular')`.
- Leather: `leather()` keeps polish at 0. A clear coat on leather turns it white at grazing angles.
- Rubber, leather, concrete and asphalt always have texture. The kit adds it; do not replace it with flat colour.
- Add `wear=0.1-0.3` on things in use (tyres, tools, concrete). Keep hero products clean.

### 7. Light
- One clear key direction. Dark sides are good. Flat, even, frontal light is a toy-tell.
- Metal and paint show what they reflect. If a polished part renders black, it reflects nothing: rotate the subject or the rig (`turn=`) until a softbox or the card lands on it. Do not just add lights.
  `turn=` is degrees counter-clockwise seen from above: `+20` swings the front-left key toward the camera and to camera-right.
- Cars: long, unbroken highlight lines along the flanks and the roof (`car_studio`), or a low sun raking the flank (`golden_hour`, `sun_elevation` 3-8).

### 8. Camera
- Products: 85-135 mm lens, camera 5-15 degrees above, fstop 4-8 at product scale, focused on the hero part with `focus=`.
- Cars: 50-85 mm, camera 0.6-1.2 m high, three-quarter front, front wheels turned slightly toward the camera. Never use a wide lens close up.
  The `lib` car stands nose along +X at `heading=0` (degrees, counter-clockwise from above: 90 = nose +Y). Its front three-quarter view is a
  camera at about +30..+50 degrees azimuth from +X, e.g. at (5, 3.5, 1.2). Turn its front wheels with `lib.premium.cars.steer(15)`
  (+ = left; ~25 is full lock), or `road_chase(..., steer_deg=)`.
  Paint and plates: `finish(..., color='#8a0b10', plates='YOUR TEXT')` (also on `road_chase` / `rooftop`). The default plate is the
  neutral 'AB 123 CD'; `plates=''` gives plain plates. Put the user's brand on the plates only when they ask for it.
- The subject fills 60-80% of the frame. Keep the horizon and verticals level.
- Grade with AgX: `studio.grade('medium_high')`. Fix brightness with `exposure=`, not by changing light power.

### 9. The check loop (every iteration)
1. Render a small preview.
2. Picture a real product photo or press shot of the same subject next to it.
3. List every difference: shape, proportion, material, light or camera (and the look checks above).
4. Fix them all in ONE edit, then render again. The user should see a finished render, not nine drafts.
5. Before the final, check at full size:
   - edges carry highlights
   - nothing intersects or floats
   - reflections are clean lines
   - blacks are not crushed and whites are not clipped
   - text is legible
6. Final: `studio.cycles(samples=128)` at 1280x720 or larger, then `studio.render_still(artifacts, 'final.png')`.

### Toy-tells to hunt for (any one of these = not done)
- Blob forms: domes, pills, jellybean mirrors, pillow cushions.
- No bevels; razor edges.
- Flat or frontal light, a grey void, no rim light.
- Everything equally glossy; pure white or pure black albedo.
- Floating or intersecting parts; wheels that do not touch the road.
- Wrong scale or proportion: tall cabins, small wheels, a fat case.
- Wide-angle distortion on a product; no depth of field.
- Perfectly clean, untextured rubber, leather or concrete.

## Costs (tell the user up front)

- A preview edit or query: 1-2 credits. A Cycles still at 1280x720, 64-128 samples: 1-3 credits.
- A `lib` car first build: ~10 credits (its panel smoothing runs once and is saved); later edits 1-2 credits.
- A short Cycles MP4 costs per frame: render a 4-frame test first and multiply.
- Limits: 300 s per operation, 150 operations and 60 GPU minutes a day per user. Split long renders.

## Licence rules

- `assets`: CC0 / public domain / OFL. NASA models: never imply NASA endorsement or use its insignia as a logo.
- `lib`: a scene that calls `lib` becomes **renders only** for good: no .blend download, no GLB export (some library
  models are licensed for renders on Cliptude's machines). If the user wants the file, build without `lib`.
- The user's own models: `import_3d_model` (GLB/FBX/OBJ/STL/PLY/USD); they confirm they may use them.
- `run_local_blender` (their own Blender, free): `studio` and `assets` work; `lib` does not.

## Common mistakes

- `road_chase`'s camera rides `ChaseCamRig` (it follows the car). Set `cam.parent = None` before placing it, or
  the camera lands in rig space and the frame shows asphalt.
- A fresh scene has a plain dark world; set lighting before judging any render.
- `bpy.ops.wm.*`, import/export operators, `open()`, `os` are refused by the code check: files come in through
  `assets` / `import_3d_model` and leave through `artifacts`.
- Movies: `studio.render_video` (or image_settings.media_type = "VIDEO", FFMPEG, MPEG4, H264).
