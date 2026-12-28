"""MCP TikTok Ads tools: TikTok for Business's own MCP server (~400 tools: campaigns, ad groups, ads, Smart+ and GMV
Max, reporting, creatives, catalogs, audiences, Business Center) reached through Cliptude's API, which holds the
user's TikTok token (portal/tiktok_ads_mcp.py). Three generic tools instead of 400 copies, so TikTok adding or
rewording a tool never makes the user approve Cliptude's tools again."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any
from urllib.parse import urlencode

from mcp.types import ToolAnnotations
from pydantic import Field


def register_tiktok_ads_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    def _req(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            if body is None:
                return client().request(method, path)
            return client().request(method, path, json_body={k: v for k, v in body.items() if v is not None})
        except Exception as exc:
            return err(exc)

    @mcp.tool(title="TikTok Ads tools", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))
    def tiktok_ads_tools(
        query: Annotated[str | None, Field(max_length=200, description="Words to filter by, e.g. 'report', 'campaign create', 'video upload'")] = None,
        kind: Annotated[str | None, Field(description="read or write")] = None,
        name: Annotated[str | None, Field(max_length=120, description="One tool's name: returns its full description and input schema")] = None,
    ) -> dict[str, Any]:
        """Whether TikTok Ads is connected, and the TikTok Ads tools (ad accounts, campaigns, ad groups, ads, Smart+, reporting, creatives, catalogs, audiences). Read a tool by name before calling it with tiktok_ads_read or tiktok_ads_write."""
        params = {k: v for k, v in (("q", query), ("kind", kind), ("name", name)) if v}
        return _req("GET", "/api/v1/tiktok-ads/tools" + (f"?{urlencode(params)}" if params else ""))

    @mcp.tool(title="TikTok Ads read", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))
    def tiktok_ads_read(
        tool: Annotated[str, Field(min_length=3, max_length=120, description="A read tool's name from tiktok_ads_tools")],
        arguments: Annotated[dict[str, Any] | None, Field(description="That tool's arguments, per its input schema")] = None,
    ) -> dict[str, Any]:
        """Run a read-only TikTok Ads tool (ad accounts, campaigns, ad groups, ads, performance reports, creatives, catalogs, audiences)."""
        return _req("POST", "/api/v1/tiktok-ads/read", {"tool": tool, "arguments": arguments or {}})

    @mcp.tool(
        title="TikTok Ads write",
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=True),
    )
    def tiktok_ads_write(
        tool: Annotated[str, Field(min_length=3, max_length=120, description="A write tool's name from tiktok_ads_tools")],
        arguments: Annotated[dict[str, Any] | None, Field(description="That tool's arguments, per its input schema")] = None,
        review_token: Annotated[str | None, Field(description="Only after the user approved the review this call answered with")] = None,
    ) -> dict[str, Any]:
        """Run a TikTok Ads tool that changes the ad account (create, upload, update, turn on or off, delete). New campaigns, ad groups and ads are created paused. A call that can spend money or delete answers with a review first: show it to the user and send review_token only after they say yes."""
        return _req("POST", "/api/v1/tiktok-ads/write",
                    {"tool": tool, "arguments": arguments or {}, "review_token": review_token})
