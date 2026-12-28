"""`cliptude 3d`: hosted 3D scenes (Cliptude's Blender, /api/v1/3d-scenes) and `cliptude 3d local` (the Blender on
this computer, nothing uploaded). Same scene code for both."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

EPILOG = (
    "examples (hosted):\n"
    "  cliptude 3d create --name \"Product pedestal\"\n"
    "  cliptude 3d fund <scene_id> --credits 100        (prints the price; approve with --review-token)\n"
    "  cliptude 3d edit <scene_id> --code build.py --revision 0 --operation-id blockout-01 --wait --download out/\n"
    "  cliptude 3d import <scene_id> https://.../chair.glb --revision 1 --fit-m 0.9 --wait\n"
    "  cliptude 3d export <scene_id> --wait --download out/\n"
    "examples (this computer's Blender, free, nothing uploaded):\n"
    "  cliptude 3d local doctor\n"
    "  cliptude 3d local run scene.blend --code build.py\n"
    "  cliptude 3d local import scene.blend chair.glb --fit-m 0.9\n"
    "  cliptude 3d local query scene.blend --code inspect.py\n"
    "  cliptude 3d local export scene.blend\n"
    "Scene code sees bpy, bmesh, mathutils, math, random and `artifacts`; `cliptude 3d guide` explains the rest."
)


def add_parser(sub: Any) -> None:
    p = sub.add_parser("3d", help="3D scenes in Blender: hosted by Cliptude, or `local` on your own Blender (free)",
                       formatter_class=argparse.RawDescriptionHelpFormatter, epilog=EPILOG)
    s = p.add_subparsers(dest="s3_cmd", required=True)
    s.add_parser("guide", help="How to write scene code (runtime, renders, limits)")
    a = s.add_parser("assets", help="Search licence-cleared assets (HDRIs, materials, models, clouds) and library calls")
    a.add_argument("query", nargs="*")
    a.add_argument("--kind", choices=["hdri", "material", "model", "vdb", "image", "font", "library"])
    a.add_argument("--limit", type=int)
    s.add_parser("list", help="Your hosted 3D scenes")
    c = s.add_parser("create", help="A new, empty hosted scene (revision 0)")
    c.add_argument("--name")
    f = s.add_parser("fund", help="Set aside credits for a hosted scene's renders (price review first)")
    f.add_argument("scene_id")
    f.add_argument("--credits", type=int, default=100)
    f.add_argument("--review-token", help="Approve the review the first call printed")
    rl = s.add_parser("release", help="Give back the credits a hosted scene has not used")
    rl.add_argument("scene_id")
    g = s.add_parser("get", help="A hosted scene: revision, objects, history, .blend link")
    g.add_argument("scene_id")
    g.add_argument("--download-blend", help="Save the current revision's .blend to this path")
    for name, helptext in (("query", "Run code on the current revision; nothing is saved"),
                           ("edit", "Run code that changes the scene; saved as the next revision")):
        q = s.add_parser(name, help=helptext)
        q.add_argument("scene_id")
        q.add_argument("--code", required=True, help="A .py file, or - for stdin")
        if name == "edit":
            q.add_argument("--revision", type=int, required=True, help="The revision your code was written against")
        q.add_argument("--operation-id", help="Stable key such as add-key-light-01 (retries reuse it)")
        _wait_args(q)
    im = s.add_parser("import", help="Bring a model file (public https link) into a hosted scene")
    im.add_argument("scene_id")
    im.add_argument("url", help="GLB/GLTF/FBX/OBJ/STL/PLY/USD link (upload a local file with `cliptude media upload`)")
    im.add_argument("--revision", type=int, required=True)
    im.add_argument("--name")
    im.add_argument("--format")
    im.add_argument("--fit-m", type=float, help="Scale so the longest side is this many metres")
    im.add_argument("--operation-id")
    _wait_args(im)
    ex = s.add_parser("export", help="A GLB of the hosted scene's current revision")
    ex.add_argument("scene_id")
    ex.add_argument("--operation-id")
    _wait_args(ex)
    op = s.add_parser("op", help="An operation's status, result, errors and files")
    op.add_argument("operation", help="Its id, or your operation id with --scene")
    op.add_argument("--scene")
    _wait_args(op)
    d = s.add_parser("delete", help="Delete a hosted scene and its files")
    d.add_argument("scene_id")

    lo = s.add_parser("local", help="Run scenes on the Blender installed on this computer (free, nothing uploaded)",
                      formatter_class=argparse.RawDescriptionHelpFormatter, epilog=EPILOG)
    ls = lo.add_subparsers(dest="local_cmd", required=True)
    ls.add_parser("doctor", help="Find this computer's Blender and check its version")
    for name, helptext in (("query", "Run code on a .blend; nothing is saved"),
                           ("run", "Run code that changes a .blend (made when missing; the old one kept as .blend1)")):
        q = ls.add_parser(name, help=helptext)
        q.add_argument("scene", help="The .blend file")
        q.add_argument("--code", required=True, help="A .py file, or - for stdin")
        _local_args(q)
    li = ls.add_parser("import", help="Bring a model file into a .blend (made when missing)")
    li.add_argument("scene")
    li.add_argument("model", help="A GLB/GLTF/FBX/OBJ/STL/PLY/USD file")
    li.add_argument("--name")
    li.add_argument("--format")
    li.add_argument("--fit-m", type=float)
    _local_args(li)
    le = ls.add_parser("export", help="A GLB of a .blend")
    le.add_argument("scene")
    _local_args(le)


def _wait_args(p) -> None:
    p.add_argument("--wait", action="store_true", help="Wait until it finishes")
    p.add_argument("--download", help="With --wait: save the published files into this folder")


def _local_args(p) -> None:
    p.add_argument("--out", help="Folder for published files (default <scene>_files/<time>-<operation>/)")
    p.add_argument("--timeout", type=int, default=1800, help="Seconds before Blender is stopped (default 1800)")


def _code(path: str) -> str:
    return sys.stdin.read() if path == "-" else Path(path).expanduser().read_text(encoding="utf-8")


def _print(payload) -> None:
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")


def run_local(args) -> None:
    from cliptude_mcp import blender_local

    if args.local_cmd == "doctor":
        out = blender_local.doctor()
        _print(out)
        if not out["ok"]:
            raise SystemExit(1)
        return
    try:
        out = blender_local.run(
            args.scene, mode=args.local_cmd, code=_code(args.code) if getattr(args, "code", None) else "",
            model=getattr(args, "model", None), name=getattr(args, "name", None), fit_m=getattr(args, "fit_m", None),
            fmt=getattr(args, "format", None), out_dir=args.out, timeout=args.timeout)
    except (OSError, ValueError) as exc:
        _print({"ok": False, "error": {"code": "BAD_INPUT", "message": str(exc)}})
        raise SystemExit(2)
    _print(out)
    if not out.get("ok"):
        raise SystemExit(1)


def _wait(client, op: dict[str, Any]) -> dict[str, Any]:
    while op.get("status") in ("queued", "running"):
        time.sleep(3)
        op = client.request("GET", f"/api/v1/3d-operations/{op['id']}")
    return op


def _download(op: dict[str, Any], folder: str) -> None:
    import httpx

    dest = Path(folder).expanduser()
    dest.mkdir(parents=True, exist_ok=True)
    for a in op.get("artifacts") or []:
        target = dest / a["name"]
        with httpx.stream("GET", a["url"], timeout=600, follow_redirects=True) as r:
            r.raise_for_status()
            with open(target, "wb") as fh:
                for chunk in r.iter_bytes():
                    fh.write(chunk)
        a["saved"] = str(target)


def _finish(client, args, op: dict[str, Any]) -> None:
    if getattr(args, "wait", False):
        op = _wait(client, op)
        if args.download and op.get("status") == "succeeded":
            _download(op, args.download)
    _print(op)
    if op.get("status") in ("failed", "timed_out"):
        raise SystemExit(1)


def run_hosted(client, args) -> None:
    cmd = args.s3_cmd
    body = lambda **kw: {k: v for k, v in kw.items() if v is not None}  # noqa: E731
    if cmd == "guide":
        _print(client.request("GET", "/api/v1/3d-scenes/guide"))
    elif cmd == "assets":
        from urllib.parse import urlencode

        q = urlencode({k: v for k, v in (("q", " ".join(args.query)), ("kind", args.kind), ("limit", args.limit)) if v})
        _print(client.request("GET", "/api/v1/3d-scenes/assets" + (f"?{q}" if q else "")))
    elif cmd == "list":
        _print(client.request("GET", "/api/v1/3d-scenes"))
    elif cmd == "create":
        _print(client.request("POST", "/api/v1/3d-scenes", json_body=body(name=args.name)))
    elif cmd == "fund":
        _print(client.request("POST", f"/api/v1/3d-scenes/{args.scene_id}/budget",
                              json_body=body(credits=args.credits, review_token=args.review_token)))
    elif cmd == "release":
        _print(client.request("DELETE", f"/api/v1/3d-scenes/{args.scene_id}/budget"))
    elif cmd == "get":
        scene = client.request("GET", f"/api/v1/3d-scenes/{args.scene_id}")
        if args.download_blend:
            if not scene.get("blend_url"):
                raise SystemExit(scene.get("renders_only") or "This scene is still empty (revision 0): nothing to "
                                 "download.")
            import httpx

            r = httpx.get(scene["blend_url"], timeout=600, follow_redirects=True)
            r.raise_for_status()
            Path(args.download_blend).expanduser().write_bytes(r.content)
            scene["saved"] = str(Path(args.download_blend).expanduser())
        _print(scene)
    elif cmd in ("query", "edit"):
        path = "query" if cmd == "query" else "run"
        _finish(client, args, client.request("POST", f"/api/v1/3d-scenes/{args.scene_id}/{path}", json_body=body(
            code=_code(args.code), revision=getattr(args, "revision", None), operation_id=args.operation_id)))
    elif cmd == "import":
        _finish(client, args, client.request("POST", f"/api/v1/3d-scenes/{args.scene_id}/import", json_body=body(
            url=args.url, revision=args.revision, name=args.name, format=args.format, fit_m=args.fit_m,
            operation_id=args.operation_id)))
    elif cmd == "export":
        _finish(client, args, client.request("POST", f"/api/v1/3d-scenes/{args.scene_id}/export",
                                             json_body=body(operation_id=args.operation_id)))
    elif cmd == "op":
        path = f"/api/v1/3d-scenes/{args.scene}/operations/{args.operation}" if args.scene else \
            f"/api/v1/3d-operations/{args.operation}"
        _finish(client, args, client.request("GET", path))
    elif cmd == "delete":
        _print(client.request("DELETE", f"/api/v1/3d-scenes/{args.scene_id}"))
