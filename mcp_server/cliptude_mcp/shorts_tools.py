"""MCP clips tools: get_clips, make_clips (9:16 clips cut from a finished long video; videos/clips_service.py).

create_short / get_short were REMOVED Dec 6 2026 (owner's call): they built a 30-90 s short on a Faceless Documentary,
Talking Head or Vector Explainer template in a "1-2 min" bucket those formats do not support (the one customer short,
752b95f8, came out as 16:9 Claim Check slides in a thin band of a 9:16 frame). New shorts come from the short-form
media tools (ugc_video, short_drama, talking_photo, musical_card, ai_influencer in media_tools.py).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field

def register_shorts_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    def _call(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            if body is None:
                return client().request(method, path)
            return client().request(method, path, json_body={k: v for k, v in body.items() if v is not None})
        except Exception as exc:
            return err(exc)

    read = ToolAnnotations(read_only_hint=True, open_world_hint=False)

    @mcp.tool(title="Get clips", annotations=read)
    def get_clips(
        job_id: Annotated[str, Field(min_length=8, description="A finished long video's job id")],
    ) -> dict[str, Any]:
        """9:16 clips cut from a finished long video: each with a hook title, post caption, length and MP4 link, plus a zip."""
        return _call("GET", f"/api/v1/jobs/{job_id}/clips")

    @mcp.tool(title="Make clips",
              annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False))
    def make_clips(
        job_id: Annotated[str, Field(min_length=8, description="A finished, exported long video's job id")],
    ) -> dict[str, Any]:
        """Cut the best moments of a finished long video into 9:16 clips with titles and captions (free). Only builds when they are missing, failed or from an older export; poll get_clips."""
        return _call("POST", f"/api/v1/jobs/{job_id}/clips")
