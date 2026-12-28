"""MCP 3D scene tools (the GPU time is charged from a per-scene credit budget): hosted Blender scenes built by running Blender Python, one committed revision
per edit, renders published as PNG/JPEG/MP4, the user's own model files imported, GLB export. The server is
videos/scene3d/; how to write scene code comes back from get_3d_scene_guide (kept out of these descriptions so a
wording change never asks the user to approve the tools again)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any
from urllib.parse import quote

from mcp.types import ToolAnnotations
from pydantic import Field


def register_scene3d_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    def _call(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            if body is None:
                return client().request(method, path)
            return client().request(method, path, json_body={k: v for k, v in body.items() if v is not None})
        except Exception as exc:
            return err(exc)

    write = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True)
    read = ToolAnnotations(read_only_hint=True, open_world_hint=False)

    @mcp.tool(title="3D scene guide", annotations=read)
    def get_3d_scene_guide() -> dict[str, Any]:
        """How to build a Cliptude 3D scene: the Blender runtime, the edit loop, publishing renders, limits. Read once before the first edit."""
        return _call("GET", "/api/v1/3d-scenes/guide")

    @mcp.tool(title="Search 3D assets", annotations=read)
    def search_3d_assets(
        query: Annotated[str | None, Field(max_length=200, description="Words, e.g. 'sunset sky', 'asphalt', 'tree', 'apollo', 'rocket launch', 'car'")] = None,
        kind: Annotated[str | None, Field(description="hdri, material, model, vdb, image, font, or library (premium library calls)")] = None,
        limit: Annotated[int | None, Field(ge=1, le=50)] = None,
    ) -> dict[str, Any]:
        """Licence-cleared assets (HDRIs, PBR materials, models, cloud volumes, maps, fonts) and premium library calls for 3D scene code, each with the line of code that uses it."""
        params = "&".join(f"{k}={quote(str(v))}" for k, v in (("q", query), ("kind", kind), ("limit", limit)) if v)
        return _call("GET", "/api/v1/3d-scenes/assets" + (f"?{params}" if params else ""))

    @mcp.tool(title="Create 3D scene", annotations=write)
    def create_3d_scene(
        name: Annotated[str | None, Field(max_length=120)] = None,
    ) -> dict[str, Any]:
        """A new, empty hosted Blender scene (revision 0). Fund its renders with fund_3d_scene, then build it with edit_3d_scene."""
        return _call("POST", "/api/v1/3d-scenes", {"name": name})

    @mcp.tool(title="Fund 3D scene", annotations=write)
    def fund_3d_scene(
        project_id: Annotated[str, Field(min_length=8)],
        credits: Annotated[int, Field(ge=20, le=2000, description="Credits to set aside for this scene's renders (about 100 is plenty for a session; what is not used comes back)")],
        review_token: Annotated[str | None, Field(description="Only after the user approved the review this call answered with")] = None,
    ) -> dict[str, Any]:
        """Set aside credits for a 3D scene's GPU time, once. The first call answers with a price review (nothing charged): show it to the user and send review_token only after they say yes."""
        return _call("POST", f"/api/v1/3d-scenes/{project_id}/budget", {"credits": credits, "review_token": review_token})

    @mcp.tool(title="Release 3D scene budget", annotations=write)
    def release_3d_scene_budget(
        project_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """Give back the credits a 3D scene has not used."""
        return _call("DELETE", f"/api/v1/3d-scenes/{project_id}/budget")

    @mcp.tool(title="List 3D scenes", annotations=read)
    def list_3d_scenes() -> dict[str, Any]:
        """The user's 3D scenes."""
        return _call("GET", "/api/v1/3d-scenes")

    @mcp.tool(title="Get 3D scene", annotations=read)
    def get_3d_scene(
        project_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """A 3D scene: its revision, objects (names, sizes, positions), camera, history, any running operation and its .blend download."""
        return _call("GET", f"/api/v1/3d-scenes/{project_id}")

    @mcp.tool(title="Query 3D scene", annotations=write)
    def query_3d_scene(
        project_id: Annotated[str, Field(min_length=8)],
        code: Annotated[str, Field(min_length=1, max_length=262144, description="Blender Python run on the current revision; set `result` to what you need. Nothing is saved (a test render published with artifacts is kept)")],
        operation_id: Annotated[str | None, Field(max_length=80)] = None,
    ) -> dict[str, Any]:
        """Inspect a 3D scene (names, sizes, materials, RNA) or make a test render without changing it. Uses the scene's render budget. Poll get_3d_operation."""
        return _call("POST", f"/api/v1/3d-scenes/{project_id}/query", {"code": code, "operation_id": operation_id})

    @mcp.tool(title="Edit 3D scene", annotations=write)
    def edit_3d_scene(
        project_id: Annotated[str, Field(min_length=8)],
        code: Annotated[str, Field(min_length=1, max_length=262144, description="Blender Python that changes the scene (and may publish renders)")],
        revision: Annotated[int, Field(ge=0, description="The revision your code was written against (get_3d_scene); a stale one is refused")],
        operation_id: Annotated[str, Field(min_length=1, max_length=80, description="A stable, descriptive key such as add-key-light-01; reuse it only to retry the identical call")],
    ) -> dict[str, Any]:
        """Change a 3D scene by running Blender Python; success saves it as the next revision. Uses the scene's render budget. Poll get_3d_operation."""
        return _call("POST", f"/api/v1/3d-scenes/{project_id}/run",
                     {"code": code, "revision": revision, "operation_id": operation_id})

    @mcp.tool(title="Import 3D model", annotations=write)
    def import_3d_model(
        project_id: Annotated[str, Field(min_length=8)],
        url: Annotated[str, Field(description="Public https link to a GLB, GLTF (self-contained), FBX, OBJ, STL, PLY or USD/USDZ file, up to 200 MB; upload a local file first with start_media_upload")],
        revision: Annotated[int, Field(ge=0)],
        name: Annotated[str | None, Field(max_length=40, description="Becomes the parent object ASSET_<name>")] = None,
        format: Annotated[str | None, Field(description="glb, gltf, fbx, obj, stl, ply, usd or usdz; omit to read it from the link")] = None,
        fit_m: Annotated[float | None, Field(gt=0, le=1000, description="Scale the model so its longest side is this many metres")] = None,
        operation_id: Annotated[str | None, Field(max_length=80)] = None,
    ) -> dict[str, Any]:
        """Bring the user's own 3D model into a scene as one object standing at the origin; saved as the next revision. Uses the scene's render budget. Poll get_3d_operation."""
        return _call("POST", f"/api/v1/3d-scenes/{project_id}/import",
                     {"url": url, "revision": revision, "name": name, "format": format, "fit_m": fit_m,
                      "operation_id": operation_id})

    @mcp.tool(title="Export 3D scene", annotations=write)
    def export_3d_scene(
        project_id: Annotated[str, Field(min_length=8)],
        operation_id: Annotated[str | None, Field(max_length=80)] = None,
    ) -> dict[str, Any]:
        """A GLB file of the scene's current revision (procedural shaders and world lighting may not carry over). The editable .blend is blend_url on get_3d_scene. Uses the scene's render budget. Poll get_3d_operation."""
        return _call("POST", f"/api/v1/3d-scenes/{project_id}/export", {"operation_id": operation_id})

    @mcp.tool(title="Get 3D operation", annotations=read)
    def get_3d_operation(
        operation: Annotated[str, Field(min_length=1, description="The operation's id, or the operation_id you chose (then project_id is needed)")],
        project_id: Annotated[str | None, Field(min_length=8)] = None,
    ) -> dict[str, Any]:
        """A 3D operation's status, result, printed output, error and published files (renders, GLB)."""
        if project_id:
            return _call("GET", f"/api/v1/3d-scenes/{project_id}/operations/{operation}")
        return _call("GET", f"/api/v1/3d-operations/{operation}")

    @mcp.tool(title="Delete 3D scene", annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True,
                                                                     open_world_hint=False))
    def delete_3d_scene(
        project_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """Delete a 3D scene and all its files. Only when the user asks."""
        return _call("DELETE", f"/api/v1/3d-scenes/{project_id}")


def register_local_blender_tools(mcp: Any) -> None:
    """The user's own Blender (stdio server on their computer only: never registered on the hosted HTTP server,
    where a path would point at Cliptude's machine)."""
    from cliptude_mcp import blender_local

    local = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)

    @mcp.tool(title="Local Blender check", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def local_blender_doctor() -> dict[str, Any]:
        """Find the Blender installed on this computer and check its version (4.2 or newer)."""
        return blender_local.doctor()

    @mcp.tool(title="Run local Blender", annotations=local)
    def run_local_blender(
        scene_path: Annotated[str, Field(min_length=1, description="A .blend file on this computer (an edit or import makes it when missing; the old version is kept as .blend1)")],
        mode: Annotated[str, Field(description="query (nothing saved), run (edit, saved), import (a model file) or export (GLB)")] = "run",
        code: Annotated[str | None, Field(max_length=262144, description="Blender Python, the same as for a hosted scene (bpy, bmesh, mathutils, math, random, artifacts, result)")] = None,
        model_path: Annotated[str | None, Field(description="import: a GLB/GLTF/FBX/OBJ/STL/PLY/USD file on this computer")] = None,
        name: Annotated[str | None, Field(max_length=40)] = None,
        fit_m: Annotated[float | None, Field(gt=0, le=1000)] = None,
        out_dir: Annotated[str | None, Field(description="Folder for published renders/exports (default <scene>_files/<time>-<mode>/)")] = None,
        timeout_s: Annotated[int | None, Field(ge=10, le=86400)] = None,
    ) -> dict[str, Any]:
        """Build, inspect, render or export a 3D scene with the Blender on this computer. Free, nothing is uploaded. Read get_3d_scene_guide for how to write the code."""
        try:
            return blender_local.run(scene_path, mode=mode, code=code or "", model=model_path, name=name, fit_m=fit_m,
                                     out_dir=out_dir, timeout=timeout_s or blender_local.DEFAULT_TIMEOUT_S, label=mode)
        except (OSError, ValueError) as exc:
            return {"ok": False, "error": {"code": "BAD_INPUT", "message": str(exc)}}
