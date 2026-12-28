"""studio: photo-grade helpers for scene code. Call them as studio.<name>(...). Metres, +Z up. Front of a set is -Y:
the default camera stands at -Y looking toward +Y, backdrops stand behind at +Y. Cars: length along X.
Every call that makes something returns it (a material, object or dict) and re-running a call replaces what it made.
Colours: a '#rrggbb' string is sRGB (what a colour picker shows); a tuple is linear RGB.

START (one call each, then model):
  clear_scene()                                         remove every object, mesh, material, light, camera and world
  studio_dark(subject, ...)  studio_white(subject, ...)  car_studio(subject, ...)  golden_hour(subject, ...)
  night_city(subject, ...)   lighting rigs; see LIGHT
  film_camera(target, lens=85, ...) then frame(objects)  see CAMERA
  cycles(samples=128) | eevee(samples=32);  grade();  resolution('16:9', 1280);  render_still(artifacts, 'x.png')

MATERIALS (each returns a bpy material; pass wear=0..1 for grime/scuffs where it exists):
  car_paint(color, metallic=0.8, flake=0.5, coat_roughness=0.02, flop=0.4)   base coat + flake + mirror clear coat
  glass(tint=(1,1,1), ior=1.52, roughness=0.0, thin=False, absorb=0.0, reflect=1.0)  thin=True for single-sheet
        windows; reflect=0.25 for anti-reflective coated glass (watch crystals, lenses);
        thick glass (solidified/closed meshes) refracts; absorb>0 deepens the tint with thickness; sapphire ior=1.77
  rubber(color=(0.018,0.018,0.02), roughness=0.62, wear=0)          tyres, seals, grips
  metal(kind='steel', finish='polished'|'satin'|'brushed'|'sunburst'|'circular', brush_axis='X', color=None,
        roughness=None, wear=0)   kinds: steel, aluminium, chrome, gold, rose_gold, silver, titanium, copper, brass,
        black_chrome, gunmetal; 'brushed' grains along brush_axis (X/Y/Z, object space), 'circular' = concentric
        (caseback, crown top), 'sunburst' = radial lines (watch dials; pass color for a tinted dial)
  leather(color='#5a3420', roughness=0.5, grain_mm=1.0, polish=0, sheen=0.02, wear=0)   pebble grain, soft
        capped sheen (0.02; 0.04 reads waxed); polish>0 = patent coat
  plastic(color, finish='matte'|'satin'|'gloss', texture=0.5, wear=0)
  ceramic(color='#f2f0ea', glaze='gloss'|'matte')
  fabric(color, weave_mm=0.8, sheen=0.6)
  concrete(color='#8a8780', scale=1.0, wear=0.3)   asphalt(color='#2c2c2e', wet=0.0, scale=1.0)
  paint(color, roughness=0.35)                      plain painted surface / printed marks / dial text
  emissive(color=None, strength=10, kind='led'|'headlight'|'tail'|'amber'|'warm'|'neon', lens=True)
  add_wear(material, amount=0.3)                    grime in crevices + smudged roughness on any kit material
  assign(obj_or_objs, material, slot=None)          set (or append) the material

LIGHT (each sets the world and its lights, scaled to the subject; subject = object(s) or None with size/center):
  studio_dark(subject, size=None, center=None, stage=True, key=1.0, rim=1.0, glow=1.0, turn=0, hdri=None,
              hdri_strength=1.0, hdri_rotation=0)   black set: big soft key front-left, two tall rim strips behind
              for long edge highlights, a reflection card above the camera (polished metal reads bright, not
              black), a top light, a glow pool on the backdrop, dark satin sweep
  studio_white(subject, ..., stage=True)              high-key: white sweep, huge top + side softboxes, soft shadow
  car_studio(subject, ..., stage=True, floor='gloss') overhead softbox the length of the car + side strip lights for
              long reflection lines on paint, dark glossy floor
  golden_hour(subject, sun_elevation=5, sun_azimuth=120, ..., warmth=1.0)  physical sky + low warm sun + cool sky fill;
              azimuth 0 = sun behind the subject (backlight), 90 = from +X, 180 = from behind the camera
  night_city(subject, ..., bokeh=True)                 blue-hour world, warm street-light key, cool rim, far city
              lights (bokeh with a long lens and DOF)
  turn= (degrees) spins the whole rig about the subject, counter-clockwise seen from above: with the camera at -Y,
  turn=+20 swings the front-left key toward the camera and camera-right, turn=-20 toward the back-left (darker
  front). If a polished part renders black, turn in steps of 15-20 and look again.
  Every rig: hdri='hdri_sunset_jhbcentral' (a shelf id from search_3d_assets; written as a plain string in your
  code so it is fetched) lights the scene and reflections with that image instead of the built-in environment;
  hdri_strength, hdri_rotation (degrees); hdri_background=False keeps the camera seeing the set, not the HDRI. An id
  that is not on the shelf falls back to the procedural world. Returns {'lights': [...], 'world': world, 'stage': obj or None, 'center': Vector, 'size': float}.

STAGES:
  cyclorama(subject=None, size=None, color='#0d0d0f', finish='satin', center=None)  floor sweeping up into a wall
        behind (+Y), no visible horizon; finish 'matte'|'satin'|'gloss'|'mirror'
  plinth(subject=None, shape='round'|'square'|'stepped', radius=None, height=None, material=None)  pedestal under the
        subject; returns the object, its top height is obj['top']; then drop_to_floor(subject, z=obj['top']).
        The default material matches the rig already in the scene (charcoal satin-matte under studio_dark /
        car_studio / night_city, warm light grey under studio_white): a glossy top mirrors the rig's top light as a
        white ellipse, a fully matte black one vanishes into the set
  floor(size=40, material=None, z=0)                plain big floor plane
  shadow_catcher(size=20, z=0)                      invisible ground that only keeps shadows (Cycles), for HDRI plates
  road(length=400, width=7.4, axis='X', lines=True, verge='grass', hills=True, posts=True)  asphalt road with paint
        lines, gravel shoulders, a verge ('grass' = green-gold meadow, 'dry' = summer-dry grass, 'dirt', None) and
        far hills fading into the sky haze: a place for a car shot. For real grass blades on the near verge,
        scatter() the shelf's model_grass_medium_01 (9 clump variants) along it, avoiding the road

CAMERA:
  film_camera(target=(0,0,0), lens=85, distance=None, azimuth=-30, elevation=8, location=None, fstop=None,
              focus=None, sensor=36, name='CAM_main')   camera aimed by track-to at an empty at `target` (a point or objects);
              azimuth 0 = from the front (-Y), negative = from the left; distance None = frame the target objects;
              fstop sets DOF (products 4-8 at this scale, cars 5.6-8), focused on focus= (point/objects: the dial,
              the badge) or the target. Becomes the scene camera.
  frame(objects, camera=None, margin=0.08)          move the camera along its view line so `objects` fill the frame
                                                     (current resolution) with `margin` on each side
  orbit(camera, degrees=30, start=1, end=120)       eased orbit about the target
  push_in(camera, amount=0.2, start=1, end=120)     eased move toward the target (fraction of distance)
  dolly(camera, offset=(1,0,0), start=1, end=120)   eased slide of camera and target together (truck/track)

RENDER:
  cycles(samples=128, denoise=True, gpu=True, motion_blur=False, preview=False)   preview=True: 32 samples, fewer bounces
  eevee(samples=32)                                  fast preview / animation
  grade(look='medium_high', exposure=0.0)            AgX + look ('base','punchy','medium_high','high','soft'), exposure
  resolution(aspect='16:9', long_edge=1280)         '16:9' | '9:16' | '1:1' | '4:5' | '4:3' | '21:9'
  render_still(artifacts, name='still.png')         renders the scene camera to a published PNG/JPEG; returns the path
  render_video(artifacts, name='clip.mp4', start=None, end=None, fps=None)   H.264 MP4 of the frame range

MODELLING (objects in metres; every function returns the new object):
  revolve(profile, segments=96, name='HERO_part', material=None, fillet=0.0, closed=False, location=(0,0,0))
        lathe a list of (radius, z) points around Z: bottles, watch cases, bezels, crowns, wheels, tyres.
        fillet rounds every profile corner by that radius (m) -> crisp-but-soft edges; closed=True for ring
        sections that never touch the axis (bezels, tyres)
  extrude(outline, depth, name='HERO_part', material=None, fillet=0.0, bevel=0.0, location=(0,0,0))
        a closed 2D outline [(x,y), ...] in XY pushed up Z by depth: lugs (side profile), plates, logos, flutes
  sweep(path, section, name='HERO_part', material=None, closed=False, up=(0,0,1), scale=None)  a closed 2D section
        [(x,y)...] moved along a 3D path of points: straps, cables, trims, handles, tubes. At each point the
        section's y runs along `up` (kept perpendicular to the path) and its x along path-direction x up (the side).
        A strap lying flat along X: path in XZ, up=(0,0,1), section rounded_rect2d(width_y, thickness_z) -> x = the
        strap's width (across, along Y), y = its thickness. scale = per-point taper factors
  loft(sections, name='HERO_part', material=None, cap=True)   skin through rings of 3D points (same count each):
        car bodies, soap bars, organic forms; then subsurf()
  rounded_box(size=(x,y,z), radius=0.002, location=(0,0,0), name, material)    box with real rounded edges
  cylinder(radius, depth, fillet=0.0, segments=64, location=(0,0,0), name, material)   upright along +Z; its BASE sits
        at location (it grows up by depth, it is not centred): a dial 0.4 mm thick on a case top at z is
        cylinder(r, 0.0004, location=(0, 0, z))
  fillet2d(points, radius, closed=True, steps=6)    round the corners of a 2D outline/profile (used by the above)
  circle2d(radius, n=64), rounded_rect2d(w, h, r), fluted2d(radius, flutes=24, depth=0.06)  2D outlines
  text(body, size=0.01, depth=0.0002, location, rotation, material, align='CENTER', name)  3D lettering (default font)
  bevel(obj, width=None, segments=3, angle=30, harden=True)   bevel modifier + weighted normals: never leave a hard
                                                     edge razor sharp; width None = 1.5% of the object's smallest side
  smooth(obj, angle=30)                             smooth shading, edges sharper than `angle` stay crisp
  subsurf(obj, levels=2)   solidify(obj, thickness, offset=-1.0)   mirror(obj, axis='X')
  cut(obj, cutter, keep=False, op='DIFFERENCE')     boolean (DIFFERENCE | INTERSECT | UNION), applied
  strip_on(target, path, width=0.004, axis='Z', side=1, offset=0.0015, material, name)  ribbon ray-cast onto a
        surface along a path: panel gaps, shut lines, lamp slits, DRLs, pinstripes
  apply(obj)                                         bake the modifier stack into the mesh
  ring_array(obj, count, axis='Z', center=(0,0,0))  copies of obj spun around an axis (indices, spokes, bolts);
        returns a LIST [obj, copy1, ...] (the one exception to "returns the new object"); move them together with
        transform(list, ...) or parent(list, root)
  transform(objs, location=None, rotation_deg=None, scale=None, pivot=None)  move / turn / scale objects TOGETHER
        as one assembly about `pivot` (default: their bounds centre). Use it instead of composing matrix_world by
        hand: a matrix_world read right after setting location/rotation is stale until the scene updates, which
        silently drops parts at the origin
  scatter(source, count=200, area=(-10, 10, -10, 10), avoid=None, scale=(0.8, 1.2), seed=1, z=0.0, name='SCATTER')
        many cheap copies (instances) of a model or of the variants under its parent (grass clumps, rocks, trees),
        random position, turn and size inside area (xmin, xmax, ymin, ymax); avoid = list of (xmin, xmax, ymin,
        ymax) boxes to keep clear (the road, the car). The source is hidden. Returns the list of instances
  drop_to_floor(objs, z=0.0)                         move objs together so their lowest point sits on z
  look_at(obj, target)                               point an object's -Z (cameras, lights) at a point
  bounds(objs) -> (center, size, lo, hi)             world bounding box of objects (Vectors)
  parent(children, parent_obj)                       parent keeping world transforms

CRAFT (dict) holds the rules to reach photo quality; read it before modelling.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

CRAFT = {
    'start': [
        "Order: clear_scene(); light rig (studio_dark / studio_white / car_studio / golden_hour / night_city) with stage; "
        "film_camera(...) + frame(...); then model. Render a 640x360 preview before any detail work.",
        "Work in real metres. A watch case is 0.040 m, a phone 0.147 m, a bottle 0.25 m, a sports car 4.5 m long. "
        "Wrong scale breaks DOF, bevels, texture sizes and light falloff.",
    ],
    'model': [
        "Recall the real object's dimensions before modelling and write them as constants (watch: case 40 mm, "
        "lug-to-lug 47-48 mm, lug width 20 mm, case 11-13 mm thick, crown 6-7 mm; car: 4.5 x 1.95 x 1.25 m, wheelbase "
        "2.45-2.7 m, 20 in wheels, ground clearance 0.11-0.13 m).",
        "Build round parts with revolve(profile, fillet=...), flat parts with extrude(outline, fillet=...), bands and "
        "straps with sweep(path, section), organic bodies with loft(...) + subsurf + apply, openings with cut(...), "
        "panel gaps / lamp slits / trim with strip_on(body, path, ...). Never ship a raw primitive.",
        "Bevel every hard edge: bevel(obj) or fillet the profile. Real edges catch a thin highlight; razor edges read CG.",
        "Parts connect: lugs curve down and reach the strap, the strap meets the case, wheels fill the arches with a "
        "small even gap, glass sits in a frame. Nothing floats; drop_to_floor(objs) before you render.",
        "Put detail where the camera looks: crown fluting, chapter ring, applied indices, strap stitching, panel gaps, "
        "grille mesh, brake discs. Leave the far side simple.",
        "Silhouette first: compare the outline to the real product. Blobs (domes, pills, jellybeans) are the #1 toy-tell.",
        "When the subject needs more than ~45 minutes of modelling (a full car body, a human, a branded product), "
        "import a real model (import_3d_model or the shelf) and spend the time on materials, light and camera.",
    ],
    'materials': [
        "Use the kit materials; they carry real values: glass IOR 1.52 (sapphire 1.77), clear coat 1.5, plastic 1.46, "
        "water 1.33; metals have their real colour and metallic=1.",
        "Not everything is glossy: mix finishes (polished bevel + brushed flank on a watch, matte rubber, satin trim, "
        "mirror paint). Roughness contrast is what reads as real.",
        "Add a little wear (wear=0.1-0.3) on objects in use; keep hero products clean.",
        "Leather keeps polish=0 (a coat turns it white at grazing angles); sapphire/lens glass uses reflect=0.3.",
        "Brushed and sunburst metal need anisotropy: metal(finish='brushed'|'sunburst'|'circular').",
    ],
    'light': [
        "Start from a rig, never from a single sun or point light. Products: studio_dark or studio_white. Cars: "
        "car_studio or golden_hour/night_city with road(). Shelf HDRIs: hdri='hdri_sunset_jhbcentral' as a plain "
        "string in your code so it is fetched.",
        "Metal and paint show what they reflect: keep the rig's softboxes and rim strips, and rotate the set (turn=) or "
        "the subject until long clean highlight lines run along the forms.",
        "One clear key direction; dark sides are good. Flat even light is a toy-tell.",
    ],
    'camera': [
        "Products: 85-135 mm lens, camera 5-15 degrees above the subject, fstop 2.8-5.6 for a soft background. Cars: "
        "50-85 mm from 0.6-1.2 m high, three-quarter front; avoid wide lenses close up (they bloat the nose).",
        "frame(objects, margin=0.08) after modelling; the subject should fill 60-80% of the frame.",
        "Grade with AgX: grade('medium_high'); fix brightness with exposure, not by cranking lights.",
    ],
    'check': [
        "Loop: render a small preview (eevee or cycles(preview=True) at 640x360), picture a real product photo of the "
        "same thing, name the biggest difference (shape, proportion, material, light, camera), fix only that, render again.",
        "Check at full size before the final: edges have highlights, no gaps or intersections, nothing floats, "
        "reflections are clean lines, black is not crushed and whites are not clipped.",
        "Final stills: cycles(samples=128) at 1280x720 or larger with denoise.",
    ],
    'toy_tells': [
        "blob forms: domes, pills, jellybean mirrors, a hex nut for a crown, square posts for lugs",
        "no bevels: razor edges with no highlight",
        "flat or frontal lighting, a grey void, no rim light",
        "everything the same gloss, pure-white or pure-black materials",
        "floating or intersecting parts; wheels not touching the ground",
        "wrong scale or proportions (cabins too tall, wheels too small, case too thick)",
        "wide-angle distortion on a product; no depth of field",
        "noise-free perfect surfaces with no texture at all on rubber, leather, concrete",
    ],
}

_COLL = 'STUDIO_kit'


# =================================================================================================== small helpers
def _rgb(c, default=(0.8, 0.8, 0.8)):
    """'#rrggbb' (sRGB) or (r, g, b) linear -> linear (r, g, b)."""
    if c is None:
        return tuple(default)
    if isinstance(c, str):
        h = c.lstrip('#')
        vals = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in vals)
    return tuple(float(x) for x in c[:3])


def _rgba(c, default=(0.8, 0.8, 0.8)):
    return (*_rgb(c, default), 1.0)


def _coll(name=_COLL):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def _link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def _remove_obj(name):
    o = bpy.data.objects.get(name)
    if o is not None:
        data = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if data is not None and getattr(data, 'users', 1) == 0:
            for pool in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.curves):
                if data.name in pool and pool[data.name] == data:
                    pool.remove(data)
                    break


def _haze_colour():
    """Linear RGB of the horizon haze for the rig in the scene (what far hills fade toward)."""
    return {'golden_hour': (0.85, 0.62, 0.42), 'night_city': (0.035, 0.045, 0.08), 'studio_white': (0.8, 0.8, 0.8)
            }.get(_rig_kind(), (0.55, 0.6, 0.68))


def _rig_kind():
    """Which light rig the scene has ('studio_dark', 'studio_white', ...), or ''."""
    for o in bpy.data.objects:
        if o.get('studio') == 'rig' and o.get('rig_kind'):
            return str(o['rig_kind'])
    return ''


def _remove_tagged(tag):
    for o in [o for o in bpy.data.objects if o.get('studio') == tag]:
        _remove_obj(o.name)


def _objs(x):
    if x is None:
        return []
    if isinstance(x, bpy.types.Object):
        x = [x]
    out = []
    for o in x:
        if isinstance(o, str):
            o = bpy.data.objects.get(o)
        if o is None:
            continue
        out.append(o)
        out += [c for c in o.children_recursive if c not in out]
    return out


def bounds(objs):
    """World-space bounding box of objects (and their children): (center, size, lo, hi) as Vectors."""
    bpy.context.view_layer.update()
    pts = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in _objs(objs):
        if o.type not in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT'}:
            continue
        oe = o.evaluated_get(dg)
        pts += [oe.matrix_world @ Vector(c) for c in oe.bound_box]
    if not pts:
        z = Vector((0, 0, 0))
        return z, Vector((1, 1, 1)), z, z
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (lo + hi) / 2, hi - lo, lo, hi


def _subject(subject, size, center):
    """-> (center, size, floor_z) of a subject or explicit values."""
    if subject is not None and _objs(subject):
        c, d, lo, hi = bounds(subject)
        s = size or max(d.x, d.y, d.z)
        return (Vector(center) if center is not None else c), float(s), lo.z
    s = float(size or 1.0)
    c = Vector(center) if center is not None else Vector((0, 0, s / 2))
    return c, s, c.z - s / 2


# =================================================================================================== node helpers
class _NT:
    """Tiny node-tree builder."""

    def __init__(self, tree):
        self.t, self.n, self.l = tree, tree.nodes, tree.links

    def node(self, kind, **inputs):
        nd = self.n.new(kind)
        for k, v in inputs.items():
            self.set(nd.inputs[k], v)
        return nd

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.l.new(v, sock)
        elif v is not None:
            if isinstance(v, (tuple, list)) and len(v) == 3 and len(sock.default_value) == 4:
                v = (*v, 1.0)
            sock.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        nd = self.n.new('ShaderNodeMath')
        nd.operation = op
        nd.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.set(nd.inputs[i], v)
        return nd.outputs[0]

    def vmath(self, op, a, b=None):
        nd = self.n.new('ShaderNodeVectorMath')
        nd.operation = op
        self.set(nd.inputs[0], a)
        if b is not None:
            self.set(nd.inputs[1], b)
        return nd.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else nd.outputs['Vector']

    def mix(self, fac, a, b, blend='MIX'):
        nd = self.n.new('ShaderNodeMix')
        nd.data_type = 'RGBA'
        nd.blend_type = blend
        self.set(nd.inputs[0], fac)
        self.set(nd.inputs[6], a)
        self.set(nd.inputs[7], b)
        return nd.outputs[2]

    def maprange(self, v, a, b, c=0.0, d=1.0, clamp=True):
        nd = self.n.new('ShaderNodeMapRange')
        nd.clamp = clamp
        self.set(nd.inputs['Value'], v)
        for k, x in zip(('From Min', 'From Max', 'To Min', 'To Max'), (a, b, c, d)):
            nd.inputs[k].default_value = x
        return nd.outputs['Result']

    def mixshader(self, fac, a, b):
        nd = self.n.new('ShaderNodeMixShader')
        self.set(nd.inputs[0], fac)
        self.l.new(a, nd.inputs[1])
        self.l.new(b, nd.inputs[2])
        return nd.outputs[0]

    def coord(self, kind='Object'):
        tc = self.n.get('studio_tc') or self.n.new('ShaderNodeTexCoord')
        tc.name = 'studio_tc'
        return tc.outputs[kind]


def _glossy(nt, roughness=0.3):
    for idn in ('ShaderNodeBsdfGlossy', 'ShaderNodeBsdfAnisotropic'):
        try:
            g = nt.n.new(idn)
            break
        except RuntimeError:
            continue
    g.inputs['Roughness'].default_value = roughness
    g.inputs['Color'].default_value = (1, 1, 1, 1)
    return g


def _material(name, color=(0.8, 0.8, 0.8), roughness=0.5, metallic=0.0, ior=1.5, spec=0.5):
    """Fresh material with one Principled node named 'BSDF'. Re-making a material of the same name replaces its nodes."""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if m.node_tree is None:  # Blender 5 makes node trees itself; setting use_nodes is deprecated
        m.use_nodes = True
    nt = _NT(m.node_tree)
    nt.n.clear()
    out = nt.node('ShaderNodeOutputMaterial')
    out.name = 'OUT'
    b = nt.node('ShaderNodeBsdfPrincipled')
    b.name = 'BSDF'
    b.inputs['Base Color'].default_value = _rgba(color)
    b.inputs['Roughness'].default_value = roughness
    b.inputs['Metallic'].default_value = metallic
    b.inputs['IOR'].default_value = ior
    b.inputs['Specular IOR Level'].default_value = spec
    nt.l.new(b.outputs[0], out.inputs['Surface'])
    m.diffuse_color = _rgba(color)
    m.roughness = roughness
    m.metallic = metallic
    return m, nt, b, out


def add_wear(material, amount=0.3, scale=1.0):
    """Grime in crevices (AO), smudged roughness and faint dust on a kit material. amount 0..1."""
    if not material or amount <= 0:
        return material
    nt = _NT(material.node_tree)
    b = nt.n.get('BSDF')
    if b is None:
        return material
    co = nt.coord('Object')
    nz = nt.node('ShaderNodeTexNoise', Vector=co, Scale=22.0 / scale, Detail=8.0, Roughness=0.62)
    blot = nt.maprange(nz.outputs['Fac'], 0.45, 0.75)
    ao = nt.node('ShaderNodeAmbientOcclusion', Distance=0.004 * scale)
    ao.samples = 8
    crev = nt.math('SUBTRACT', 1.0, ao.outputs['AO'], clamp=True)
    dirt = nt.math('MULTIPLY', nt.math('MAXIMUM', crev, nt.math('MULTIPLY', blot, 0.5)), amount, clamp=True)
    # base colour: darken toward a warm grime colour
    base_sock = b.inputs['Base Color']
    src = base_sock.links[0].from_socket if base_sock.is_linked else tuple(base_sock.default_value)
    grime = nt.mix(dirt, src, (0.035, 0.03, 0.024), blend='MIX')
    nt.set(base_sock, grime)
    # roughness: smudges
    r_sock = b.inputs['Roughness']
    r_src = r_sock.links[0].from_socket if r_sock.is_linked else r_sock.default_value
    r_new = nt.math('ADD', r_src, nt.math('MULTIPLY', blot, 0.22 * amount), clamp=True)
    nt.set(r_sock, r_new)
    return material


# =================================================================================================== materials
def car_paint(color='#7a0a0c', metallic=0.8, flake=0.5, coat_roughness=0.02, flop=0.4, roughness=None, name=None):
    """Automotive paint: base coat (metallic 0 = solid paint), flake sparkle, flop (darker at glancing angles), mirror
    clear coat IOR 1.5, primer-dark back faces."""
    col = _rgb(color)
    base_r = roughness if roughness is not None else (0.28 if metallic > 0.3 else 0.35)
    m, nt, b, out = _material(name or 'MAT_car_paint', col, base_r, metallic, 1.5)
    b.inputs['Coat Weight'].default_value = 1.0
    b.inputs['Coat Roughness'].default_value = coat_roughness
    b.inputs['Coat IOR'].default_value = 1.5
    co = nt.coord('Object')
    vor = nt.node('ShaderNodeTexVoronoi', Vector=co, Scale=2200.0)
    spark = nt.maprange(vor.outputs['Distance'], 0.0, 1.0, 1.0 + 0.10 * flake, 1.0 - 0.10 * flake)
    tinted = nt.mix(1.0, col, spark, blend='MULTIPLY')
    lw = nt.node('ShaderNodeLayerWeight', Blend=0.45)
    fl = nt.maprange(lw.outputs['Facing'], 0.0, 1.0, 1.0, 1.0 - flop * (0.6 + 0.4 * metallic))
    nt.set(b.inputs['Base Color'], nt.mix(1.0, tinted, fl, blend='MULTIPLY'))
    if flake > 0 and metallic > 0.2:
        nm = nt.node('ShaderNodeNormalMap', Strength=0.06 * flake)
        nt.l.new(vor.outputs['Color'], nm.inputs['Color'])
        nt.l.new(nm.outputs[0], b.inputs['Normal'])
    # orange peel on the coat, very faint
    peel = nt.node('ShaderNodeTexNoise', Vector=co, Scale=260.0, Detail=2.0)
    bp = nt.node('ShaderNodeBump', Strength=0.015, Distance=0.0002, Height=peel.outputs['Fac'])
    nt.l.new(bp.outputs[0], b.inputs['Coat Normal'])
    geo = nt.node('ShaderNodeNewGeometry')
    primer = nt.node('ShaderNodeBsdfDiffuse', Color=(0.01, 0.01, 0.011))
    nt.l.new(nt.mixshader(geo.outputs['Backfacing'], b.outputs[0], primer.outputs[0]), out.inputs['Surface'])
    return m


def glass(tint=(1.0, 1.0, 1.0), ior=1.52, roughness=0.0, thin=False, absorb=0.0, reflect=1.0, name=None):
    """Glass. thin=True: single-sheet surfaces (car windows modelled as one face, a crystal plane): reflects by Fresnel
    and lets light through, no refraction. thin=False: closed/solidified meshes refract (Cycles) with tint per surface
    and absorb (per metre, e.g. 20) for thickness-dependent colour. Shadows pass through tinted, so what sits behind
    the glass (a dial, a cabin) stays lit. reflect scales the surface reflection: 1 = bare glass, 0.25 =
    anti-reflective coated (watch sapphire, camera lenses, display glass)."""
    t = _rgb(tint)
    m, nt, b, out = _material(name or ('MAT_glass_thin' if thin else 'MAT_glass'), t, roughness, 0.0, ior,
                              0.5 * reflect)
    b.inputs['Transmission Weight'].default_value = 1.0
    if thin:
        b.inputs['Thin Wall'].default_value = True if isinstance(b.inputs['Thin Wall'].default_value, bool) else 1.0
    lp = nt.node('ShaderNodeLightPath')
    tr = nt.node('ShaderNodeBsdfTransparent', Color=tuple(min(1.0, x * 1.0) for x in t))
    through = nt.math('MAXIMUM', lp.outputs['Is Shadow Ray'], lp.outputs['Is Diffuse Ray'])
    nt.l.new(nt.mixshader(through, b.outputs[0], tr.outputs[0]), out.inputs['Surface'])
    if absorb > 0 and not thin:
        va = nt.node('ShaderNodeVolumeAbsorption', Color=t, Density=float(absorb))
        nt.l.new(va.outputs[0], out.inputs['Volume'])
    try:
        m.surface_render_method = 'DITHERED'
    except (AttributeError, TypeError):
        pass
    try:
        m.use_raytrace_refraction = not thin
    except (AttributeError, TypeError):
        pass
    try:
        m.use_transparent_shadow = True
    except (AttributeError, TypeError):
        pass
    try:
        m.thickness_mode = 'SLAB' if thin else 'SPHERE'
    except (AttributeError, TypeError):
        pass
    m.diffuse_color = (*t, 0.25)
    return m


def rubber(color=(0.018, 0.018, 0.02), roughness=0.62, wear=0.0, name=None):
    """Tyre / seal rubber: dark rough dielectric with micro texture and a slightly glossier worn tread."""
    m, nt, b, out = _material(name or 'MAT_rubber', _rgb(color), roughness, 0.0, 1.52, 0.35)
    co = nt.coord('Object')
    nz = nt.node('ShaderNodeTexNoise', Vector=co, Scale=900.0, Detail=4.0)
    bp = nt.node('ShaderNodeBump', Strength=0.08, Distance=0.0003, Height=nz.outputs['Fac'])
    nt.l.new(bp.outputs[0], b.inputs['Normal'])
    big = nt.node('ShaderNodeTexNoise', Vector=co, Scale=8.0, Detail=3.0)
    nt.set(b.inputs['Roughness'], nt.maprange(big.outputs['Fac'], 0.3, 0.7, roughness - 0.08, roughness + 0.06))
    b.inputs['Sheen Weight'].default_value = 0.08
    return add_wear(m, wear) if wear else m


_METALS = {  # linear F0 colours of real metals, default roughness for 'polished'
    'steel': ((0.62, 0.61, 0.59), 0.06), 'stainless': ((0.62, 0.61, 0.59), 0.06),
    'aluminium': ((0.91, 0.92, 0.92), 0.08), 'aluminum': ((0.91, 0.92, 0.92), 0.08),
    'chrome': ((0.55, 0.556, 0.554), 0.015), 'gold': ((1.0, 0.72, 0.30), 0.06),
    'rose_gold': ((0.97, 0.62, 0.48), 0.06), 'silver': ((0.97, 0.96, 0.91), 0.05),
    'titanium': ((0.54, 0.50, 0.45), 0.12), 'copper': ((0.95, 0.64, 0.54), 0.07),
    'brass': ((0.91, 0.76, 0.42), 0.08), 'black_chrome': ((0.10, 0.10, 0.11), 0.03),
    'gunmetal': ((0.20, 0.20, 0.21), 0.15),
}


def metal(kind='steel', finish='polished', brush_axis='X', color=None, roughness=None, wear=0.0, name=None):
    """Real metal (metallic=1, real F0 colour). finish: 'polished' | 'satin' | 'brushed' (grain along brush_axis in
    object space) | 'circular' (concentric grain about object Z) | 'sunburst' (radial grain from object Z: dials).
    color overrides the metal colour (tinted dials, anodised parts)."""
    base, pr = _METALS.get(kind, _METALS['steel'])
    col = _rgb(color) if color is not None else base
    rough = roughness if roughness is not None else {'polished': pr, 'satin': 0.22, 'brushed': 0.26,
                                                     'circular': 0.24, 'sunburst': 0.22}.get(finish, pr)
    m, nt, b, out = _material(name or f'MAT_{kind}_{finish}', col, rough, 1.0, 2.5)
    b.inputs['Specular Tint'].default_value = (1.0, 1.0, 1.0, 1.0)
    co = nt.coord('Object')
    if finish in ('brushed', 'circular', 'sunburst'):
        b.inputs['Anisotropic'].default_value = 0.85
        sep = nt.node('ShaderNodeSeparateXYZ', Vector=co)
        if finish == 'brushed':
            ax = {'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1)}[brush_axis.upper()]
            grain_dir = nt.node('ShaderNodeCombineXYZ', X=ax[0], Y=ax[1], Z=ax[2]).outputs[0]
            # streaks: noise squashed along the grain
            sc = tuple(3.0 if a else 9000.0 for a in ax)
            mp = nt.node('ShaderNodeMapping', Vector=co, Scale=sc)
            streak = nt.node('ShaderNodeTexNoise', Vector=mp.outputs[0], Scale=1.0, Detail=6.0).outputs['Fac']
        else:
            radial = nt.node('ShaderNodeCombineXYZ', X=sep.outputs['X'], Y=sep.outputs['Y'], Z=0.0).outputs[0]
            tang = nt.node('ShaderNodeCombineXYZ', X=nt.math('MULTIPLY', sep.outputs['Y'], -1.0),
                           Y=sep.outputs['X'], Z=0.0).outputs[0]
            grain_dir = radial if finish == 'sunburst' else tang
            r = nt.vmath('LENGTH', radial)
            ang = nt.math('ARCTAN2', sep.outputs['Y'], sep.outputs['X'])
            if finish == 'sunburst':
                key = nt.node('ShaderNodeCombineXYZ', X=nt.math('MULTIPLY', ang, 900.0), Y=nt.math('MULTIPLY', r, 3.0), Z=0.0)
            else:
                key = nt.node('ShaderNodeCombineXYZ', X=nt.math('MULTIPLY', r, 9000.0), Y=nt.math('MULTIPLY', ang, 2.0), Z=0.0)
            streak = nt.node('ShaderNodeTexNoise', Vector=key.outputs[0], Scale=1.0, Detail=4.0).outputs['Fac']
        vt = nt.node('ShaderNodeVectorTransform')
        vt.vector_type, vt.convert_from, vt.convert_to = 'VECTOR', 'OBJECT', 'WORLD'
        nt.set(vt.inputs[0], grain_dir)
        # Blender's anisotropy stretches the highlight along the tangent; brushed metal stretches across the grain
        nt.set(b.inputs['Tangent'], nt.vmath('NORMALIZE', vt.outputs[0]))
        b.inputs['Anisotropic Rotation'].default_value = 0.25
        nt.set(b.inputs['Roughness'], nt.maprange(streak, 0.3, 0.7, rough - 0.07, rough + 0.07))
        bp = nt.node('ShaderNodeBump', Strength=0.02, Distance=0.00002, Height=streak)
        nt.l.new(bp.outputs[0], b.inputs['Normal'])
    else:
        nz = nt.node('ShaderNodeTexNoise', Vector=co, Scale=60.0, Detail=3.0)
        nt.set(b.inputs['Roughness'], nt.maprange(nz.outputs['Fac'], 0.35, 0.65, rough * 0.8, rough * 1.25 + 0.005))
    return add_wear(m, wear) if wear else m


def leather(color='#5a3420', roughness=0.5, grain_mm=1.0, polish=0.0, sheen=0.02, wear=0.0, name=None):
    """Finished leather: pebble grain (Voronoi cells grain_mm across) and creases in the bump, roughness varies with
    the grain, a little sheen. polish 0..1 adds a clear finish coat (patent / polished shoes); keep it 0 for straps
    and bags: any coat turned brown straps white at grazing angles under softboxes (tested, studio_dark)."""
    col = _rgb(color)
    # specular kept low: at grazing angles a 0.5 level turned brown leather white under softboxes (tested)
    m, nt, b, out = _material(name or 'MAT_leather', col, roughness, 0.0, 1.5, 0.05)
    co = nt.coord('Object')
    sc = 1000.0 / max(grain_mm, 0.05)
    vor = nt.node('ShaderNodeTexVoronoi', Vector=co, Scale=sc, Randomness=0.9)
    vor.feature = 'SMOOTH_F1' if 'SMOOTH_F1' in [e.identifier for e in vor.bl_rna.properties['feature'].enum_items] \
        else 'F1'
    crease = nt.node('ShaderNodeTexNoise', Vector=co, Scale=sc * 0.08, Detail=6.0, Roughness=0.6)
    h = nt.math('ADD', nt.math('MULTIPLY', vor.outputs['Distance'], -1.0),
                nt.math('MULTIPLY', crease.outputs['Fac'], 0.5))
    bp = nt.node('ShaderNodeBump', Strength=0.3, Distance=0.00015, Height=h)
    nt.l.new(bp.outputs[0], b.inputs['Normal'])
    nt.set(b.inputs['Roughness'], nt.maprange(vor.outputs['Distance'], 0.0, 0.6, roughness - 0.06, roughness + 0.1))
    var = nt.node('ShaderNodeTexNoise', Vector=co, Scale=sc * 0.02, Detail=4.0)
    nt.set(b.inputs['Base Color'], nt.mix(nt.maprange(var.outputs['Fac'], 0.3, 0.7, 0.0, 0.25), col,
                                          tuple(c * 0.55 for c in col)))
    b.inputs['Coat Weight'].default_value = 0.3 * polish
    b.inputs['Coat Roughness'].default_value = 0.15
    b.inputs['Specular IOR Level'].default_value = 0.0
    # Sheen as a glossy layer capped at ~4% at every angle. Principled specular (even level 0.05) climbs to ~40%
    # at grazing and turned a brown strap white under softboxes (watch test, 128 spp); real grain shadows that.
    gl = _glossy(nt, roughness=max(0.3, roughness - 0.1))
    nt.l.new(bp.outputs[0], gl.inputs['Normal'])
    add = nt.node('ShaderNodeAddShader')
    wgl = nt.node('ShaderNodeMixShader', Fac=sheen)
    wgl.name = 'SHEEN'
    nt.l.new(nt.node('ShaderNodeBsdfTransparent', Color=(0, 0, 0)).outputs[0], wgl.inputs[1])
    nt.l.new(gl.outputs[0], wgl.inputs[2])
    nt.l.new(b.outputs[0], add.inputs[0])
    nt.l.new(wgl.outputs[0], add.inputs[1])
    nt.l.new(add.outputs[0], out.inputs['Surface'])
    return add_wear(m, wear) if wear else m


def plastic(color='#202022', finish='matte', texture=0.5, wear=0.0, name=None):
    """Plastic, IOR 1.46. matte = bead-blasted (fine bump), satin, gloss (with a thin coat)."""
    rough = {'matte': 0.55, 'satin': 0.3, 'gloss': 0.06}.get(finish, 0.4)
    m, nt, b, out = _material(name or f'MAT_plastic_{finish}', _rgb(color), rough, 0.0, 1.46)
    if finish == 'gloss':
        b.inputs['Coat Weight'].default_value = 0.5
        b.inputs['Coat Roughness'].default_value = 0.03
    if texture > 0 and finish != 'gloss':
        co = nt.coord('Object')
        nz = nt.node('ShaderNodeTexNoise', Vector=co, Scale=3000.0, Detail=2.0)
        bp = nt.node('ShaderNodeBump', Strength=0.12 * texture, Distance=0.0001, Height=nz.outputs['Fac'])
        nt.l.new(bp.outputs[0], b.inputs['Normal'])
    return add_wear(m, wear) if wear else m


def ceramic(color='#f2f0ea', glaze='gloss', name=None):
    """Glazed ceramic / porcelain: slightly translucent body under a glass-like glaze coat (matte glaze = satin)."""
    m, nt, b, out = _material(name or f'MAT_ceramic_{glaze}', _rgb(color), 0.35, 0.0, 1.5)
    b.inputs['Subsurface Weight'].default_value = 0.15
    b.inputs['Subsurface Radius'].default_value = (1.0, 0.75, 0.5)
    b.inputs['Subsurface Scale'].default_value = 0.002  # 2 mm: Blender's default 5 cm makes small objects glow
    b.inputs['Coat Weight'].default_value = 1.0 if glaze == 'gloss' else 0.6
    b.inputs['Coat Roughness'].default_value = 0.02 if glaze == 'gloss' else 0.35
    return m


def fabric(color='#3a3f48', weave_mm=0.8, sheen=0.6, name=None):
    """Woven fabric: crossing thread bands in the bump, sheen at grazing angles, rough base."""
    col = _rgb(color)
    m, nt, b, out = _material(name or 'MAT_fabric', col, 0.85, 0.0, 1.45, 0.3)
    co = nt.coord('Object')
    sc = 1000.0 / max(weave_mm, 0.05) / 6.283
    w1 = nt.node('ShaderNodeTexWave', Vector=co, Scale=sc, Distortion=0.5, Detail=1.0)
    w2 = nt.node('ShaderNodeTexWave', Vector=co, Scale=sc, Distortion=0.5, Detail=1.0)
    w1.bands_direction, w2.bands_direction = 'X', 'Y'
    h = nt.math('MAXIMUM', w1.outputs['Fac'], w2.outputs['Fac'])
    bp = nt.node('ShaderNodeBump', Strength=0.35, Distance=0.0002, Height=h)
    nt.l.new(bp.outputs[0], b.inputs['Normal'])
    nt.set(b.inputs['Base Color'], nt.mix(nt.math('MULTIPLY', h, 0.3), tuple(c * 0.8 for c in col), col))
    b.inputs['Sheen Weight'].default_value = sheen
    b.inputs['Sheen Roughness'].default_value = 0.3
    return m


def concrete(color='#8a8780', scale=1.0, wear=0.3, name=None):
    """Concrete: blotchy tone, fine aggregate pits, rough. scale multiplies feature size."""
    col = _rgb(color)
    m, nt, b, out = _material(name or 'MAT_concrete', col, 0.85, 0.0, 1.5, 0.4)
    co = nt.coord('Object')
    nz = nt.node('ShaderNodeTexNoise', Vector=co, Scale=1.2 / scale, Detail=8.0, Roughness=0.6)
    tone = nt.maprange(nz.outputs['Fac'], 0.3, 0.7, 0.0, 1.0)
    nt.set(b.inputs['Base Color'], nt.mix(tone, tuple(c * 0.78 for c in col), tuple(min(1, c * 1.12) for c in col)))
    pits = nt.node('ShaderNodeTexVoronoi', Vector=co, Scale=180.0 / scale)
    pit = nt.maprange(pits.outputs['Distance'], 0.0, 0.12, 1.0, 0.0)
    fine = nt.node('ShaderNodeTexNoise', Vector=co, Scale=400.0 / scale, Detail=3.0)
    h = nt.math('SUBTRACT', fine.outputs['Fac'], nt.math('MULTIPLY', pit, 0.6))
    bp = nt.node('ShaderNodeBump', Strength=0.3, Distance=0.001 * scale, Height=h)
    nt.l.new(bp.outputs[0], b.inputs['Normal'])
    nt.set(b.inputs['Roughness'], nt.maprange(nz.outputs['Fac'], 0.3, 0.7, 0.75, 0.92))
    return add_wear(m, wear, scale=40 * scale) if wear else m


def asphalt(color='#2c2c2e', wet=0.0, scale=1.0, name=None):
    """Road asphalt: dark binder with light aggregate speckle, tar patches, rough; wet 0..1 adds glossy damp patches."""
    col = _rgb(color)
    m, nt, b, out = _material(name or 'MAT_asphalt', col, 0.82, 0.0, 1.5, 0.45)
    co = nt.coord('Object')
    agg = nt.node('ShaderNodeTexVoronoi', Vector=co, Scale=260.0 / scale, Randomness=1.0)
    stone = nt.maprange(agg.outputs['Distance'], 0.0, 0.35, 1.0, 0.0)
    rnd = nt.node('ShaderNodeSeparateColor', Color=agg.outputs['Color']).outputs[0]
    speck = nt.math('MULTIPLY', stone, nt.maprange(rnd, 0.5, 1.0, 0.0, 1.0))
    patch = nt.node('ShaderNodeTexNoise', Vector=co, Scale=0.35 / scale, Detail=6.0, Roughness=0.65)
    tone = nt.maprange(patch.outputs['Fac'], 0.35, 0.7, 0.0, 1.0)
    base = nt.mix(tone, tuple(c * 0.7 for c in col), tuple(min(1, c * 1.25) for c in col))
    nt.set(b.inputs['Base Color'], nt.mix(nt.math('MULTIPLY', speck, 0.6), base, tuple(min(1, c * 2.4) for c in col)))
    h = nt.math('ADD', stone, nt.math('MULTIPLY', patch.outputs['Fac'], 0.2))
    bp = nt.node('ShaderNodeBump', Strength=0.35, Distance=0.002 * scale, Height=h)
    nt.l.new(bp.outputs[0], b.inputs['Normal'])
    r = nt.maprange(patch.outputs['Fac'], 0.3, 0.7, 0.72, 0.9)
    if wet > 0:
        damp = nt.maprange(patch.outputs['Fac'], 0.6 - 0.25 * wet, 0.65 - 0.25 * wet, 0.0, 1.0)
        r = nt.math('SUBTRACT', r, nt.math('MULTIPLY', damp, 0.75 * wet), clamp=True)
    nt.set(b.inputs['Roughness'], r)
    return m


def paint(color='#e8e6e0', roughness=0.35, name=None):
    """Plain painted / printed surface (road lines, dial printing, painted metal)."""
    m, nt, b, out = _material(name or 'MAT_paint', _rgb(color), roughness, 0.0, 1.5)
    return m


_TEMPS = {'led': 6200, 'headlight': 5800, 'warm': 2800, 'sodium': 2100, 'neon': None, 'tail': None, 'amber': None}


def emissive(color=None, strength=10.0, kind='led', lens=True, name=None):
    """Light-emitting surface. kind picks a colour if color is None: led/headlight (cool white), warm, sodium,
    tail (red), amber, neon (needs color). lens=True puts a glossy clear layer over it (lamp units)."""
    if color is None:
        color = {'tail': (1.0, 0.02, 0.01), 'amber': (1.0, 0.35, 0.0), 'neon': (1.0, 0.1, 0.5)}.get(kind)
    m, nt, b, out = _material(name or f'MAT_light_{kind}', (0.02, 0.02, 0.02), 0.05, 0.0, 1.5)
    if color is None:
        bb = nt.node('ShaderNodeBlackbody', Temperature=float(_TEMPS.get(kind) or 6000))
        nt.l.new(bb.outputs[0], b.inputs['Emission Color'])
    else:
        b.inputs['Emission Color'].default_value = _rgba(color)
    b.inputs['Emission Strength'].default_value = strength
    if lens:
        b.inputs['Coat Weight'].default_value = 1.0
        b.inputs['Coat Roughness'].default_value = 0.0
    return m


def assign(objs, material, slot=None):
    """Set material on object(s): replaces all slots (slot=None) or a given slot index (appended if missing)."""
    for o in ([objs] if isinstance(objs, bpy.types.Object) else objs):
        if o.data is None or not hasattr(o.data, 'materials'):
            continue
        if slot is None:
            o.data.materials.clear()
            o.data.materials.append(material)
        else:
            while len(o.data.materials) <= slot:
                o.data.materials.append(material)
            o.data.materials[slot] = material
    return material


# =================================================================================================== world + lights
def _shelf():
    """The operation's asset shelf (`assets`, put into this module by the runner), or None (tests, no shelf)."""
    try:
        return assets  # noqa: F821  (injected by the runner)
    except NameError:
        return None


def _hdri_image(hdri):
    """A shelf id ('hdri_sunset_jhbcentral') or a bpy image -> the image; anything else -> None."""
    if not hdri:
        return None
    if isinstance(hdri, bpy.types.Image):
        return hdri
    sh = _shelf()
    if sh is not None:
        try:
            if hdri in sh.ids():
                return sh.image(hdri)
        except Exception:  # noqa: BLE001  shelf missing the id -> fall back below
            pass
    # no file paths: HDRIs come from the shelf (ids) or as a bpy image, so the kit never opens files the scene
    # code names (same rule as the code check)
    return None  # unknown id: the rig keeps its procedural world


def _world(name, top, horizon, bottom, strength=1.0, hdri=None, hdri_strength=1.0, hdri_rotation=0.0,
           hdri_background=True, camera_bg=None):
    """World: a vertical gradient (or an HDRI). camera_bg: colour the camera sees instead (lighting unchanged)."""
    img = _hdri_image(hdri)
    hdri = img
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    if w.node_tree is None:  # Blender 5 makes node trees itself; setting use_nodes is deprecated
        w.use_nodes = True
    nt = _NT(w.node_tree)
    nt.n.clear()
    out = nt.node('ShaderNodeOutputWorld')
    bg = nt.node('ShaderNodeBackground', Strength=1.0)
    gen = nt.node('ShaderNodeTexCoord').outputs['Generated']
    if hdri:
        mp = nt.node('ShaderNodeMapping', Vector=gen, Rotation=(0.0, 0.0, math.radians(hdri_rotation)))
        env = nt.node('ShaderNodeTexEnvironment', Vector=mp.outputs[0])
        env.image = img
        col = nt.mix(1.0, env.outputs['Color'], (hdri_strength,) * 3, blend='MULTIPLY')
        if not hdri_background:
            camera_bg = camera_bg or horizon
    else:
        z = nt.node('ShaderNodeSeparateXYZ', Vector=gen).outputs['Z']
        up = nt.maprange(z, 0.0, 0.7)
        dn = nt.maprange(z, 0.0, -0.25)
        col = nt.mix(dn, nt.mix(up, tuple(c * strength for c in horizon), tuple(c * strength for c in top)),
                     tuple(c * strength for c in bottom))
    if camera_bg is not None:
        lp = nt.node('ShaderNodeLightPath')
        col = nt.mix(lp.outputs['Is Camera Ray'], col, _rgb(camera_bg))
    nt.set(bg.inputs['Color'], col)
    nt.l.new(bg.outputs[0], out.inputs['Surface'])
    bpy.context.scene.world = w
    return w


def _rig_root(tag, center, turn):
    _remove_tagged(tag)
    root = bpy.data.objects.new(f'LGT_{tag}', None)
    root['studio'] = tag
    root.empty_display_size = 0.2
    _link(root, _coll())
    root.location = center
    root.rotation_euler = (0.0, 0.0, math.radians(turn))
    return root


def _light(root, tag, name, kind, loc, target, energy, color=(1, 1, 1), size=(1.0, 1.0), spread=180.0, temp=None,
           camera=False, spot=(60.0, 1.0)):
    """A light in the rig's local frame (relative to root), aimed at local `target`."""
    ld = bpy.data.lights.new(f'LGT_{name}', kind)
    ld.energy = float(energy)
    ld.color = _rgb(color)
    if temp and hasattr(ld, 'use_temperature'):
        ld.use_temperature = True
        ld.temperature = float(temp)
    if kind == 'AREA':
        ld.shape = 'RECTANGLE'
        ld.size, ld.size_y = float(size[0]), float(size[1])
        ld.spread = math.radians(spread)
    elif kind == 'SPOT':
        ld.spot_size = math.radians(spot[0])
        ld.spot_blend = spot[1]
        ld.shadow_soft_size = float(size[0])
    elif kind == 'POINT':
        ld.shadow_soft_size = float(size[0])
    elif kind == 'SUN':
        ld.angle = math.radians(size[0])
    o = bpy.data.objects.new(f'LGT_{name}', ld)
    o['studio'] = tag
    _link(o, _coll())
    o.parent = root
    o.location = Vector(loc)
    d = Vector(target) - Vector(loc)
    if d.length > 1e-9:
        o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    try:
        o.visible_camera = bool(camera)
    except AttributeError:
        pass
    return o


def _spare(lights, objs, name='LL_spare'):
    """Light linking: `lights` do not light (or reflect in) `objs` - keeps rim/strip lights off the floor."""
    objs = [o for o in objs if o is not None]
    if not objs:
        return
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    for o in list(c.objects):
        c.objects.unlink(o)
    for o in objs:
        c.objects.link(o)
    for co in c.collection_objects:
        co.light_linking.link_state = 'EXCLUDE'
    for lo in lights:
        try:
            lo.light_linking.receiver_collection = c
        except AttributeError:
            pass


def _P(E, d):
    """Watts for an area/spot light giving roughly irradiance E (sun-strength units) at distance d."""
    return E * math.pi * d * d


def studio_dark(subject=None, size=None, center=None, stage=True, key=1.0, rim=1.0, glow=1.0, turn=0.0,
                hdri=None, hdri_strength=1.0, hdri_rotation=0.0, hdri_background=False, color='#141417'):
    """Dark product studio: large soft key front-left and high, two tall rim strips behind left/right for long edge
    highlights, an overhead card (reflections), a soft fill card front-right, a glow pool on the backdrop, near-black
    surround with a faint gradient for metals to reflect. stage=True adds a dark satin cyclorama."""
    c, s, fz = _subject(subject, size, center)
    tag = 'rig'
    root = _rig_root(tag, c, turn)
    root['rig_kind'] = 'studio_dark'
    _retint_plinth('studio_dark')
    L = []
    d = 2.6 * s
    L.append(_light(root, tag, 'key', 'AREA', (-1.6 * s, -1.9 * s, 1.5 * s), (0, 0, 0), _P(3.2 * key, d),
                    size=(1.6 * s, 1.1 * s), temp=5600, spread=120))
    L.append(_light(root, tag, 'fill', 'AREA', (2.2 * s, -1.6 * s, 0.4 * s), (0, 0, 0), _P(0.35 * key, 2.7 * s),
                    size=(1.4 * s, 1.4 * s), temp=6200))
    for side in (-1, 1):
        rl = _light(root, tag, f'rim_{"L" if side < 0 else "R"}', 'AREA', (side * 1.4 * s, 1.4 * s, 1.0 * s),
                    (0, 0, 0.15 * s), _P(5.0 * rim, 2.2 * s), size=(0.12 * s, 2.0 * s), temp=7000, spread=35)
        L.append(rl)
        L.append(_light(root, tag, f'kick_{"L" if side < 0 else "R"}', 'AREA', (side * 1.6 * s, 1.0 * s, 0.35 * s),
                        (0, 0, 0.1 * s), _P(0.8 * rim, 1.9 * s), size=(0.3 * s, 0.6 * s), temp=7000, spread=30))
    L.append(_light(root, tag, 'top', 'AREA', (0, -0.3 * s, 2.0 * s), (0, 0, 0), _P(1.1 * key, 2.0 * s),
                    size=(1.8 * s, 0.9 * s), temp=5800))
    # high (55 deg) so flat glass facing the camera does not mirror it, curved polished metal still does
    card = _light(root, tag, 'card', 'AREA', (0.3 * s, -1.7 * s, 2.4 * s), (0, 0, 0), _P(0.8 * key, 2.95 * s),
                  size=(2.6 * s, 0.9 * s), temp=6000, spread=60)
    card.visible_diffuse = False  # reflection-only: a soft bright band in polished metal, dials and glass
    L.append(card)
    L.append(_light(root, tag, 'glow', 'SPOT', (0, -0.2 * s, 2.6 * s), (0, 3.2 * s, (fz - c.z) + 0.5 * s),
                    _P(30.0 * glow, 4.0 * s), size=(0.6 * s,), spot=(50.0, 1.0), temp=4800))
    w = _world('WORLD_studio_dark', (0.018, 0.018, 0.02), (0.006, 0.006, 0.007), (0.002, 0.002, 0.002), 1.0,
               hdri, hdri_strength, hdri_rotation, hdri_background, camera_bg=None)
    st = cyclorama(None, s, c, color=color, finish='satin', floor_z=fz) if stage else None
    _spare([l for l in L if 'rim' in l.name or 'kick' in l.name or 'card' in l.name], [st], 'LL_rig_rims')
    grade('medium_high', 0.0)
    return {'lights': L, 'world': w, 'stage': st, 'center': c, 'size': s, 'root': root}


def studio_white(subject=None, size=None, center=None, stage=True, key=1.0, turn=0.0, hdri=None, hdri_strength=1.0,
                 hdri_rotation=0.0, hdri_background=False, color='#f4f4f2'):
    """High-key white studio: white sweep, huge overhead softbox, big soft key left, white fill right, bright white
    world so reflections are clean white with soft grey falloff. Shadows are soft and short."""
    c, s, fz = _subject(subject, size, center)
    tag = 'rig'
    root = _rig_root(tag, c, turn)
    root['rig_kind'] = 'studio_white'
    _retint_plinth('studio_white')
    L = [
        _light(root, tag, 'top', 'AREA', (0, 0.2 * s, 2.4 * s), (0, 0, 0), _P(4.0 * key, 2.4 * s),
               size=(3.0 * s, 2.0 * s), temp=6000),
        _light(root, tag, 'key', 'AREA', (-2.2 * s, -1.6 * s, 1.0 * s), (0, 0, 0), _P(2.6 * key, 2.9 * s),
               size=(2.0 * s, 2.0 * s), temp=5800),
        _light(root, tag, 'fill', 'AREA', (2.3 * s, -1.2 * s, 0.6 * s), (0, 0, 0), _P(1.3 * key, 2.7 * s),
               size=(2.0 * s, 2.0 * s), temp=6000),
        _light(root, tag, 'back', 'AREA', (0, 3.0 * s, 1.2 * s), (0, 3.6 * s, 0.6 * s), _P(2.5 * key, 1.0 * s),
               size=(5.0 * s, 2.0 * s), temp=6000),
    ]
    w = _world('WORLD_studio_white', (0.9, 0.9, 0.9), (0.75, 0.75, 0.75), (0.5, 0.5, 0.5), 0.9,
               hdri, hdri_strength, hdri_rotation, hdri_background)
    st = cyclorama(None, s, c, color=color, finish='matte', floor_z=fz) if stage else None
    grade('base', 0.0)
    return {'lights': L, 'world': w, 'stage': st, 'center': c, 'size': s, 'root': root}


def car_studio(subject=None, size=None, center=None, stage=True, floor='gloss', key=1.0, turn=0.0, hdri=None,
               hdri_strength=1.0, hdri_rotation=0.0, hdri_background=False, color='#141416'):
    """Car studio (car length along X): an overhead softbox as long as the car (one continuous highlight down the
    bonnet, roof and boot), two horizontal side strip lights per side at shoulder height (long reflection lines along
    the flanks), a low front kicker for the grille, cool rim behind; dark set with a glossy floor."""
    c, s, fz = _subject(subject, size, center)
    tag = 'rig'
    root = _rig_root(tag, c, turn)
    root['rig_kind'] = 'car_studio'
    _retint_plinth('car_studio')
    h = c.z - fz
    L = [
        _light(root, tag, 'overhead', 'AREA', (0, 0, 1.0 * s), (0, 0, -1), _P(1.8 * key, 1.0 * s),
               size=(1.25 * s, 0.42 * s), temp=6000, spread=110),
    ]
    for side in (-1, 1):
        y = side * 0.95 * s
        for nm, z0, z1, e, wd in (('hi', h * 0.9, h * 0.4, 2.4, 0.035), ('lo', -h * 0.35, -h * 0.2, 0.8, 0.02)):
            sl = _light(root, tag, f'strip_{nm}_{"L" if side < 0 else "R"}', 'AREA', (0, y, z0), (0, 0, z1),
                        _P(e * key, 0.95 * s), size=(1.3 * s, wd * s), temp=6500, spread=90)
            sl.visible_diffuse = False  # reflection lines on the paint only; the set stays dark
            L.append(sl)
    L.append(_light(root, tag, 'front', 'AREA', (-1.1 * s, -0.5 * s, 0.05 * s), (0, 0, 0), _P(0.5 * key, 1.2 * s),
                    size=(0.5 * s, 0.25 * s), temp=5600))
    L.append(_light(root, tag, 'rim', 'AREA', (1.0 * s, 0.8 * s, 0.5 * s), (0, 0, 0), _P(1.0 * key, 1.35 * s),
                    size=(0.6 * s, 0.3 * s), temp=7500))
    w = _world('WORLD_car_studio', (0.02, 0.02, 0.022), (0.008, 0.008, 0.009), (0.002, 0.002, 0.002), 1.0,
               hdri, hdri_strength, hdri_rotation, hdri_background)
    st = cyclorama(None, s * 0.8, c, color=color, finish=floor, floor_z=fz) if stage else None
    _spare([l for l in L if 'strip' in l.name or 'rim' in l.name], [st], 'LL_rig_strips')
    grade('medium_high', 0.0)
    return {'lights': L, 'world': w, 'stage': st, 'center': c, 'size': s, 'root': root}


def golden_hour(subject=None, size=None, center=None, sun_elevation=5.0, sun_azimuth=120.0, warmth=1.0,
                sky_strength=0.35, sun_strength=4.0, hdri=None, hdri_strength=1.0, hdri_rotation=0.0,
                hdri_background=True, stage=False):
    """Outdoor golden hour: physical sky (single scattering, the 'Nishita' model) with a low sun, a matching warm sun
    lamp (crisp long shadows), and the sky's own blue fill in the shadows. sun_azimuth 0 = sun behind the subject (rim
    light, camera facing the sun), 90 = from +X, 180 = from behind the camera. With hdri=, the HDRI lights the scene
    and the sun lamp is kept (aim it at the HDRI's sun with sun_azimuth/sun_elevation)."""
    c, s, fz = _subject(subject, size, center)
    tag = 'rig'
    root = _rig_root(tag, c, 0.0)
    root['rig_kind'] = 'golden_hour'
    _retint_plinth('golden_hour')
    el, az = math.radians(sun_elevation), math.radians(sun_azimuth)
    sun_dir = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    w = bpy.data.worlds.get('WORLD_golden_hour') or bpy.data.worlds.new('WORLD_golden_hour')
    if w.node_tree is None:  # Blender 5 makes node trees itself; setting use_nodes is deprecated
        w.use_nodes = True
    if _hdri_image(hdri) is not None:
        _world('WORLD_golden_hour', (0, 0, 0), (0, 0, 0), (0, 0, 0), 1.0, hdri, hdri_strength, hdri_rotation,
               hdri_background)
    else:
        nt = _NT(w.node_tree)
        nt.n.clear()
        out = nt.node('ShaderNodeOutputWorld')
        sky = nt.node('ShaderNodeTexSky')
        for t in ('SINGLE_SCATTERING', 'NISHITA', 'MULTIPLE_SCATTERING'):
            try:
                sky.sky_type = t
                break
            except TypeError:
                continue
        sky.sun_disc = False
        sky.sun_elevation = el
        sky.sun_rotation = -az
        sky.air_density = 1.0
        sky.aerosol_density = 1.8 if hasattr(sky, 'aerosol_density') else 1.0
        try:
            sky.ozone_density = 1.0
        except AttributeError:
            pass
        bg = nt.node('ShaderNodeBackground', Strength=sky_strength)
        nt.l.new(sky.outputs[0], bg.inputs['Color'])
        nt.l.new(bg.outputs[0], out.inputs['Surface'])
        bpy.context.scene.world = w
    temp = 3300 - 900 * (warmth - 1.0) if sun_elevation < 12 else 4800
    sun = _light(root, tag, 'sun', 'SUN', tuple(sun_dir * 10), (0, 0, 0), sun_strength, size=(0.6,), temp=temp)
    sun.parent = None
    sun.location = c + sun_dir * 10
    sun.rotation_euler = (-sun_dir).to_track_quat('-Z', 'Y').to_euler()
    st = shadow_catcher(40 * s, fz) if stage else None
    grade('medium_high', 0.0)
    return {'lights': [sun], 'world': bpy.context.scene.world, 'stage': st, 'center': c, 'size': s, 'root': root,
            'sun_direction': sun_dir}


def night_city(subject=None, size=None, center=None, bokeh=True, key=1.0, turn=0.0, hdri=None, hdri_strength=1.0,
               hdri_rotation=0.0, hdri_background=True, stage=False, seed=7):
    """Night / blue hour: deep blue sky gradient with a warm city glow on the horizon, a warm overhead street-light key,
    a cool moon rim from behind, a soft cyan fill, and (bokeh=True) a field of far warm/white city lights behind the
    subject that turn into bokeh balls with a long lens and a wide aperture."""
    c, s, fz = _subject(subject, size, center)
    tag = 'rig'
    root = _rig_root(tag, c, turn)
    root['rig_kind'] = 'night_city'
    _retint_plinth('night_city')
    L = [
        _light(root, tag, 'street', 'AREA', (-0.6 * s, -0.5 * s, 1.4 * s), (0, 0, 0), _P(2.2 * key, 1.6 * s),
               size=(0.5 * s, 0.25 * s), temp=3000),
        _light(root, tag, 'moon_rim', 'AREA', (0.9 * s, 1.6 * s, 0.9 * s), (0, 0, 0), _P(3.0 * key, 2.0 * s),
               size=(0.8 * s, 0.4 * s), color=(0.55, 0.7, 1.0)),
        _light(root, tag, 'fill', 'AREA', (1.8 * s, -1.4 * s, 0.4 * s), (0, 0, 0), _P(0.25 * key, 2.3 * s),
               size=(1.5 * s, 1.0 * s), color=(0.5, 0.75, 1.0)),
        _light(root, tag, 'strip', 'AREA', (0.0, -1.2 * s, 0.9 * s), (0, 0, 0), _P(0.5 * key, 1.5 * s),
               size=(1.4 * s, 0.03 * s), color=(0.7, 0.8, 1.0)),
    ]
    w = _world('WORLD_night_city', (0.004, 0.008, 0.022), (0.03, 0.035, 0.06), (0.004, 0.004, 0.006), 1.0,
               hdri, hdri_strength, hdri_rotation, hdri_background)
    if _hdri_image(hdri) is None:  # warm city glow low on the horizon
        nt = _NT(w.node_tree)
        bg = next(n for n in nt.n if n.type == 'BACKGROUND')
        src = bg.inputs['Color'].links[0].from_socket
        z = nt.node('ShaderNodeSeparateXYZ', Vector=nt.node('ShaderNodeTexCoord').outputs['Generated']).outputs['Z']
        band = nt.math('MULTIPLY', nt.maprange(z, 0.12, 0.0), nt.maprange(z, -0.02, 0.01))
        nt.set(bg.inputs['Color'], nt.mix(nt.math('MULTIPLY', band, 0.6), src, (0.09, 0.05, 0.03), blend='ADD'))
    if bokeh:
        _remove_tagged('bokeh')
        rng = random.Random(seed)
        mats = [emissive(col, st, lens=False, name=f'MAT_city_{i}') for i, (col, st) in enumerate(
            [((1.0, 0.62, 0.3), 40.0), ((1.0, 0.85, 0.6), 30.0), ((0.7, 0.85, 1.0), 25.0), ((1.0, 0.4, 0.15), 35.0)])]
        me = bpy.data.meshes.new('ENV_city_light')
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        bm.to_mesh(me)
        bm.free()
        meshes = []
        for mt in mats:
            mm = me.copy()
            mm.materials.append(mt)
            meshes.append(mm)
        bpy.data.meshes.remove(me)
        for i in range(140):
            ang = math.radians(rng.uniform(-70, 70) + turn)
            dist = rng.uniform(12, 40) * s
            o = bpy.data.objects.new(f'ENV_city_{i}', rng.choice(meshes))
            o['studio'] = 'bokeh'
            o.location = c + Vector((math.sin(ang) * dist, math.cos(ang) * dist, fz - c.z + rng.uniform(0.05, 2.5) * s))
            o.scale = (0.012 * s,) * 3
            o.visible_shadow = False
            _link(o, _coll())
    st = shadow_catcher(40 * s, fz) if stage else None
    grade('punchy', 0.0)
    return {'lights': L, 'world': w, 'stage': st, 'center': c, 'size': s, 'root': root}


# =================================================================================================== stages
def cyclorama(subject=None, size=None, center=None, color='#0d0d0f', finish='satin', floor_z=None):
    """Infinite sweep: a floor running back and curving up into a wall behind (+Y), sized to the subject (size = its
    largest dimension). finish: matte | satin | gloss (blurred reflections) | mirror (sharp reflections, dark)."""
    c, s, fz = _subject(subject, size, center)
    if floor_z is not None:
        fz = floor_z
    _remove_obj('ENV_cyclorama')
    W, front, back, R, H = 14 * s, 6 * s, 3.2 * s, 2.0 * s, 6 * s
    prof = [(-front, 0.0)]
    for i in range(0, 25):
        a = math.radians(90.0 * i / 24)
        prof.append((back - R + R * math.sin(a), R - R * math.cos(a)))
    prof.append((back, H))
    bm = bmesh.new()
    rows = []
    for x in (-W / 2, -W / 6, W / 6, W / 2):
        rows.append([bm.verts.new((c.x + x, c.y + y, fz + z)) for y, z in prof])
    for a, b2 in zip(rows, rows[1:]):
        for i in range(len(prof) - 1):
            bm.faces.new((a[i], a[i + 1], b2[i + 1], b2[i]))
    bm.normal_update()
    for f in bm.faces:
        if f.normal.z < -0.01 or f.normal.y > 0.01:
            f.normal_flip()
    me = bpy.data.meshes.new('ENV_cyclorama')
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    o = _link(bpy.data.objects.new('ENV_cyclorama', me), _coll())
    rough = {'matte': 0.75, 'satin': 0.35, 'gloss': 0.12, 'mirror': 0.02}.get(finish, 0.4)
    m, nt, bsdf, out = _material(f'MAT_cyc_{finish}', _rgb(color), rough, 0.0, 1.5, 0.5)
    if finish in ('gloss', 'mirror'):
        bsdf.inputs['Coat Weight'].default_value = 1.0
        bsdf.inputs['Coat Roughness'].default_value = 0.08 if finish == 'gloss' else 0.0
        bsdf.inputs['Specular IOR Level'].default_value = 0.2
    nz = nt.node('ShaderNodeTexNoise', Vector=nt.coord('Object'), Scale=1.5 / s, Detail=4.0)
    nt.set(bsdf.inputs['Roughness'], nt.maprange(nz.outputs['Fac'], 0.3, 0.7, rough * 0.85, rough * 1.15))
    assign(o, m)
    return o


def plinth(subject=None, shape='round', radius=None, height=None, material=None, center=None, floor_z=None):
    """Pedestal under the subject. shape 'round' (filleted drum), 'square' (rounded block) or 'stepped' (two tiers).
    Returns the object; obj['top'] is the height of its top face, so: drop_to_floor(subject, z=p['top']) (the
    subject is NOT lifted for you). For products, not cars. Default material follows the rig, whenever it's built."""
    c, s, fz = _subject(subject, None, center)
    if floor_z is not None:
        fz = floor_z
    _remove_obj('ENV_plinth')
    if subject is not None and _objs(subject):
        _, d, _, _ = bounds(subject)
        foot = max(d.x, d.y)
    else:
        foot = s
    r = radius or 0.85 * foot
    h = height or 0.45 * foot
    auto = material is None
    if material is None:
        # satin black under studio_dark mirrored the top light as a white ellipse and matte black vanished into the
        # set (watch agent test, 3 Dec 2026): a mid-charcoal at roughness ~0.55 reads as a shape without a hotspot
        if _rig_kind() == 'studio_white':
            material = paint('#cfcac2', 0.6, name='MAT_plinth')
        else:
            material = paint('#38383b', 0.55, name='MAT_plinth')
    mat = material
    f = min(r, h) * 0.04
    if shape == 'square':
        o = rounded_box((2 * r, 2 * r, h), radius=f, location=(c.x, c.y, fz + h / 2), name='ENV_plinth', material=mat)
    elif shape == 'stepped':
        prof = [(0, 0), (r * 1.25, 0), (r * 1.25, h * 0.3), (r, h * 0.3), (r, h), (0, h)]
        o = revolve(prof, 128, 'ENV_plinth', mat, fillet=f, location=(c.x, c.y, fz))
    else:
        o = revolve([(0, 0), (r, 0), (r, h), (0, h)], 128, 'ENV_plinth', mat, fillet=f, location=(c.x, c.y, fz))
    o['top'] = fz + h
    o['auto_mat'] = bool(auto)
    return o


def _retint_plinth(kind):
    """A default-material plinth built before the rig takes the rig's tone (light stone under studio_white, charcoal
    elsewhere), so the call order doesn't matter."""
    o = bpy.data.objects.get('ENV_plinth')
    if o is None or not o.get('auto_mat'):
        return
    m = paint('#cfcac2', 0.6, name='MAT_plinth') if kind == 'studio_white' else paint('#38383b', 0.55,
                                                                                     name='MAT_plinth')
    assign(o, m)


def floor(size=40.0, material=None, z=0.0, name='ENV_floor'):
    """A plain square floor plane (size m) at height z."""
    _remove_obj(name)
    me = bpy.data.meshes.new(name)
    h = size / 2
    me.from_pydata([(-h, -h, z), (h, -h, z), (h, h, z), (-h, h, z)], [], [(0, 1, 2, 3)])
    o = _link(bpy.data.objects.new(name, me), _coll())
    assign(o, material or concrete())
    return o


def shadow_catcher(size=20.0, z=0.0, center=(0.0, 0.0)):
    """Invisible ground that only shows the shadows and reflections cast on it (Cycles): for HDRI or sky backgrounds."""
    _remove_obj('ENV_shadow_catcher')
    me = bpy.data.meshes.new('ENV_shadow_catcher')
    h = size / 2
    cx, cy = center[0], center[1]
    me.from_pydata([(cx - h, cy - h, z), (cx + h, cy - h, z), (cx + h, cy + h, z), (cx - h, cy + h, z)], [],
                   [(0, 1, 2, 3)])
    o = _link(bpy.data.objects.new('ENV_shadow_catcher', me), _coll())
    o.is_shadow_catcher = True
    assign(o, paint('#808080', 0.6, name='MAT_shadow_catcher'))
    return o


def road(length=400.0, width=7.4, axis='X', lines=True, verge='grass', hills=True, posts=True, z=0.0, seed=3,
         center_line='dashed'):
    """A two-lane road along `axis` through the origin: asphalt with white edge lines and a centre line
    ('dashed' | 'solid' | None), gravel shoulders, a dry verge ('grass' | 'dirt' | None) out to the horizon, low
    far hills, white roadside posts every 50 m. Car on the road: put it at y = -width/4 (right lane facing +X)."""
    _remove_tagged('road')
    rng = random.Random(seed)
    made = []
    rot = 0.0 if axis.upper() == 'X' else math.pi / 2

    def strip(name, x0, x1, y0, y1, zz, mat, n=1):
        me = bpy.data.meshes.new(name)
        vs, fs = [], []
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            vs += [(x, y0, zz), (x, y1, zz)]
            if i:
                k = 2 * i
                fs.append((k - 2, k, k + 1, k - 1))
        me.from_pydata(vs, [], fs)
        o = bpy.data.objects.new(name, me)
        o['studio'] = 'road'
        o.rotation_euler.z = rot
        _link(o, _coll())
        assign(o, mat)
        made.append(o)
        return o

    L = length / 2
    strip('ENV_road', -L, L, -width / 2, width / 2, z, asphalt(), 40)
    shoulder = concrete('#6d665c', scale=0.3, wear=0.0, name='MAT_gravel')
    strip('ENV_shoulder_L', -L, L, width / 2, width / 2 + 1.4, z - 0.02, shoulder, 40)
    strip('ENV_shoulder_R', -L, L, -width / 2 - 1.4, -width / 2, z - 0.02, shoulder, 40)
    if lines:
        wl = paint('#d9d6cc', 0.55, name='MAT_road_line')
        e = width / 2 - 0.25
        strip('ENV_line_L', -L, L, e - 0.15, e, z + 0.002, wl)
        strip('ENV_line_R', -L, L, -e, -e + 0.15, z + 0.002, wl)
        if center_line == 'solid':
            strip('ENV_line_C', -L, L, -0.06, 0.06, z + 0.002, wl)
        elif center_line == 'dashed':
            me = bpy.data.meshes.new('ENV_line_C')
            vs, fs = [], []
            x = -L
            while x < L:
                k = len(vs)
                vs += [(x, -0.06, z + 0.002), (x + 3.0, -0.06, z + 0.002), (x + 3.0, 0.06, z + 0.002),
                       (x, 0.06, z + 0.002)]
                fs.append((k, k + 1, k + 2, k + 3))
                x += 12.0
            me.from_pydata(vs, [], fs)
            o = bpy.data.objects.new('ENV_line_C', me)
            o['studio'] = 'road'
            o.rotation_euler.z = rot
            _link(o, _coll())
            assign(o, wl)
            made.append(o)
    if verge:
        m, nt, b, out = _material('MAT_verge', (0.12, 0.11, 0.05), 0.92)
        co = nt.coord('Object')
        n1 = nt.node('ShaderNodeTexNoise', Vector=co, Scale=0.06, Detail=8.0, Roughness=0.65)
        n2 = nt.node('ShaderNodeTexNoise', Vector=co, Scale=1.6, Detail=6.0)
        # flat ground has no blade self-shadowing, so albedos stay about half of real grass; 'grass' reads as a
        # green-gold summer meadow (the old dry tone read as a beige plain to the car agent, 3 Dec 2026)
        if verge == 'grass':
            a_col, b_col, c_col = (0.030, 0.045, 0.012), (0.070, 0.075, 0.022), (0.095, 0.080, 0.030)
        elif verge == 'dry':
            a_col, b_col, c_col = (0.028, 0.03, 0.014), (0.085, 0.062, 0.028), (0.10, 0.08, 0.04)
        else:
            a_col, b_col, c_col = (0.05, 0.04, 0.03), (0.12, 0.09, 0.06), (0.10, 0.08, 0.06)
        col = nt.mix(nt.maprange(n1.outputs['Fac'], 0.35, 0.65), a_col, b_col)
        col = nt.mix(nt.maprange(n2.outputs['Fac'], 0.4, 0.6, 0.0, 0.45), col, c_col)
        nt.set(b.inputs['Base Color'], col)
        bp = nt.node('ShaderNodeBump', Strength=0.9, Distance=0.05,
                     Height=nt.node('ShaderNodeTexNoise', Vector=co, Scale=25.0, Detail=8.0).outputs['Fac'])
        nt.l.new(bp.outputs[0], b.inputs['Normal'])
        # no Sheen: at grazing angles it went white and hid the albedo (grass and dry rendered identical, 3 Dec 2026)
        b.inputs['Specular IOR Level'].default_value = 0.25
        for side in (-1, 1):
            y0, y1 = (width / 2 + 1.4, 2500.0) if side > 0 else (-2500.0, -width / 2 - 1.4)
            strip(f'ENV_verge_{side}', -2500.0, 2500.0, y0, y1, z - 0.06, m, 1)
    if hills:
        # two ridges: a nearer, darker, wooded-looking one and a far one faded toward the sky (aerial perspective:
        # one uniform band read as a flat brown stripe, car agent test 3 Dec 2026). The fade is an emission mix toward the
        # rig's horizon haze colour (_haze_colour), so it matches the sky the rig set.
        for k, (R, base, amp, haze, col) in enumerate(((900.0, 16.0, 14.0, 0.12, (0.035, 0.045, 0.022)),
                                                        (2600.0, 40.0, 30.0, 0.45, (0.06, 0.06, 0.065)))):
            hm, hnt, hb, hout = _material(f'MAT_hills_{k}', col, 0.9)
            hco = hnt.coord('Object')
            hn = hnt.node('ShaderNodeTexNoise', Vector=hco, Scale=0.004 if k else 0.008, Detail=10.0, Roughness=0.7)
            hnt.set(hb.inputs['Base Color'], hnt.mix(hnt.maprange(hn.outputs['Fac'], 0.35, 0.65), col,
                                                     tuple(c * 1.6 for c in col)))
            # Emission in the horizon haze colour of the rig (_haze_colour) stands in for aerial perspective
            hz = _haze_colour()
            em = hnt.node('ShaderNodeEmission', Color=(*hz, 1.0), Strength=1.0)
            mixs = hnt.mixshader(haze, hb.outputs['BSDF'], em.outputs['Emission'])
            hnt.l.new(mixs, hout.inputs['Surface'])
            me = bpy.data.meshes.new(f'ENV_hills_{k}')
            bm = bmesh.new()
            n = 360
            top, bot = [], []
            ph = [rng.uniform(0, 6.283) for _ in range(5)]
            for i in range(n):
                a = 2 * math.pi * i / n
                h = base + amp * (math.sin(3 * a + ph[0]) + 0.6 * math.sin(7 * a + ph[1]) +
                                  0.3 * math.sin(17 * a + ph[2]) + 0.15 * math.sin(41 * a + ph[3]) +
                                  0.07 * math.sin(97 * a + ph[4]))
                h = max(4.0, h)
                rr = R * (1 + 0.12 * math.sin(5 * a + ph[1]))
                bot.append(bm.verts.new((math.cos(a) * rr * 0.97, math.sin(a) * rr * 0.97, z - 2)))
                top.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, z + h)))
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((bot[i], bot[j], top[j], top[i]))
            bm.to_mesh(me)
            bm.free()
            me.shade_smooth()
            o = bpy.data.objects.new(f'ENV_hills_{k}', me)
            o['studio'] = 'road'
            _link(o, _coll())
            assign(o, hm)
            made.append(o)
    if posts:
        pm = paint('#e6e4de', 0.5, name='MAT_post')
        rm = emissive((1.0, 0.45, 0.05), 0.0, lens=True, name='MAT_reflector')
        rm.node_tree.nodes['BSDF'].inputs['Base Color'].default_value = (0.8, 0.25, 0.02, 1)
        x = -L + 25.0
        i = 0
        while x < L:
            for side in (-1, 1):
                y = side * (width / 2 + 1.0)
                p = rounded_box((0.12, 0.12, 1.0), radius=0.012, location=(x, y, z + 0.5), name=f'ENV_post_{i}',
                                material=pm)
                p['studio'] = 'road'
                if rot:
                    p.location = Matrix.Rotation(rot, 3, 'Z') @ p.location
                    p.rotation_euler.z = rot
                made.append(p)
                i += 1
            x += 50.0
    return made


# =================================================================================================== camera
def film_camera(target=(0.0, 0.0, 0.0), lens=85.0, distance=None, azimuth=-30.0, elevation=8.0, location=None,
                fstop=None, sensor=36.0, name='CAM_main', margin=0.08, focus=None):
    """Camera aimed (track-to) at an empty on `target` (a point, or objects whose centre it aims at). Placed at
    `location`, or at `distance` from the target along azimuth/elevation (degrees; azimuth 0 = from the front -Y,
    -30 = front-left, 90 = from +X). distance=None with objects frames them (margin per side). fstop: DOF, focused on
    `focus` (a point or objects, e.g. the dial or the badge) or else on the target."""
    objs = None
    if isinstance(target, (bpy.types.Object, list, tuple)) and (isinstance(target, bpy.types.Object) or
                                                                  (len(target) and isinstance(target[0], (bpy.types.Object, str)))):
        objs = target
        tgt = bounds(objs)[0]
    else:
        tgt = Vector(target)
    _remove_obj(name)
    _remove_obj(name + '_target')
    _remove_obj(name + '_pivot')
    te = bpy.data.objects.new(name + '_target', None)
    te.empty_display_size = 0.02
    _link(te, _coll())
    te.location = tgt
    cd = bpy.data.cameras.new(name)
    cd.lens = float(lens)
    cd.sensor_width = float(sensor)
    cd.sensor_fit = 'AUTO'
    cam = _link(bpy.data.objects.new(name, cd), _coll())
    az, el = math.radians(azimuth), math.radians(elevation)
    dirv = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    if location is not None:
        cam.location = Vector(location)
    else:
        cam.location = tgt + dirv * float(distance or 1.0)
    con = cam.constraints.new('TRACK_TO')
    con.target = te
    con.track_axis, con.up_axis = 'TRACK_NEGATIVE_Z', 'UP_Y'
    cam['studio_target'] = te.name
    if fstop:
        cd.dof.use_dof = True
        cd.dof.aperture_fstop = float(fstop)
        cd.dof.aperture_blades = 9
        if focus is None:
            cd.dof.focus_object = te
        else:
            _remove_obj(name + '_focus')
            fe = bpy.data.objects.new(name + '_focus', None)
            fe.empty_display_size = 0.01
            _link(fe, _coll())
            fe.location = bounds(focus)[0] if not isinstance(focus, (tuple, list, Vector)) or (
                len(focus) and isinstance(focus[0], (bpy.types.Object, str))) else Vector(focus)
            cd.dof.focus_object = fe
    bpy.context.scene.camera = cam
    if location is None and distance is None and objs is not None:
        frame(objs, cam, margin)
    dist = (cam.location - tgt).length
    cd.clip_start = max(0.0005, dist * 0.01)
    cd.clip_end = max(dist * 200, 5000.0)
    return cam


def _cam_target(cam):
    te = bpy.data.objects.get(cam.get('studio_target', '')) if cam.get('studio_target') else None
    return te


def _points(objects, limit=60000):
    """World-space vertices of the objects' evaluated meshes (sampled down to ~limit), bbox corners otherwise."""
    dg = bpy.context.evaluated_depsgraph_get()
    obs = [o for o in _objs(objects) if o.type in {'MESH', 'CURVE', 'FONT', 'SURFACE', 'META'}]
    out = []
    total = 0
    for o in obs:
        oe = o.evaluated_get(dg)
        if o.type == 'MESH':
            total += len(oe.data.vertices)
    step = max(1, total // limit)
    for o in obs:
        oe = o.evaluated_get(dg)
        mw = oe.matrix_world
        if o.type == 'MESH' and len(oe.data.vertices):
            vs = oe.data.vertices
            out += [mw @ vs[i].co for i in range(0, len(vs), step)]
        else:
            out += [mw @ Vector(c) for c in oe.bound_box]
    return out


def frame(objects, camera=None, margin=0.08):
    """Slide the camera along its view line (toward/away from its target) so `objects` fit the frame at the current
    resolution with `margin` (fraction of the frame) on each side. Keeps lens and angle."""
    cam = camera or bpy.context.scene.camera
    te = _cam_target(cam)
    c, d, lo, hi = bounds(objects)
    tgt = te.location.copy() if te else c
    fwd = (tgt - cam.location)
    if fwd.length < 1e-9:
        fwd = Vector((0, 1, 0))
    fwd.normalize()
    right = fwd.cross(Vector((0, 0, 1)))
    if right.length < 1e-6:
        right = Vector((1, 0, 0))
    right.normalize()
    up = right.cross(fwd)
    r = bpy.context.scene.render
    w, h = r.resolution_x * r.pixel_aspect_x, r.resolution_y * r.pixel_aspect_y
    half = (cam.data.sensor_width / 2) / cam.data.lens
    if w >= h:
        th, tv = half, half * h / w
    else:
        tv, th = half, half * w / h
    k = max(0.05, 1.0 - 2 * margin)
    need = 0.0
    for q in _points(objects):
        p = q - tgt
        px, py, pz = p.dot(right), p.dot(up), p.dot(fwd)
        need = max(need, abs(px) / (th * k) - pz, abs(py) / (tv * k) - pz)
    cam.location = tgt - fwd * need
    cam.data.clip_start = max(0.0005, need * 0.01)
    return cam


def _ease(obj, path):
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    try:
        curves = ad.action.fcurves
    except AttributeError:
        curves = [fc for lay in ad.action.layers for st in lay.strips for cb in st.channelbags for fc in cb.fcurves]
    for fc in curves:
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'


def _frames(start, end):
    sc = bpy.context.scene
    sc.frame_start = min(sc.frame_start, start) if sc.frame_end >= start else start
    sc.frame_end = max(sc.frame_end, end)


def orbit(camera=None, degrees=30.0, start=1, end=120):
    """Eased orbit of the camera about its target (Z axis) by `degrees` between frames start and end."""
    cam = camera or bpy.context.scene.camera
    te = _cam_target(cam)
    pv = bpy.data.objects.get(cam.name + '_pivot')
    if pv is None:
        pv = bpy.data.objects.new(cam.name + '_pivot', None)
        _link(pv, _coll())
        pv.location = te.location if te else Vector()
        bpy.context.view_layer.update()
        mw = cam.matrix_world.copy()
        cam.parent = pv
        cam.matrix_parent_inverse = pv.matrix_world.inverted()
        cam.matrix_world = mw
    a0 = pv.rotation_euler.z
    pv.keyframe_insert('rotation_euler', index=2, frame=start)
    pv.rotation_euler.z = a0 + math.radians(degrees)
    pv.keyframe_insert('rotation_euler', index=2, frame=end)
    _ease(pv, 'rotation_euler')
    _frames(start, end)
    return cam


def push_in(camera=None, amount=0.2, start=1, end=120):
    """Eased move of the camera toward its target by `amount` (fraction of the distance; negative pulls out)."""
    cam = camera or bpy.context.scene.camera
    te = _cam_target(cam)
    p0 = cam.location.copy()
    cam.keyframe_insert('location', frame=start)
    tgt = te.location if te else p0 + Vector((0, 1, 0))
    cam.location = p0 + (tgt - p0) * amount
    cam.keyframe_insert('location', frame=end)
    _ease(cam, 'location')
    _frames(start, end)
    return cam


def dolly(camera=None, offset=(1.0, 0.0, 0.0), start=1, end=120):
    """Eased slide of camera and target together by `offset` (m, world): a tracking/truck move."""
    cam = camera or bpy.context.scene.camera
    te = _cam_target(cam)
    for o in [cam] + ([te] if te else []):
        p0 = o.location.copy()
        o.keyframe_insert('location', frame=start)
        o.location = p0 + Vector(offset)
        o.keyframe_insert('location', frame=end)
        _ease(o, 'location')
    _frames(start, end)
    return cam


def look_at(obj, target):
    """Rotate obj so its -Z axis points at target (cameras, lights)."""
    d = Vector(target) - obj.matrix_world.translation
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return obj


# =================================================================================================== render
def cycles(samples=128, denoise=True, gpu=True, motion_blur=False, preview=False, clamp=8.0):
    """Cycles: adaptive sampling, OpenImageDenoise, bounces for glass/metal, light tree, filmic clamp on indirect only.
    preview=True: 32 samples and fewer bounces for quick checks."""
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    cy = sc.cycles
    cy.samples = 32 if preview else int(samples)
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02 if preview else 0.01
    cy.use_denoising = bool(denoise)
    try:
        cy.denoiser = 'OPENIMAGEDENOISE'
    except (AttributeError, TypeError):
        pass
    try:
        cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    except (AttributeError, TypeError):
        pass
    try:
        cy.use_light_tree = True
    except (AttributeError, TypeError):
        pass
    try:
        cy.caustics_reflective = False
    except (AttributeError, TypeError):
        pass
    try:
        cy.caustics_refractive = False
    except (AttributeError, TypeError):
        pass
    try:
        cy.blur_glossy = 0.5
    except (AttributeError, TypeError):
        pass
    try:
        cy.sample_clamp_direct = 0.0
    except (AttributeError, TypeError):
        pass
    try:
        cy.sample_clamp_indirect = clamp
    except (AttributeError, TypeError):
        pass
    try:
        cy.max_bounces = 8 if preview else 12
    except (AttributeError, TypeError):
        pass
    try:
        cy.diffuse_bounces = 3 if preview else 4
    except (AttributeError, TypeError):
        pass
    try:
        cy.glossy_bounces = 4 if preview else 8
    except (AttributeError, TypeError):
        pass
    try:
        cy.transmission_bounces = 8 if preview else 12
    except (AttributeError, TypeError):
        pass
    try:
        cy.transparent_max_bounces = 16
    except (AttributeError, TypeError):
        pass
    try:
        cy.volume_bounces = 0
    except (AttributeError, TypeError):
        pass
    if gpu:
        try:
            cy.device = 'GPU'
        except (AttributeError, TypeError):
            pass
    sc.render.use_motion_blur = bool(motion_blur)
    sc.render.film_transparent = False
    return sc


def eevee(samples=32, raytracing=True):
    """Eevee for fast previews and animation: raytraced reflections, soft shadows."""
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    ee = sc.eevee
    ee.taa_render_samples = int(samples)
    try:
        ee.use_raytracing = raytracing
    except (AttributeError, TypeError):
        pass
    try:
        ee.use_shadows = True
    except (AttributeError, TypeError):
        pass
    try:
        ee.shadow_ray_count = 2
    except (AttributeError, TypeError):
        pass
    try:
        ee.shadow_step_count = 8
    except (AttributeError, TypeError):
        pass
    try:
        ee.use_fast_gi = True
    except (AttributeError, TypeError):
        pass
    try:
        ee.ray_tracing_options.resolution_scale = '1'
    except (AttributeError, TypeError):
        pass
    return sc


_LOOKS = {'base': 'AgX - Base Contrast', 'punchy': 'AgX - Punchy', 'medium_high': 'AgX - Medium High Contrast',
          'high': 'AgX - High Contrast', 'medium_low': 'AgX - Medium Low Contrast', 'soft': 'AgX - Low Contrast',
          'low': 'AgX - Low Contrast', 'none': 'None'}


def grade(look='medium_high', exposure=0.0, gamma=1.0):
    """AgX view transform + look + exposure (stops)."""
    vs = bpy.context.scene.view_settings
    try:
        vs.view_transform = 'AgX'
    except TypeError:
        vs.view_transform = 'Filmic'
    name = _LOOKS.get(look, look)
    for cand in (name, name.replace('AgX - ', ''), 'None'):
        try:
            vs.look = cand
            break
        except TypeError:
            continue
    vs.exposure = float(exposure)
    vs.gamma = float(gamma)
    return vs


_ASPECTS = {'16:9': (16, 9), '9:16': (9, 16), '1:1': (1, 1), '4:5': (4, 5), '4:3': (4, 3), '21:9': (21, 9),
            '3:2': (3, 2)}


def resolution(aspect='16:9', long_edge=1280, percentage=100):
    """Set the render size from an aspect ('16:9','9:16','1:1','4:5','4:3','21:9','3:2') and the long edge in px."""
    a, b = _ASPECTS.get(aspect, (16, 9))
    r = bpy.context.scene.render
    if a >= b:
        r.resolution_x, r.resolution_y = int(long_edge), int(round(long_edge * b / a / 2) * 2)
    else:
        r.resolution_y, r.resolution_x = int(long_edge), int(round(long_edge * a / b / 2) * 2)
    r.resolution_percentage = int(percentage)
    r.pixel_aspect_x = r.pixel_aspect_y = 1.0
    return r.resolution_x, r.resolution_y


def render_still(artifacts, name='still.png'):
    """Render the scene camera to a published PNG (or .jpg) artifact; returns its path."""
    sc = bpy.context.scene
    jpg = name.lower().endswith(('.jpg', '.jpeg'))
    t = artifacts.file(name=name, media_type='image/jpeg' if jpg else 'image/png')
    sc.render.filepath = str(t.path)
    im = sc.render.image_settings
    if hasattr(im, 'media_type'):
        im.media_type = 'IMAGE'
    im.file_format = 'JPEG' if jpg else 'PNG'
    if jpg:
        im.quality = 92
    else:
        im.color_mode = 'RGB'
        im.color_depth = '8'
    bpy.ops.render.render(write_still=True)
    t.publish()
    return str(t.path)


def render_video(artifacts, name='clip.mp4', start=None, end=None, fps=None):
    """Render the frame range (start..end, default the scene's) to a published H.264 MP4; returns its path."""
    sc = bpy.context.scene
    if start is not None:
        sc.frame_start = int(start)
    if end is not None:
        sc.frame_end = int(end)
    if fps:
        sc.render.fps = int(fps)
    t = artifacts.file(name=name, media_type='video/mp4')
    sc.render.filepath = str(t.path)
    im = sc.render.image_settings
    if hasattr(im, 'media_type'):
        im.media_type = 'VIDEO'
    im.file_format = 'FFMPEG'
    ff = sc.render.ffmpeg
    ff.format, ff.codec = 'MPEG4', 'H264'
    try:
        ff.constant_rate_factor = 'HIGH'
        ff.ffmpeg_preset = 'GOOD'
    except (AttributeError, TypeError):
        pass
    bpy.ops.render.render(animation=True)
    t.publish()
    return str(t.path)


# =================================================================================================== modelling
def clear_scene():
    """Remove every object and orphan mesh, material, light, camera, curve and world (a fresh start)."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for pool in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras, bpy.data.curves,
                 bpy.data.worlds, bpy.data.node_groups):
        for d in list(pool):
            if d.users == 0:
                pool.remove(d)
    for c in list(bpy.data.collections):
        if not c.objects and not c.children:
            bpy.data.collections.remove(c)
    return True


def _new_obj(name, bm, material=None, smooth_angle=30.0, location=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    _link(o)
    o.location = Vector(location)
    if material is not None:
        assign(o, material)
    if smooth_angle is not None:
        smooth(o, smooth_angle)
    return o


def fillet2d(points, radius, closed=True, steps=6):
    """Round each corner of a 2D polyline/outline with an arc of `radius` (clamped to fit). Returns new points."""
    pts = [Vector((p[0], p[1])) for p in points]
    n = len(pts)
    if radius <= 0 or n < 3:
        return [tuple(p) for p in pts]
    out = []
    for i in range(n):
        if not closed and (i == 0 or i == n - 1):
            out.append(pts[i])
            continue
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        a, b = (p0 - p1), (p2 - p1)
        la, lb = a.length, b.length
        if la < 1e-12 or lb < 1e-12:
            out.append(p1)
            continue
        a.normalize()
        b.normalize()
        cosang = max(-1.0, min(1.0, a.dot(b)))
        ang = math.acos(cosang)
        if ang > math.radians(178) or ang < 1e-3:
            out.append(p1)
            continue
        t = radius / math.tan(ang / 2)
        t = min(t, la * 0.49, lb * 0.49)
        r = t * math.tan(ang / 2)
        s0, s1 = p1 + a * t, p1 + b * t
        bis = (a + b).normalized()
        cen = p1 + bis * (r / math.sin(ang / 2))
        v0, v1 = s0 - cen, s1 - cen
        a0, a1 = math.atan2(v0.y, v0.x), math.atan2(v1.y, v1.x)
        da = a1 - a0
        while da > math.pi:
            da -= 2 * math.pi
        while da < -math.pi:
            da += 2 * math.pi
        for k in range(steps + 1):
            aa = a0 + da * k / steps
            out.append(cen + Vector((math.cos(aa), math.sin(aa))) * r)
    return [(p.x, p.y) for p in out]


def circle2d(radius, n=64, start=0.0):
    """Closed circle outline."""
    return [(radius * math.cos(start + 2 * math.pi * i / n), radius * math.sin(start + 2 * math.pi * i / n))
            for i in range(n)]


def rounded_rect2d(w, h, r, steps=6):
    """Closed rounded rectangle outline centred on the origin."""
    return fillet2d([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, True, steps)


def fluted2d(radius, flutes=24, depth=0.06, n_per=8):
    """Closed outline of a fluted/knurled circle (crowns, knobs, bottle caps): `flutes` rounded grooves of relative
    `depth`."""
    pts = []
    N = flutes * n_per
    for i in range(N):
        a = 2 * math.pi * i / N
        ph = (i % n_per) / n_per
        g = 0.5 - 0.5 * math.cos(2 * math.pi * ph)
        r = radius * (1 - depth * (g ** 0.6))
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def revolve(profile, segments=96, name='HERO_part', material=None, fillet=0.0, angle=360.0, location=(0, 0, 0),
            smooth_angle=40.0, fillet_steps=5, closed=False):
    """Lathe a profile [(radius, z), ...] about Z. Points with radius 0 become poles (closed ends). fillet rounds the
    profile corners. closed=True joins the last point back to the first (a ring section that never touches the axis:
    bezels, tyres, mid-cases). Order the profile so it runs around the solid (axis-bottom -> outer -> axis-top)."""
    prof = fillet2d(profile, fillet, closed=closed, steps=fillet_steps) if fillet > 0 else [tuple(p) for p in profile]
    if closed:
        prof = list(prof) + [prof[0]]
    full = abs(angle - 360.0) < 1e-6
    segs = int(segments)
    cols = segs if full else segs + 1
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        if r <= 1e-9:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v] * cols)
        else:
            ring = []
            for j in range(cols):
                a = math.radians(angle) * j / segs
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
            rings.append(ring)
    for i in range(len(rings) - 1):
        A, B = rings[i], rings[i + 1]
        for j in range(segs):
            j2 = (j + 1) % cols
            quad = [A[j], A[j2], B[j2], B[j]]
            uniq = []
            for v in quad:
                if v not in uniq:
                    uniq.append(v)
            if len(uniq) >= 3:
                try:
                    bm.faces.new(uniq)
                except ValueError:
                    pass
    if closed:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-9)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _new_obj(name, bm, material, smooth_angle, location)


def extrude(outline, depth, name='HERO_part', material=None, fillet=0.0, bevel=0.0, location=(0, 0, 0),
            smooth_angle=30.0):
    """Extrude a closed 2D outline [(x, y), ...] up +Z by depth. fillet rounds the outline corners; bevel>0 adds a
    bevel modifier of that width on the top/bottom edges."""
    pts = fillet2d(outline, fillet, True) if fillet > 0 else [tuple(p) for p in outline]
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, 0.0)) for x, y in pts]
    f = bm.faces.new(vs)
    bm.normal_update()
    if f.normal.z > 0:
        f.normal_flip()
    ext = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [e for e in ext['geom'] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=top, vec=(0, 0, depth))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = _new_obj(name, bm, material, smooth_angle, location)
    if bevel > 0:
        _bevel_mod(o, bevel, 3, 30)
    return o


def _frames_along(path, up=(0, 0, 1), closed=False):
    P = [Vector(p) for p in path]
    n = len(P)
    T = []
    for i in range(n):
        if closed:
            t = P[(i + 1) % n] - P[i - 1]
        else:
            t = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        T.append(t.normalized())
    U = Vector(up).normalized()
    nrm = U - T[0] * U.dot(T[0])
    if nrm.length < 1e-6:
        nrm = Vector((1, 0, 0)) - T[0] * T[0].x
    nrm.normalize()
    frames = []
    for i in range(n):
        if i:
            # parallel transport
            axis = T[i - 1].cross(T[i])
            if axis.length > 1e-9:
                ang = math.acos(max(-1.0, min(1.0, T[i - 1].dot(T[i]))))
                nrm = Matrix.Rotation(ang, 3, axis.normalized()) @ nrm
            nrm = (nrm - T[i] * nrm.dot(T[i])).normalized()
        frames.append((P[i], T[i], nrm, T[i].cross(nrm)))
    return frames


def sweep(path, section, name='HERO_part', material=None, closed=False, up=(0, 0, 1), cap=True, smooth_angle=40.0,
          scale=None):
    """Sweep a closed 2D section [(x, y), ...] along a 3D path [(x,y,z), ...]. The section's x runs across the
    path's side vector, y along `up` (kept with parallel transport). closed=True joins the path end to its start.
    scale: optional list of per-point scale factors (taper)."""
    frames = _frames_along(path, up, closed)
    bm = bmesh.new()
    rings = []
    for i, (p, t, nup, side) in enumerate(frames):
        k = scale[i] if scale else 1.0
        rings.append([bm.verts.new(p + side * (x * k) + nup * (y * k)) for x, y in section])
    m = len(section)
    n = len(rings)
    for i in range(n if closed else n - 1):
        A, B = rings[i], rings[(i + 1) % n]
        for j in range(m):
            bm.faces.new((A[j], A[(j + 1) % m], B[(j + 1) % m], B[j]))
    if cap and not closed:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _new_obj(name, bm, material, smooth_angle)


def loft(sections, name='HERO_part', material=None, cap=True, closed_sections=True, smooth_angle=60.0):
    """Skin through a list of sections, each a list of 3D points (all the same count, same winding). cap closes the
    first and last sections. Use subsurf(obj) afterwards for smooth bodies."""
    bm = bmesh.new()
    rings = [[bm.verts.new(Vector(p)) for p in sec] for sec in sections]
    m = len(rings[0])
    span = m if closed_sections else m - 1
    for A, B in zip(rings, rings[1:]):
        for j in range(span):
            bm.faces.new((A[j], A[(j + 1) % m], B[(j + 1) % m], B[j]))
    if cap and closed_sections:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _new_obj(name, bm, material, smooth_angle)


def rounded_box(size=(0.1, 0.1, 0.1), radius=0.002, location=(0, 0, 0), name='HERO_box', material=None, segments=4):
    """Box of `size` (m) centred on location, every edge rounded by `radius` (bevel modifier, weighted normals)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    o = _new_obj(name, bm, material, 30.0, location)
    if radius > 0:
        bevel(o, radius, segments, 30)
    return o


def cylinder(radius=0.05, depth=0.1, fillet=0.0, segments=64, location=(0, 0, 0), name='HERO_cylinder', material=None):
    """Upright cylinder along +Z with filleted rims. Its BASE is at location (it grows up by depth; not centred)."""
    return revolve([(0, 0), (radius, 0), (radius, depth), (0, depth)], segments, name, material, fillet,
                   location=location)


def text(body, size=0.01, depth=0.0002, location=(0, 0, 0), rotation=(0, 0, 0), material=None, align='CENTER',
         name='HERO_text', bevel_depth=0.0):
    """3D text (built-in font), lying in XY facing +Z; rotate to place. size = cap height-ish in m."""
    _remove_obj(name)
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.size = size
    cu.extrude = depth / 2
    cu.bevel_depth = bevel_depth
    cu.align_x = align
    cu.align_y = 'CENTER'
    o = _link(bpy.data.objects.new(name, cu))
    o.location = Vector(location)
    o.rotation_euler = rotation
    if material is not None:
        cu.materials.append(material)
    return o


def strip_on(target, path, width=0.004, axis='Z', side=1, offset=0.0015, material=None, name='HERO_strip'):
    """A thin ribbon laid onto `target`'s surface along `path` (3D points; the coordinate along `axis` is ignored):
    each point is ray-cast onto the surface from the `side` (+1/-1) of `axis`. For panel gaps, shut lines, lamp
    slits, DRLs, pinstripes, trim. offset lifts it off the surface (m)."""
    _remove_obj(name)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ai = 'XYZ'.index(axis.upper())
    mw = target.matrix_world
    inv = mw.inverted()
    d_world = Vector([0, 0, 0])
    d_world[ai] = -float(side)
    P = [Vector(p) for p in path]
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
        t[ai] = 0.0
        t = t.normalized() if t.length > 1e-9 else Vector((1, 0, 0))
        across = t.cross(Vector(d_world)).normalized() * (width / 2)
        row = []
        for q in (p - across, p + across):
            o = q.copy()
            o[ai] = float(side) * 1e4
            lo, ld = inv @ o, (inv.to_3x3() @ d_world).normalized()
            hit, loc, nrm, _ = target.ray_cast(lo, ld, distance=2e4, depsgraph=dg)
            if hit:
                wl = mw @ loc
                wn = (mw.to_3x3().inverted().transposed() @ nrm).normalized()
                row.append(bm.verts.new(wl + wn * offset))
            else:
                row.append(None)
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        if None not in a and None not in b:
            bm.faces.new((a[0], b[0], b[1], a[1]))
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    o = _new_obj(name, bm, material, 180.0)
    return o


def bevel(obj, width=None, segments=3, angle=30.0, harden=True):
    """Bevel modifier (edges sharper than `angle`) + weighted normals + smooth shading: crisp edges with a soft
    highlight. width None = 1.5% of the object's smallest dimension."""
    if width is None:
        d = obj.dimensions
        dims = [x for x in (d.x, d.y, d.z) if x > 1e-6] or [0.01]
        width = 0.015 * min(dims)
    md = obj.modifiers.new('Bevel', 'BEVEL')
    md.width = float(width)
    md.segments = int(segments)
    md.limit_method = 'ANGLE'
    md.angle_limit = math.radians(angle)
    md.profile = 0.6
    md.use_clamp_overlap = True
    try:
        md.miter_outer = 'MITER_ARC'
        md.harden_normals = bool(harden)
    except (AttributeError, TypeError):
        pass
    smooth(obj, 180.0 if harden else angle)
    wn = obj.modifiers.new('WeightedNormal', 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    try:
        wn.mode = 'FACE_AREA'
    except TypeError:
        pass
    return obj


_bevel_mod = bevel


def smooth(obj, angle=30.0):
    """Smooth shading; edges sharper than `angle` degrees stay sharp."""
    me = obj.data
    if not isinstance(me, bpy.types.Mesh):
        return obj
    me.shade_smooth()
    if angle < 180:
        try:
            me.set_sharp_from_angle(angle=math.radians(angle))
        except (AttributeError, TypeError):
            pass
    return obj


def subsurf(obj, levels=2, render_levels=None):
    """Subdivision surface modifier (Catmull-Clark)."""
    md = obj.modifiers.new('Subsurf', 'SUBSURF')
    md.levels = int(levels)
    md.render_levels = int(render_levels if render_levels is not None else levels)
    return obj


def solidify(obj, thickness=0.002, offset=-1.0):
    """Give a surface real thickness (m) - windows, shells, straps, panels. offset -1 grows inward, 1 outward."""
    md = obj.modifiers.new('Solidify', 'SOLIDIFY')
    md.thickness = float(thickness)
    md.offset = float(offset)
    md.use_even_offset = True
    md.use_quality_normals = True
    return obj


def mirror(obj, axis='X', merge=True):
    """Mirror modifier across the object's local axis (model half a car/face, mirror the rest)."""
    md = obj.modifiers.new('Mirror', 'MIRROR')
    md.use_axis = [a in axis.upper() for a in 'XYZ']
    md.use_clip = True
    md.use_mirror_merge = merge
    return obj


def apply(obj):
    """Bake the object's modifier stack into its mesh (no operators)."""
    dg = bpy.context.evaluated_depsgraph_get()
    oe = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(oe, preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return obj


def cut(obj, cutter, keep=False, op='DIFFERENCE'):
    """Boolean obj - cutter (op 'DIFFERENCE'), or 'INTERSECT' / 'UNION', applied (exact solver). The cutter is
    deleted unless keep=True. INTERSECT of a side-profile extrusion and a top-view extrusion gives shaped parts
    (lugs, handles, car pillars) in two calls."""
    md = obj.modifiers.new('Cut', 'BOOLEAN')
    md.operation = op
    md.object = cutter
    try:
        md.solver = 'EXACT'
    except (AttributeError, TypeError):
        pass
    apply(obj)  # bakes the whole stack (modifiers before the cut included)
    if keep:
        cutter.hide_render = True
        cutter.display_type = 'WIRE'
    else:
        bpy.data.objects.remove(cutter, do_unlink=True)
    return obj


def ring_array(obj, count=12, axis='Z', center=(0, 0, 0), include_original=True):
    """Copies of obj (sharing its mesh) rotated evenly about an axis through center. Returns the LIST
    [obj, copies...] (include_original=False drops obj)."""
    bpy.context.view_layer.update()  # matrix_world of a just-made object is stale until the scene updates
    out = [obj] if include_original else []
    c = Vector(center)
    for i in range(1, count):
        R = Matrix.Rotation(2 * math.pi * i / count, 4, axis.upper())
        o = obj.copy()
        _link(o, obj.users_collection[0] if obj.users_collection else None)
        o.matrix_world = Matrix.Translation(c) @ R @ Matrix.Translation(-c) @ obj.matrix_world
        out.append(o)
    return out


def parent(children, parent_obj):
    """Parent objects to parent_obj, keeping where they are."""
    bpy.context.view_layer.update()
    for ch in ([children] if isinstance(children, bpy.types.Object) else children):
        mw = ch.matrix_world.copy()
        ch.parent = parent_obj
        ch.matrix_parent_inverse = parent_obj.matrix_world.inverted()
        ch.matrix_world = mw
    return parent_obj


def transform(objs, location=None, rotation_deg=None, scale=None, pivot=None):
    """Move / turn / scale objects together as one assembly. location = where the pivot goes; rotation_deg = (x, y, z)
    degrees about the pivot (world axes); scale = number or (x, y, z) about the pivot; pivot defaults to the
    group's bounds centre. Only top-level objects of the group are moved (children follow). Returns the objects."""
    obs = _objs(objs)
    if not obs:
        return obs
    bpy.context.view_layer.update()  # matrix_world is stale right after location/rotation changes
    piv = Vector(pivot) if pivot is not None else bounds(obs)[0]
    M = Matrix.Translation(-piv)
    if scale is not None:
        sc = (scale, scale, scale) if isinstance(scale, (int, float)) else tuple(scale)
        M = Matrix.Diagonal((*sc, 1.0)) @ M
    if rotation_deg is not None:
        rx, ry, rz = (math.radians(a) for a in rotation_deg)
        M = (Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(ry, 4, 'Y') @ Matrix.Rotation(rx, 4, 'X')) @ M
    M = Matrix.Translation(Vector(location) if location is not None else piv) @ M
    for o in obs:
        if o.parent is None or o.parent not in obs:
            o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()
    return obs


def scatter(source, count=200, area=(-10.0, 10.0, -10.0, 10.0), avoid=None, scale=(0.8, 1.2), seed=1, z=0.0,
            name='SCATTER'):
    """Many cheap instances of a model, or of the mesh variants under its parent (shelf model_grass_medium_01 holds
    18 clumps 10-30 cm tall: each spot gets one of them; for a meadow use count 3000-5000 with scale=(2, 3.5)), at random spots / turns / sizes inside area = (xmin, xmax, ymin, ymax),
    keeping out of every `avoid` box (xmin, xmax, ymin, ymax). The source is hidden from render. Returns the
    instance objects (collection instances: thousands stay light)."""
    src = _objs(source)
    if not src:
        raise ValueError('scatter: source is empty')
    variants = []
    for o in src:
        kids = [c for c in o.children_recursive if c.type == 'MESH'] if o.type != 'MESH' else []
        variants += kids or ([o] if o.type == 'MESH' else [])
    if not variants:
        raise ValueError('scatter: the source has no meshes')
    bpy.context.view_layer.update()
    for c in [c for c in bpy.data.collections if c.get('studio') == f'scatter:{name}']:
        for o in list(c.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.collections.remove(c)
    _remove_tagged(f'scatter:{name}')
    colls = []
    for i, v in enumerate(variants):
        c = bpy.data.collections.new(f'{name}_src{i}')
        c['studio'] = f'scatter:{name}'
        o = bpy.data.objects.new(f'{name}_src{i}', v.data)
        o.matrix_world = Matrix.Diagonal((*v.matrix_world.to_scale(), 1.0))  # keep its size, drop its placement
        bz = min((o.matrix_world @ Vector(co)).z for co in o.bound_box)
        o.location.z -= bz  # stands on its own origin
        c.objects.link(o)
        colls.append(c)
    for o in src:  # the originals stay in the file but never render
        for x in [o] + list(o.children_recursive):
            x.hide_render = True
            x.hide_viewport = True
    rng = random.Random(seed)
    avoid = avoid or []
    out, tries = [], 0
    holder = _coll()
    while len(out) < count and tries < count * 20:
        tries += 1
        x, y = rng.uniform(area[0], area[1]), rng.uniform(area[2], area[3])
        if any(a[0] <= x <= a[1] and a[2] <= y <= a[3] for a in avoid):
            continue
        e = bpy.data.objects.new(f'{name}_{len(out)}', None)
        e.instance_type = 'COLLECTION'
        e.instance_collection = rng.choice(colls)
        e['studio'] = f'scatter:{name}'
        e.location = (x, y, z)
        e.rotation_euler.z = rng.uniform(0, 2 * math.pi)
        k = rng.uniform(*scale)
        e.scale = (k, k, k)
        holder.objects.link(e)
        out.append(e)
    return out


def drop_to_floor(objs, z=0.0):
    """Move objects together (top-level ones) so the lowest point of the group sits at height z."""
    obs = _objs(objs)
    _, _, lo, _ = bounds(obs)
    dz = z - lo.z
    for o in obs:
        if o.parent is None or o.parent not in obs:
            o.location.z += dz
    bpy.context.view_layer.update()
    return dz
