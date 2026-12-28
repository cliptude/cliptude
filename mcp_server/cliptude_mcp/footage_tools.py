"""MCP footage room tools (free): open the user's own video as a footage project cut into scenes, move the cuts,
pick versions, render clips into one MP4, list presets. Re-shooting a scene is the paid reshoot_scene
(media_tools.py). The server is videos/footage_room.py."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field


def register_footage_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    def _call(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            if body is None:
                return client().request(method, path)
            return client().request(method, path, json_body={k: v for k, v in body.items() if v is not None})
        except Exception as exc:
            return err(exc)

    write = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True)
    read = ToolAnnotations(read_only_hint=True, open_world_hint=False)

    @mcp.tool(title="Create footage project", annotations=write)
    def create_footage_project(
        video_url: Annotated[str, Field(description="Public https link to the user's video (up to 2 GB, 60 min); upload a local file first with start_media_upload")],
        name: Annotated[str | None, Field(max_length=120)] = None,
        autocut: Annotated[bool | None, Field(description="Cut it into scenes at its shot changes (default true); false keeps one scene to cut yourself with set_footage_cuts")] = None,
    ) -> dict[str, Any]:
        """Open the user's own footage to cut and re-shoot: Cliptude copies it, finds its scenes (shot changes) and a picture of each. Free. Poll get_footage_project until status is ready (10 s to a few minutes)."""
        return _call("POST", "/api/v1/footage-projects", {"video_url": video_url, "name": name, "autocut": autocut})

    @mcp.tool(title="Get footage project", annotations=read)
    def get_footage_project(
        project_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """A footage project: its scenes (start_ms, end_ms, picture), each scene's re-shoots (reshoot_scene) and the picked version."""
        return _call("GET", f"/api/v1/footage-projects/{project_id}")

    @mcp.tool(title="List footage projects", annotations=read)
    def list_footage_projects() -> dict[str, Any]:
        """The user's footage projects."""
        return _call("GET", "/api/v1/footage-projects")

    @mcp.tool(title="Set footage cuts", annotations=write)
    def set_footage_cuts(
        project_id: Annotated[str, Field(min_length=8)],
        cuts_ms: Annotated[list[int], Field(max_length=500, description="Where each new scene starts, in ms from the start of the video; replaces all cuts (a cut left out joins its two scenes)")],
    ) -> dict[str, Any]:
        """Move, add or remove scene boundaries. Free."""
        return _call("POST", f"/api/v1/footage-projects/{project_id}/cuts", {"cuts_ms": cuts_ms})

    @mcp.tool(title="Pick footage version", annotations=write)
    def pick_footage_version(
        project_id: Annotated[str, Field(min_length=8)],
        scene: Annotated[int, Field(ge=1)],
        generation_id: Annotated[str | None, Field(description="A finished re-shoot of that scene; omit to go back to the original")] = None,
    ) -> dict[str, Any]:
        """Choose which version of a scene render_footage uses by default. Free."""
        return _call("POST", f"/api/v1/footage-projects/{project_id}/pick", {"scene": scene, "generation_id": generation_id})

    @mcp.tool(title="Render footage", annotations=write)
    def render_footage(
        project_id: Annotated[str, Field(min_length=8)],
        clips: Annotated[list[dict[str, Any]] | None, Field(description='Optional timeline: [{"source": "original" or a re-shoot generation_id, "in_ms", "out_ms", "move": optional free camera move}]. In and out are inside that source. Omit for every scene in order with its picked version. One clip = a trim.')] = None,
        aspect_ratio: Annotated[str | None, Field(description="16:9, 9:16, 1:1 or 4:5 (letterboxed); omit for the video's own shape")] = None,
        layout: Annotated[str | None, Field(description="side_by_side or stacked: the result next to the original moments, for a before-and-after")] = None,
        audio: Annotated[str | None, Field(description="original (the original sound under the same moments; default without clips), clips (each clip's own sound; default with clips) or none")] = None,
    ) -> dict[str, Any]:
        """Join clips of the original and its re-shoots into one MP4, with free camera moves (push in, crash zoom, pans, dutch, handheld). Free. Poll get_footage_render."""
        return _call("POST", f"/api/v1/footage-projects/{project_id}/renders",
                     {"clips": clips, "aspect_ratio": aspect_ratio, "layout": layout, "audio": audio})

    @mcp.tool(title="Get footage render", annotations=read)
    def get_footage_render(
        render_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """A footage render's status and its MP4 url when succeeded."""
        return _call("GET", f"/api/v1/footage-renders/{render_id}")

    @mcp.tool(title="List footage presets", annotations=read)
    def list_footage_presets() -> dict[str, Any]:
        """Camera angles and lighting for reshoot_scene, and the free camera moves for render_footage clips."""
        return _call("GET", "/api/v1/footage-presets")

    @mcp.tool(title="Delete footage project", annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True,
                                                                           open_world_hint=False))
    def delete_footage_project(
        project_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """Delete a footage project (re-shoots and renders already made keep their files). Only when the user asks."""
        return _call("DELETE", f"/api/v1/footage-projects/{project_id}")
