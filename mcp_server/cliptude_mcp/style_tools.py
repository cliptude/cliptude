"""MCP style analysis tools: analyze_video, list_style_analyses, get_style_analysis, apply_style_analysis.

The server (videos/style_training.py) owns the money and the saving: a video already analysed is returned free, a new
analysis is free while the plan's monthly allowance lasts and then costs 15 credits, taken only when it succeeds.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field

STYLE_PATH = "/api/v1/style-analyses"


def register_style_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    def _call(method: str, path: str, body: dict[str, Any] | None = None, params: dict | None = None) -> dict[str, Any]:
        try:
            if body is None:
                return client().request(method, path, params=params)
            return client().request(method, path, json_body={k: v for k, v in body.items() if v is not None})
        except Exception as exc:
            return err(exc)

    @mcp.tool(title="Analyze a video's style",
              annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True))
    def analyze_video(
        url: Annotated[str, Field(min_length=10, max_length=300, description="A YouTube video or Short link (15 s to 40 min)")],
        refresh: Annotated[bool | None, Field(description="Read it again and pay for it even though it is saved (default false)")] = None,
        review_token: Annotated[str | None, Field(description="From the 428 review (detail.review_token), sent only after the user saw the price and said yes in this conversation. Works once.")] = None,
    ) -> dict[str, Any]:
        """Read how a YouTube video or Short is made (pace, footage mix, text, captions, hook, colours, fonts, music, voice) so a short or long video can be made in that style. Saved: the same video is never paid for twice (call list_style_analyses first). New ones are free within the plan's monthly allowance, then 15 credits (a 428 price review first; call again with review_token after the user's OK), taken only when it succeeds. Returns an id: poll get_style_analysis (~30-60 s)."""
        return _call("POST", STYLE_PATH, {"url": url, "refresh": refresh, "review_token": review_token})

    read = ToolAnnotations(read_only_hint=True, open_world_hint=False)

    @mcp.tool(title="List style analyses", annotations=read)
    def list_style_analyses(
        limit: Annotated[int | None, Field(description="1-200 (default 50)")] = None,
    ) -> dict[str, Any]:
        """The user's saved style analyses (id, video, format short/long, summary) and what a new one costs."""
        return _call("GET", STYLE_PATH, params={"limit": int(limit)} if limit else None)

    @mcp.tool(title="Get style analysis", annotations=read)
    def get_style_analysis(
        analysis_id: Annotated[str, Field(min_length=8, description="From analyze_video or list_style_analyses")],
    ) -> dict[str, Any]:
        """Status of a style analysis; when done, the style: summary, visual signature, colours, fonts, overrides, format."""
        return _call("GET", f"{STYLE_PATH}/{analysis_id}")

    @mcp.tool(title="Apply style to a template",
              annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False))
    def apply_style_analysis(
        analysis_id: Annotated[str, Field(min_length=8, description="A finished analysis")],
        template_id: Annotated[str, Field(min_length=8, description="One of the user's templates (list_templates)")],
    ) -> dict[str, Any]:
        """Put a saved style on a template, so long-form videos made with it (create_job) follow that style. Free."""
        return _call("POST", f"{STYLE_PATH}/{analysis_id}/apply", {"template_id": template_id})
