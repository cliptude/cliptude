"""Runs INSIDE Blender (bpy + stdlib only) for one 3D scene operation. Shipped as text to whichever machine runs
Blender (videos/scene3d/sandbox.py), so it must not import anything from Cliptude.

    blender -b [scene.blend] --factory-startup --disable-autoexec -noaudio --python-exit-code 3 \
        --python bpy_runner.py -- job.json

job.json:
  mode          "query" (inspect, nothing saved) | "run" (edit, the scene is saved) | "import" | "export"
  code          the user's Python (bpy). It sees bpy, bmesh, mathutils, math, random, `artifacts` and sets `result`.
  fresh         true at revision 0: start from an empty scene (no default cube, camera or light)
  out_blend     where the edited scene is saved (run / import)
  artifacts_dir where published files go
  result_path   where this script writes its report
  imports       [{"path", "format", "name", "fit_m"?}]          (import: one model, parented under ASSET_<name>)
  export        {"format": "glb", "name": "scene.glb"}        (export)
  gpu           true: point Cycles at the GPU if there is one
  kits          {"studio": "<python source>"}: Cliptude helper modules, each exposed to the code under its name
  assets        {"<shelf id>": {"root": folder, "kind": "hdri|material|model|vdb|image|font", "main": rel,
                 "maps": {"diffuse": rel, ...}?}}: licence-cleared files already on disk, exposed as `assets`
  library       {"dir": folder holding cliptude3d/, "packs": [asset roots], "calls": ["premium.cars.road_chase", ...]}:
                the premium library, exposed as `lib` with ONLY the catalogue's calls (no modules, no file paths)
  no_models     true: refuse model/gltf-binary artifacts (scenes holding licensed library models: renders only)
"""
import contextlib
import io
import json
import math
import os
import re
import sys
import traceback

import bpy

MEDIA = {'image/png': (b'\x89PNG',), 'image/jpeg': (b'\xff\xd8',), 'video/mp4': (), 'model/gltf-binary': (b'glTF',)}
NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
MAX_ARTIFACTS = 8
MAX_ARTIFACT_BYTES = 200 * 1024 * 1024
IMPORTERS = {
    'glb': lambda p: bpy.ops.import_scene.gltf(filepath=p),
    'gltf': lambda p: bpy.ops.import_scene.gltf(filepath=p),
    'fbx': lambda p: bpy.ops.import_scene.fbx(filepath=p),
    'obj': lambda p: bpy.ops.wm.obj_import(filepath=p),
    'stl': lambda p: bpy.ops.wm.stl_import(filepath=p),
    'ply': lambda p: bpy.ops.wm.ply_import(filepath=p),
    'usdz': lambda p: bpy.ops.wm.usd_import(filepath=p),
    'usd': lambda p: bpy.ops.wm.usd_import(filepath=p),
}


class Target:
    def __init__(self, box, name, media_type):
        self._box, self.name, self.media_type = box, name, media_type
        self.path = os.path.join(box.root, name)
        self.published = False

    def publish(self):
        self.published = True
        if self not in self._box.published:
            self._box.published.append(self)


class Artifacts:
    """`artifacts.file(name, media_type)` -> a target; render to `target.path`, then `target.publish()`."""

    def __init__(self, root, no_models=False):
        self.root, self.made, self.published, self.no_models = root, [], [], no_models

    def file(self, name, media_type):
        if self.no_models and media_type == 'model/gltf-binary':
            raise ValueError('this scene uses Cliptude\'s licensed 3D library: it can be rendered (PNG, JPEG, MP4) '
                             'but not exported as a model')
        if not isinstance(name, str) or not NAME.match(name):
            raise ValueError('artifact name: 1-64 letters, digits, ".", "_" or "-", starting with a letter or digit')
        if media_type not in MEDIA:
            raise ValueError(f'artifact media_type must be one of {sorted(MEDIA)}')
        if any(t.name == name for t in self.made):
            raise ValueError(f'artifact {name} was already made in this operation')
        if len(self.made) >= MAX_ARTIFACTS:
            raise ValueError(f'at most {MAX_ARTIFACTS} artifacts per operation')
        t = Target(self, name, media_type)
        self.made.append(t)
        return t


def _movie_path(t):
    """Blender may add the frame range to a movie's name (preview.mp40001-0120.mp4): take that file."""
    if os.path.isfile(t.path):
        return t.path
    stem = os.path.basename(t.path)
    cands = [os.path.join(t._box.root, f) for f in os.listdir(t._box.root) if f.startswith(stem.rsplit('.', 1)[0])
             and f != stem]
    cands = [c for c in cands if os.path.isfile(c)]
    if cands:
        best = max(cands, key=os.path.getmtime)
        os.replace(best, t.path)
    return t.path


def check_artifacts(box):
    out = []
    for t in box.published:
        path = _movie_path(t) if t.media_type == 'video/mp4' else t.path
        if not os.path.isfile(path):
            raise RuntimeError(f'artifact {t.name} was published but no file was written to target.path')
        size = os.path.getsize(path)
        if size == 0 or size > MAX_ARTIFACT_BYTES:
            raise RuntimeError(f'artifact {t.name} is {size} bytes (1 byte to {MAX_ARTIFACT_BYTES // 2**20} MB)')
        with open(path, 'rb') as fh:
            head = fh.read(12)
        magics = MEDIA[t.media_type]
        ok = head[4:8] == b'ftyp' if t.media_type == 'video/mp4' else any(head.startswith(m) for m in magics)
        if not ok:
            raise RuntimeError(f'artifact {t.name} is not a {t.media_type} file')
        out.append({'name': t.name, 'media_type': t.media_type, 'size': size})
    return out


def _r(v, n=3):
    return [round(float(x), n) for x in v]


def _world_bbox(objs):
    from mathutils import Vector
    pts = []
    for o in objs:
        if o.type in {'MESH', 'CURVE', 'SURFACE', 'META', 'FONT'} and o.bound_box:
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    if not pts:
        return None
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return lo, hi


def summary():
    scene = bpy.context.scene
    objs = list(scene.objects)
    rows = []
    for o in objs[:200]:
        rows.append({'name': o.name, 'type': o.type, 'location': _r(o.location), 'rotation': _r(o.rotation_euler),
                     'dimensions': _r(o.dimensions), 'parent': o.parent.name if o.parent else None})
    r = scene.render
    return {'objects': rows, 'object_count': len(objs), 'camera': scene.camera.name if scene.camera else None,
            'engine': r.engine, 'resolution': [r.resolution_x, r.resolution_y, r.resolution_percentage],
            'frame_range': [scene.frame_start, scene.frame_end], 'fps': r.fps,
            'materials': len(bpy.data.materials), 'meshes': len(bpy.data.meshes)}


def use_gpu():
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
            try:
                prefs.compute_device_type = kind
            except TypeError:
                continue
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == kind]
            if devs:
                for d in prefs.devices:
                    d.use = d.type == kind
                bpy.context.scene.cycles.device = 'GPU'
                return kind
        prefs.compute_device_type = 'NONE'
    except Exception:
        pass
    return None


def do_import(spec):
    path, fmt, name = spec['path'], spec['format'], spec['name']
    before = set(bpy.data.objects)
    IMPORTERS[fmt](path)
    new = [o for o in bpy.data.objects if o not in before]
    if not new:
        raise RuntimeError('the file has no objects Blender can import')
    root = bpy.data.objects.new(f'ASSET_{name}', None)
    root.empty_display_type = 'PLAIN_AXES'
    bpy.context.scene.collection.objects.link(root)
    for o in new:
        if o.parent is None:
            mw = o.matrix_world.copy()
            o.parent = root
            o.matrix_world = mw
    bpy.context.view_layer.update()
    box = _world_bbox(new)
    if box and spec.get('fit_m'):
        size = max(h - l for l, h in zip(*box))
        if size > 0:
            root.scale = [float(spec['fit_m']) / size] * 3
            bpy.context.view_layer.update()
            box = _world_bbox(new)
    if box:  # stand it on the floor at the origin
        lo, hi = box
        root.location.x -= (lo[0] + hi[0]) / 2
        root.location.y -= (lo[1] + hi[1]) / 2
        root.location.z -= lo[2]
        bpy.context.view_layer.update()
        box = _world_bbox(new)
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    return {'object': root.name, 'parts': len(new),
            'dimensions_m': _r([h - l for l, h in zip(*box)]) if box else None}


class _Calls:
    """One level of `lib`: only the attributes the catalogue lists. Repr names what is there."""

    def __init__(self, path):
        self._path = path

    def __repr__(self):
        names = sorted(k for k in vars(self) if not k.startswith('_'))
        return f'<{self._path}: {", ".join(names)}>'


def library_facade(spec):
    """`lib` for scene code: the catalogue's calls of the premium library (blender_worker/cliptude3d on the 3D
    Explainer branch) and nothing else, so the code never holds a module (or its os, paths, files)."""
    os.environ['CLIPTUDE3D_ASSET_PACKS'] = os.pathsep.join(spec.get('packs') or [])
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    sys.dont_write_bytecode = True
    if spec['dir'] not in sys.path:
        sys.path.insert(0, spec['dir'])
    import importlib
    pkg = importlib.import_module('cliptude3d')
    root = _Calls('lib')
    for dotted in spec.get('calls') or []:
        parts = dotted.split('.')
        obj, ok = pkg, True
        for part in parts:
            if part.startswith('_'):
                ok = False
                break
            obj = getattr(obj, part, None)
            if obj is None:
                ok = False
                break
        if not ok or not callable(obj) or isinstance(obj, type(pkg)):
            continue
        node = root
        for i, part in enumerate(parts[:-1]):
            nxt = node.__dict__.get(part)
            if nxt is None:
                nxt = _Calls('lib.' + '.'.join(parts[:i + 1]))
                setattr(node, part, nxt)
            node = nxt
        setattr(node, parts[-1], obj)
    return root


def _repoint_images(folder):
    """Images an appended .blend points at outside its own folder (Poly Haven trees share maps between folders) are
    found again by file name anywhere under the item's folder; otherwise they render magenta."""
    names = {}
    for dp, _, fns in os.walk(folder):
        for fn in fns:
            names.setdefault(fn, os.path.join(dp, fn))
    for img in bpy.data.images:
        if img.source != 'FILE' or img.packed_file is not None or not img.filepath:
            continue
        if os.path.exists(bpy.path.abspath(img.filepath, library=img.library)):
            continue
        hit = names.get(os.path.basename(bpy.path.abspath(img.filepath)))
        if hit:
            img.filepath = hit
            img.reload()


class Shelf:
    """`assets`: licence-cleared files (Poly Haven CC0, NASA public domain, JangaFX CC0 ...) fetched for this
    operation. Find ids with search_3d_assets. Every call takes the asset id; files never leave the machine."""

    def __init__(self, spec):
        self._spec = spec or {}

    def __repr__(self):
        return f'<assets: {", ".join(sorted(self._spec)) or "none fetched: name an asset id in your code"}>'

    def _get(self, aid, *kinds):
        a = self._spec.get(aid)
        if a is None:
            raise KeyError(f'asset {aid!r} was not fetched: use an id from search_3d_assets, written as a plain '
                           f'string in the code (fetched: {", ".join(sorted(self._spec)) or "none"})')
        if kinds and a.get('kind') not in kinds:
            raise ValueError(f'asset {aid!r} is a {a.get("kind")}, not a {" or ".join(kinds)}')
        return a

    def _file(self, a, rel=None):
        return os.path.join(a['root'], rel or a['main'])

    def ids(self):
        return sorted(self._spec)

    def image(self, aid, colorspace=None):
        a = self._get(aid, 'image', 'hdri')
        img = bpy.data.images.load(self._file(a), check_existing=True)
        if colorspace:
            img.colorspace_settings.name = colorspace
        return img

    def hdri(self, aid, strength=1.0, rotation_deg=0.0, background=True, world_name=None):
        """Light the scene with a CC0 HDRI (Poly Haven): world = environment texture, `rotation_deg` turns the sun.
        background=False keeps the HDRI's light and reflections but shows a flat dark backdrop to the camera."""
        a = self._get(aid, 'hdri')
        scene = bpy.context.scene
        w = bpy.data.worlds.new(world_name or f'WORLD_{aid}')
        scene.world = w
        if w.node_tree is None:  # Blender 5 makes node trees itself; setting use_nodes is deprecated
            w.use_nodes = True
        nt = w.node_tree
        nt.nodes.clear()
        out = nt.nodes.new('ShaderNodeOutputWorld')
        coord = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Rotation'].default_value[2] = math.radians(rotation_deg)
        env = nt.nodes.new('ShaderNodeTexEnvironment')
        env.image = bpy.data.images.load(self._file(a), check_existing=True)
        bg = nt.nodes.new('ShaderNodeBackground')
        bg.inputs['Strength'].default_value = strength
        nt.links.new(coord.outputs['Generated'], mp.inputs['Vector'])
        nt.links.new(mp.outputs['Vector'], env.inputs['Vector'])
        nt.links.new(env.outputs['Color'], bg.inputs['Color'])
        if background:
            nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
        else:
            dark = nt.nodes.new('ShaderNodeBackground')
            dark.inputs['Color'].default_value = (0.02, 0.02, 0.022, 1)
            lp = nt.nodes.new('ShaderNodeLightPath')
            mix = nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac'])
            nt.links.new(bg.outputs['Background'], mix.inputs[1])
            nt.links.new(dark.outputs['Background'], mix.inputs[2])
            nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
        return w

    def material(self, aid, name=None, scale=1.0, displacement=0.0):
        """A PBR material from a CC0 texture set (colour, normal, roughness, AO/displacement when present), with
        box-projected coordinates scaled by `scale` (repeats per metre). Assign it: obj.data.materials.append(m)."""
        a = self._get(aid, 'material')
        maps = a.get('maps') or {}
        m = bpy.data.materials.new(name or f'M_{aid}')
        if m.node_tree is None:  # Blender 5 makes node trees itself; setting use_nodes is deprecated
            m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get('Principled BSDF')
        coord = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (scale, scale, scale)
        nt.links.new(coord.outputs['Object'], mp.inputs['Vector'])

        def tex(rel, non_color):
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = bpy.data.images.load(self._file(a, rel), check_existing=True)
            if non_color:
                t.image.colorspace_settings.name = 'Non-Color'
            t.projection = 'BOX'
            t.projection_blend = 0.25
            nt.links.new(mp.outputs['Vector'], t.inputs['Vector'])
            return t
        if maps.get('diffuse'):
            nt.links.new(tex(maps['diffuse'], False).outputs['Color'], bsdf.inputs['Base Color'])
        if maps.get('rough'):
            nt.links.new(tex(maps['rough'], True).outputs['Color'], bsdf.inputs['Roughness'])
        if maps.get('normal'):
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nt.links.new(tex(maps['normal'], True).outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
        if maps.get('disp') and displacement:
            dn = nt.nodes.new('ShaderNodeDisplacement')
            dn.inputs['Scale'].default_value = displacement
            nt.links.new(tex(maps['disp'], True).outputs['Color'], dn.inputs['Height'])
            nt.links.new(dn.outputs['Displacement'], nt.nodes['Material Output'].inputs['Displacement'])
        return m

    def model(self, aid, name=None, location=(0, 0, 0), heading_deg=0.0, fit_m=None):
        """Bring a shelf model into the scene under one parent empty ASSET_<name> standing on the floor at
        `location`, nose turned by `heading_deg`. `fit_m` scales its longest side to that many metres."""
        a = self._get(aid, 'model')
        path = self._file(a)
        before = set(bpy.data.objects)
        if path.lower().endswith('.blend'):
            with bpy.data.libraries.load(path, link=False) as (src, dst):
                want = a.get('objects')
                dst.objects = [n for n in src.objects if not want or n in want]
            for o in dst.objects:
                if o is not None and o.name not in bpy.context.scene.objects:
                    bpy.context.scene.collection.objects.link(o)
            _repoint_images(os.path.dirname(path))
        else:
            IMPORTERS[path.rsplit('.', 1)[-1].lower()](path)
        new = [o for o in bpy.data.objects if o not in before]
        if not new:
            raise RuntimeError(f'asset {aid!r} brought no objects in')
        nm = re.sub(r'[^A-Za-z0-9_]+', '_', name or aid)[:40]
        root = bpy.data.objects.new(f'ASSET_{nm}', None)
        bpy.context.scene.collection.objects.link(root)
        for o in new:
            if o.parent is None:
                mw = o.matrix_world.copy()
                o.parent = root
                o.matrix_world = mw
        bpy.context.view_layer.update()
        box = _world_bbox(new)
        if box and fit_m:
            size = max(h - l for l, h in zip(*box))
            if size > 0:
                root.scale = [float(fit_m) / size] * 3
                bpy.context.view_layer.update()
                box = _world_bbox(new)
        if box:
            lo, hi = box
            root.location.x -= (lo[0] + hi[0]) / 2
            root.location.y -= (lo[1] + hi[1]) / 2
            root.location.z -= lo[2]
        root.location.x += location[0]
        root.location.y += location[1]
        root.location.z += location[2]
        root.rotation_euler.z = math.radians(heading_deg)
        bpy.context.view_layer.update()
        return root

    def vdb(self, aid, name=None, location=(0, 0, 0), scale=1.0, frame_start=1):
        """A CC0 OpenVDB volume (JangaFX smoke/fire/clouds). A numbered sequence plays from `frame_start`."""
        a = self._get(aid, 'vdb')
        vol = bpy.data.volumes.load(self._file(a), check_existing=False)
        if a.get('frames', 1) > 1:
            vol.is_sequence = True
            vol.frame_duration = int(a['frames'])
            vol.frame_start = int(frame_start)
        ob = bpy.data.objects.new(name or f'FX_{aid}', vol)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = location
        ob.scale = (scale, scale, scale)
        return ob

    def font(self, aid):
        """An OFL font for text objects: txt.data.font = assets.font(id)."""
        return bpy.data.fonts.load(self._file(self._get(aid, 'font')), check_existing=True)


def load_kits(kits, assets=None):
    """Each kit becomes a module with bpy, bmesh, mathutils, math, random and the operation's `assets` shelf."""
    import types
    out = {}
    for name, src in (kits or {}).items():
        mod = types.ModuleType(name)
        import bmesh
        import mathutils
        import random
        mod.__dict__.update({'bpy': bpy, 'bmesh': bmesh, 'mathutils': mathutils, 'math': math, 'random': random,
                             'assets': assets})
        exec(compile(src, f'{name}.py', 'exec'), mod.__dict__)
        out[name] = mod
    return out


def deny_network():
    import socket

    def _no(*_a, **_k):
        raise PermissionError('scene code has no network access')
    socket.socket = _no
    socket.create_connection = _no
    socket.getaddrinfo = _no


def main():
    job = json.load(open(sys.argv[sys.argv.index('--') + 1]))
    report = {'ok': False}
    box = Artifacts(job['artifacts_dir'], no_models=bool(job.get('no_models')))
    out = io.StringIO()
    try:
        if job.get('fresh'):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.context.scene.unit_settings.system = 'METRIC'
            # a plain dark-grey world, as Blender's own default file has: library builders (and most scene code)
            # set world nodes and fail on None (first hosted lib run, 3 Dec 2026: road_chase -> photo_sky)
            w = bpy.data.worlds.new('World')
            w.color = (0.05, 0.05, 0.05)
            bpy.context.scene.world = w
        if job.get('gpu'):
            report['gpu'] = use_gpu()
        mode = job['mode']
        extra = {}
        if job.get('library'):  # imported before the network goes: the library's own imports may touch sockets
            extra['lib'] = library_facade(job['library'])
        deny_network()
        scene = bpy.context.scene
        extra['ctx'] = {'frames': max(1, scene.frame_end - scene.frame_start + 1), 'fps': scene.render.fps}
        extra['assets'] = Shelf(job.get('assets'))
        extra.update(load_kits(job.get('kits'), extra['assets']))
        g = {'__name__': '__scene__', 'bpy': bpy, 'math': math, 'artifacts': box, 'result': None, **extra}
        if mode == 'import':
            g['result'] = do_import(job['imports'][0])
        if mode == 'export':
            if job.get('no_models'):
                raise PermissionError('this scene uses Cliptude\'s licensed 3D library: renders only, no GLB export')
            spec = job['export']
            t = box.file(spec.get('name') or 'scene.glb', 'model/gltf-binary')
            bpy.ops.export_scene.gltf(filepath=t.path, export_format='GLB', export_apply=True)
            t.publish()
        code = job.get('code') or ''
        if code.strip():
            import bmesh  # noqa: F401  (offered to the code)
            import mathutils
            import random
            g.update({'bmesh': bmesh, 'mathutils': mathutils, 'random': random})
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                exec(compile(code, 'scene.py', 'exec'), g)
        report['artifacts'] = check_artifacts(box)
        try:
            res = json.loads(json.dumps(g.get('result'), default=str))
        except (TypeError, ValueError):
            res = str(g.get('result'))
        if len(json.dumps(res)) > 64_000:
            res = {'truncated': True, 'preview': json.dumps(res)[:2000]}
        report['result'] = res
        if mode in ('run', 'import'):
            bpy.ops.wm.save_as_mainfile(filepath=job['out_blend'], compress=True, copy=True)
        report['summary'] = summary()
        report['ok'] = True
    except Exception as exc:
        tb = traceback.format_exc()
        lines = [ln for ln in tb.splitlines() if 'bpy_runner.py' not in ln]
        report['error'] = {'code': 'PYTHON_EXCEPTION', 'message': f'{type(exc).__name__}: {exc}'[:2000],
                           'traceback': '\n'.join(lines)[-4000:]}
    report['output'] = out.getvalue()[-8000:]
    with open(job['result_path'], 'w') as fh:
        json.dump(report, fh)


main()
