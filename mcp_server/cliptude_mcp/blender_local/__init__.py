"""3D scenes on the user's own Blender (free, nothing uploaded): the same operations as Cliptude's hosted 3D scenes
(query, edit, import a model, export GLB, publish renders with `artifacts`), run by the Blender installed on this
computer against a .blend file the user owns.

bpy_runner.py, studio_kit.py and shelf.json are the same files hosted scenes use, so code written for a hosted scene runs here unchanged and the other
way round: `studio` (the craft kit) and `assets` (shelf ids, downloaded once from cdn.cliptude.com into
~/.cache/cliptude/scene3d, sha256-checked). `lib`, Cliptude's premium library, is hosted only: some of its models
are licensed for renders on Cliptude's machines, never as files on another computer.

A local scene is one .blend file. An edit or import saves it in place and keeps the previous version beside it as
<name>.blend1 (Blender's own backup convention). Published files go to <name>_files/<time>-<operation>/.
"""
from __future__ import annotations

import ast
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
MODES = ("query", "run", "import", "export")
IMPORT_FORMATS = ("glb", "gltf", "fbx", "obj", "stl", "ply", "usdz", "usd")
DEFAULT_TIMEOUT_S = 1800
CDN = "https://cdn.cliptude.com/assets/"
CACHE = Path(os.environ.get("CLIPTUDE_3D_CACHE") or Path.home() / ".cache" / "cliptude" / "scene3d")
LIB_RE = re.compile(r"(?<![\w.])lib\s*\.")


def _shelf() -> dict[str, dict[str, Any]]:
    return {e["id"]: e for e in json.loads((HERE / "shelf.json").read_text())["items"]}


def _resources(code: str) -> dict[str, Any]:
    """studio + the shelf assets the code names, fetched from the CDN into CACHE."""
    from cliptude_mcp.blender_local import local_run

    kits = {"studio": (HERE / "studio_kit.py").read_text()} if (HERE / "studio_kit.py").is_file() else {}
    shelf, ids = _shelf(), []
    try:
        for node in ast.walk(ast.parse(code or "")):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in shelf \
                    and node.value not in ids:
                ids.append(node.value)
    except SyntaxError:
        pass
    items, specs = [], {}
    for aid in ids[:16]:
        e = shelf[aid]
        items.append({"key": e["key"], "extract": False, "files": [
            {"url": CDN + f["path"], "sha256": f["sha256"], "size": f["size"], "rel": f["rel"]} for f in e["files"]]})
        specs[aid] = {k: e[k] for k in ("key", "kind", "main", "maps", "frames", "objects") if e.get(k)}
    folders = local_run.fetch_items(items, cache=str(CACHE)) if items else {}
    return local_run.resolve_resources({"kits": kits, "assets": specs}, folders)
INSTALL = "https://www.blender.org/download/ (4.2 or newer; 5.x recommended)"


def find_blender() -> str | None:
    """CLIPTUDE_BLENDER, then `blender` on PATH, then the usual install places (newest first)."""
    env = os.environ.get("CLIPTUDE_BLENDER") or os.environ.get("BLENDER_BIN")
    if env and os.path.exists(env):
        return env
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    cands: list[str] = []
    if sys.platform == "darwin":
        cands += ["/Applications/Blender.app/Contents/MacOS/Blender",
                  os.path.expanduser("~/Applications/Blender.app/Contents/MacOS/Blender")]
        cands += sorted(glob.glob("/Applications/Blender*.app/Contents/MacOS/Blender"), reverse=True)
    elif os.name == "nt":
        for root in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
            if root:
                cands += sorted(glob.glob(os.path.join(root, "Blender Foundation", "Blender*", "blender.exe")),
                                reverse=True)
        cands += sorted(glob.glob(os.path.expanduser(r"~\AppData\Local\Programs\Blender*\blender.exe")), reverse=True)
    else:
        cands += ["/snap/bin/blender", "/usr/bin/blender", "/usr/local/bin/blender"]
        cands += sorted(glob.glob("/opt/blender*/blender"), reverse=True)
        cands += sorted(glob.glob(os.path.expanduser("~/blender*/blender")), reverse=True)
    return next((c for c in cands if os.path.exists(c)), None)


def blender_version(blender: str) -> str:
    try:
        out = subprocess.run([blender, "-b", "--factory-startup", "--version"], capture_output=True, text=True,
                             timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    m = re.search(r"Blender (\d+\.\d+(?:\.\d+)?)", out or "")
    return m.group(1) if m else ""


def doctor() -> dict[str, Any]:
    blender = find_blender()
    if not blender:
        return {"ok": False, "blender": None,
                "next": f"Install Blender ({INSTALL}) or set CLIPTUDE_BLENDER to its program file."}
    version = blender_version(blender)
    major = tuple(int(x) for x in version.split(".")[:2]) if version else (0, 0)
    ok = major >= (4, 2)
    return {"ok": ok, "blender": blender, "version": version or "unknown",
            "next": "Ready: cliptude 3d local run <scene.blend> --code <file.py>" if ok else
            f"Blender {version or '?'} is too old for these scenes: install 4.2 or newer ({INSTALL})."}


def run(scene: str, *, mode: str = "run", code: str = "", model: str | None = None, name: str | None = None,
        fit_m: float | None = None, fmt: str | None = None, out_dir: str | None = None,
        timeout: int = DEFAULT_TIMEOUT_S, label: str | None = None) -> dict[str, Any]:
    """One operation on the .blend at ``scene`` with this computer's Blender. Returns the runner's report with the
    saved scene and the published files' local paths."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}")
    blender = find_blender()
    if not blender:
        return {"ok": False, "error": {"code": "NO_BLENDER", "message": f"Blender was not found. Install it "
                                       f"({INSTALL}) or set CLIPTUDE_BLENDER to its program file."}}
    scene_path = Path(scene).expanduser().resolve()
    if scene_path.suffix.lower() != ".blend":
        raise ValueError("the scene must be a .blend file (it is created by the first edit when missing)")
    exists = scene_path.is_file()
    if mode in ("query", "export") and not exists:
        return {"ok": False, "error": {"code": "NO_SCENE", "message": f"{scene_path} does not exist yet: "
                                       "make it with an edit (run) or an import first."}}
    if mode in ("query", "run") and not (code or "").strip():
        raise ValueError("code is required: the Blender Python to run")
    if LIB_RE.search(code or ""):
        return {"ok": False, "error": {"code": "HOSTED_ONLY", "message": (
            "lib (Cliptude's premium library: the film-quality rockets, cars, studio stage, FX) runs only in hosted "
            "scenes (create_3d_scene / edit_3d_scene): some of its models are licensed for renders on Cliptude's "
            "machines, not as files on this computer. Here, use studio (lighting, materials, camera, render presets) "
            "and assets (search_3d_assets).")}}
    try:
        res = _resources(code or "")
    except Exception as exc:  # noqa: BLE001 - a failed download is reported, nothing runs
        return {"ok": False, "error": {"code": "ASSET_FETCH_FAILED", "message": f"Could not fetch the assets the "
                                       f"code names: {str(exc)[:300]}"}}
    imports: list[dict[str, Any]] = []
    if mode == "import":
        if not model:
            raise ValueError("model is required: the path of the 3D file to bring in")
        model_path = Path(model).expanduser().resolve()
        if not model_path.is_file():
            return {"ok": False, "error": {"code": "NO_MODEL", "message": f"{model_path} does not exist."}}
        f = (fmt or model_path.suffix.lstrip(".")).lower()
        if f not in IMPORT_FORMATS:
            raise ValueError(f"model format must be one of {', '.join(IMPORT_FORMATS)}")
        clean = re.sub(r"[^A-Za-z0-9_]+", "_", name or model_path.stem)[:40].strip("_") or "model"
        imports.append({"path": str(model_path), "format": f, "name": clean, "fit_m": fit_m})
    with tempfile.TemporaryDirectory(prefix="cliptude3d-") as tmp:
        from cliptude_mcp.blender_local import local_run

        report = local_run.run_scene(
            os.path.join(tmp, "op"), blender=blender, runner_src=(HERE / "bpy_runner.py").read_text(),
            code=code or "", mode=mode, blend=str(scene_path) if exists else None, imports=imports,
            export={"format": "glb", "name": f"{scene_path.stem}.glb"} if mode == "export" else None,
            timeout=int(timeout), gpu=True, **res)
        if report.get("ok"):
            report.pop("log_tail", None)
        if report.get("ok") and report.get("blend_path"):
            scene_path.parent.mkdir(parents=True, exist_ok=True)
            if exists:
                shutil.copy2(scene_path, scene_path.with_suffix(".blend1"))
            shutil.copy2(report.pop("blend_path"), scene_path)
            report["saved"] = str(scene_path)
            if exists:
                report["previous"] = str(scene_path.with_suffix(".blend1"))
        files = report.get("artifacts") or []
        if files:
            tag = re.sub(r"[^A-Za-z0-9_-]+", "-", label or mode)[:40]
            dest = Path(out_dir).expanduser() if out_dir else \
                scene_path.parent / f"{scene_path.stem}_files" / f"{time.strftime('%Y%m%d-%H%M%S')}-{tag}"
            dest.mkdir(parents=True, exist_ok=True)
            for a in files:
                target = dest / a["name"]
                shutil.move(a.pop("path"), target)
                a["path"] = str(target)
    report["blender"] = blender
    if report.get("ok"):
        report["next"] = "Look at each file in artifacts before calling the scene done." if files else \
            "Render a small preview from the camera and look at it."
    return report
