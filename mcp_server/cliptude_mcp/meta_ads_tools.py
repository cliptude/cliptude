"""MCP Meta Ads tools: Meta's own ads MCP server (117 tools: campaigns, ad sets, ads, creatives, media uploads,
insights, catalogs, pixels, audiences, A/B and lift tests, Ad Library) reached through Cliptude's API, which holds
the Meta token (portal/meta_ads_mcp.py). Three generic tools instead of 117 copies, so Meta adding or rewording a
tool never makes the user approve Cliptude's tools again."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any
from urllib.parse import urlencode

from mcp.types import ToolAnnotations
from pydantic import Field


def register_meta_ads_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    def _req(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            if body is None:
                return client().request(method, path)
            return client().request(method, path, json_body={k: v for k, v in body.items() if v is not None})
        except Exception as exc:
            return err(exc)

    @mcp.tool(title="Meta Ads tools", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))
    def meta_ads_tools(
        query: Annotated[str | None, Field(max_length=200, description="Words to filter by, e.g. 'insights', 'create ad', 'upload video'")] = None,
        kind: Annotated[str | None, Field(description="read or write")] = None,
        name: Annotated[str | None, Field(max_length=120, description="One tool's name: returns its full description and input schema")] = None,
    ) -> dict[str, Any]:
        """Whether Meta Ads is connected, and the Meta Ads tools (campaigns, ads, creatives, uploads, insights, catalogs, pixels, audiences, tests, Ad Library). Read a tool by name before calling it with meta_ads_read or meta_ads_write."""
        params = {k: v for k, v in (("q", query), ("kind", kind), ("name", name)) if v}
        return _req("GET", "/api/v1/meta-ads/tools" + (f"?{urlencode(params)}" if params else ""))

    @mcp.tool(title="Meta Ads read", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=True))
    def meta_ads_read(
        tool: Annotated[str, Field(min_length=3, max_length=120, description="A read tool's name from meta_ads_tools")],
        arguments: Annotated[dict[str, Any] | None, Field(description="That tool's arguments, per its input schema")] = None,
    ) -> dict[str, Any]:
        """Run a read-only Meta Ads tool (accounts, campaigns, performance, insights, previews, catalogs, pixels, Ad Library)."""
        return _req("POST", "/api/v1/meta-ads/read", {"tool": tool, "arguments": arguments or {}})

    @mcp.tool(
        title="Meta Ads write",
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=True),
    )
    def meta_ads_write(
        tool: Annotated[str, Field(min_length=3, max_length=120, description="A write tool's name from meta_ads_tools")],
        arguments: Annotated[dict[str, Any] | None, Field(description="That tool's arguments, per its input schema")] = None,
        review_token: Annotated[str | None, Field(description="Only after the user approved the review this call answered with")] = None,
    ) -> dict[str, Any]:
        """Run a Meta Ads tool that changes the ad account (create, upload, update, duplicate, activate, delete). New campaigns, ad sets and ads are created paused. A call that can spend money or delete answers with a review first: show it to the user and send review_token only after they say yes."""
        return _req("POST", "/api/v1/meta-ads/write",
                    {"tool": tool, "arguments": arguments or {}, "review_token": review_token})
