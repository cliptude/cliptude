"""MCP product tools: save_product, list_products, delete_product (free). A product is its photos, name, details,
page, price and call to action, reused by product_photoshoot, ad_creatives, ugc_video, short_drama (drama ads) and
remix_video through product_id. The server is videos/products.py."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from mcp.types import ToolAnnotations
from pydantic import Field


def register_product_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    def _call(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            if body is None:
                return client().request(method, path)
            return client().request(method, path, json_body={k: v for k, v in body.items() if v is not None})
        except Exception as exc:
            return err(exc)

    @mcp.tool(title="Save product", annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False,
                                                                 open_world_hint=True))
    def save_product(
        name: Annotated[str | None, Field(max_length=120, description="The product's name (read from page_url if omitted)")] = None,
        image_urls: Annotated[list[str] | None, Field(description="1-4 public https photos, the packshot first (read from page_url if omitted)")] = None,
        page_url: Annotated[str | None, Field(description="The product page (any store): enough on its own, its name, details, price and photos are read")] = None,
        description: Annotated[str | None, Field(max_length=2000, description="What it is and does, who it is for")] = None,
        price: Annotated[str | None, Field(max_length=60, description="e.g. '$29' (used as the offer in ad_creatives)")] = None,
        call_to_action: Annotated[str | None, Field(max_length=80, description="e.g. 'Shop at kora.com' (a drama ad's end card)")] = None,
        product_id: Annotated[str | None, Field(description="Update this saved product instead of saving a new one")] = None,
    ) -> dict[str, Any]:
        """Save a product once to reuse by product_id in product_photoshoot, ad_creatives, ugc_video, short_drama (drama ads) and remix_video. Free."""
        return _call("POST", "/api/v1/products", {"name": name, "image_urls": image_urls, "page_url": page_url,
                                                  "description": description, "price": price,
                                                  "call_to_action": call_to_action, "product_id": product_id})

    @mcp.tool(title="List products", annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False))
    def list_products() -> dict[str, Any]:
        """The user's saved products (id, name, photos) for product_id."""
        return _call("GET", "/api/v1/products")

    @mcp.tool(title="Delete product", annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True,
                                                                   open_world_hint=False))
    def delete_product(
        product_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """Delete a saved product (ads already made with it stay). Only when the user asks."""
        return _call("DELETE", f"/api/v1/products/{product_id}")
