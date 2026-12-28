"""MCP Creator Stores tools: the user's store at cliptude.me/<handle> (Kelviq is the merchant of record), its products
(any file: a PDF, video, ZIP), prices, publishing, sales and reviews, and the ebook builder that writes a printable
ebook to sell there. The server is creator_stores/api.py (/api/v1/store) and ebooks/api.py (/api/v1/ebooks).

Descriptions stay short and fixed: a changed description makes claude.ai ask the user to approve the connector again.
What to do next comes back in every answer (`next`, plus the cliptude.com/store/... page to check in the browser), and
the recipe is the cliptude-store skill (get_skill("cliptude-store")).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, Literal
from urllib.parse import quote

from mcp.types import ToolAnnotations
from pydantic import Field

STORE_TOOLS: tuple[str, ...] = (
    "get_store", "create_store", "update_store", "list_store_products", "get_store_product", "save_store_product",
    "publish_store_product", "delete_store_product", "start_store_file_upload", "finish_store_file_upload",
    "add_store_product_image", "list_store_sales",
    "create_store_link", "update_store_link", "list_store_links", "store_link_stats",
)
EBOOK_TOOLS: tuple[str, ...] = (
    "ebook_ideas", "create_ebook", "get_ebook", "edit_ebook_outline", "approve_ebook_step", "redo_ebook_page",
    "publish_ebook_to_store",
)

Price = Annotated[float | None, Field(ge=0, le=1000)]


def _seg(value: str) -> str:
    return quote(str(value or "").strip(), safe="")


def register_store_tools(mcp: Any, client: Callable[[], Any], err: Callable[[Exception], dict[str, Any]]) -> None:
    def _call(method: str, path: str, body: dict[str, Any] | None = None, params: dict[str, Any] | None = None):
        try:
            if body is None:
                return client().request(method, path, params={k: v for k, v in (params or {}).items()
                                                              if v not in (None, "")} or None)
            return client().request(method, path, json_body={k: v for k, v in body.items() if v is not None})
        except Exception as exc:
            return err(exc)

    read = ToolAnnotations(read_only_hint=True, open_world_hint=False)
    write = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=True)
    destroy = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=True)

    # --- Store --------------------------------------------------------------------------------------------------

    @mcp.tool(title="Get store", annotations=read)
    def get_store() -> dict[str, Any]:
        """The user's Creator Store (cliptude.me/<handle>): status, public URL, test mode, setup checklist, sales total, pricing rules. Without a store: whether they can open one."""
        out = _call("GET", "/api/v1/store")
        if isinstance(out, dict) and "error" not in out:
            rules = _call("GET", "/api/v1/store/options")
            if isinstance(rules, dict) and "error" not in rules:
                out = {**out, "product_rules": dict(rules)}
        return out

    @mcp.tool(title="Create store", annotations=write)
    def create_store(
        name: Annotated[str, Field(min_length=1, max_length=80, description="Store name, usually the channel name")],
        email: Annotated[str, Field(min_length=3, max_length=254, description="Email for the user's Kelviq account (must not already have one)")],
        handle: Annotated[str | None, Field(max_length=30, description="cliptude.me/<handle>; omit to derive it from the name")] = None,
    ) -> dict[str, Any]:
        """Open the user's store (free on paid plans). Ask the user for name, handle and email first."""
        return _call("POST", "/api/v1/store", {"name": name, "email": email, "handle": handle})

    @mcp.tool(title="Update store", annotations=write)
    def update_store(
        name: Annotated[str | None, Field(max_length=80)] = None,
        handle: Annotated[str | None, Field(max_length=30)] = None,
        bio: Annotated[str | None, Field(max_length=180)] = None,
        youtube_url: Annotated[str | None, Field(max_length=300)] = None,
        accent_color: Annotated[str | None, Field(max_length=7, description="Hex, e.g. #c8452c")] = None,
        theme: Annotated[Literal["dark", "light"] | None, Field()] = None,
        photo_url: Annotated[str | None, Field(max_length=1000, description="https image (copied to Cliptude); \"\" removes it")] = None,
        banner_url: Annotated[str | None, Field(max_length=1000, description="https image (copied to Cliptude); \"\" removes it")] = None,
        featured_product_id: Annotated[str | None, Field(description="A live product to feature; \"\" clears it")] = None,
        default_buy_button_text: Annotated[str | None, Field(max_length=24)] = None,
        default_show_reviews: bool | None = None,
        default_show_buyer_count: bool | None = None,
        checklist: Annotated[dict[str, bool] | None, Field(description="{\"business\": true} / {\"payouts\": true} once the user says that Kelviq step is done")] = None,
    ) -> dict[str, Any]:
        """Change store settings (only the fields given)."""
        return _call("POST", "/api/v1/store/settings", {
            "name": name, "handle": handle, "bio": bio, "youtube_url": youtube_url, "accent_color": accent_color,
            "theme": theme, "photo_url": photo_url, "banner_url": banner_url,
            "featured_product_id": featured_product_id, "default_buy_button_text": default_buy_button_text,
            "default_show_reviews": default_show_reviews, "default_show_buyer_count": default_show_buyer_count,
            "checklist": checklist})

    # --- Products -----------------------------------------------------------------------------------------------

    @mcp.tool(title="List store products", annotations=read)
    def list_store_products() -> dict[str, Any]:
        """Every product in the user's store: status, price, file, sales, public and edit URLs."""
        return _call("GET", "/api/v1/store/products")

    @mcp.tool(title="Get store product", annotations=read)
    def get_store_product(
        product_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """One store product in full (description, pricing, images, file, rating) and its next step."""
        return _call("GET", f"/api/v1/store/products/{_seg(product_id)}")

    @mcp.tool(title="Save store product", annotations=write)
    def save_store_product(
        product_id: Annotated[str | None, Field(description="Update this product (only the fields given); omit to create a draft")] = None,
        title: Annotated[str | None, Field(max_length=120)] = None,
        description: Annotated[str | None, Field(max_length=4000)] = None,
        price: Annotated[Price, Field(description="Dollars; 0 = free; paid is at least 3")] = None,
        min_price: Annotated[Price, Field(description="Pay what you want: the minimum (at least 3)")] = None,
        suggested_price: Annotated[Price, Field(description="Pay what you want: pre-filled amount")] = None,
        price_mode: Annotated[Literal["fixed", "pwyw", "free"] | None, Field(description="Inferred from the prices given when omitted")] = None,
        facts: Annotated[list[dict[str, str]] | None, Field(max_length=3, description="Up to 3 {value, label}, e.g. {\"value\": \"96 pages\", \"label\": \"US Letter PDF\"}")] = None,
        page_count: Annotated[int | None, Field(ge=1, le=5000)] = None,
        buy_button_text: Annotated[str | None, Field(max_length=24)] = None,
        show_reviews: bool | None = None,
        show_buyer_count: bool | None = None,
        hidden_from_home: bool | None = None,
        image_urls: Annotated[list[str] | None, Field(max_length=8, description="New product only: https images, the cover first")] = None,
        upload_key: Annotated[str | None, Field(description="The file buyers get: upload_key from finish_store_file_upload")] = None,
        file_name: Annotated[str | None, Field(max_length=255)] = None,
        publish: Annotated[bool | None, Field(description="With upload_key: put it on sale when the file arrives (only after the user approved)")] = None,
    ) -> dict[str, Any]:
        """Create a draft store product or change one. Ask the user for the price; nothing goes on sale until published."""
        body = {"title": title, "description": description, "price": price, "min_price": min_price,
                "suggested_price": suggested_price, "price_mode": price_mode, "facts": facts,
                "page_count": page_count, "buy_button_text": buy_button_text, "show_reviews": show_reviews,
                "show_buyer_count": show_buyer_count, "hidden_from_home": hidden_from_home,
                "upload_key": upload_key, "file_name": file_name, "publish": publish}
        if product_id:
            if image_urls:
                return {"error": "image_urls is for a new product; use add_store_product_image to add images."}
            return _call("POST", f"/api/v1/store/products/{_seg(product_id)}", body)
        if not title:
            return {"error": "title is required for a new product."}
        return _call("POST", "/api/v1/store/products", {**body, "image_urls": image_urls})

    @mcp.tool(title="Publish store product", annotations=write)
    def publish_store_product(
        product_id: Annotated[str, Field(min_length=8)],
        on_sale: Annotated[bool, Field(description="false takes it off sale")] = True,
    ) -> dict[str, Any]:
        """Put a product on sale (or take it off sale). Only after the user approved the product and its price."""
        action = "publish" if on_sale else "unpublish"
        return _call("POST", f"/api/v1/store/products/{_seg(product_id)}/{action}", {})

    @mcp.tool(title="Delete store product", annotations=destroy)
    def delete_store_product(
        product_id: Annotated[str, Field(min_length=8)],
    ) -> dict[str, Any]:
        """Delete a draft product that never sold. Only when the user asks."""
        return _call("DELETE", f"/api/v1/store/products/{_seg(product_id)}")

    @mcp.tool(title="Start store file upload", annotations=write)
    def start_store_file_upload(
        filename: Annotated[str, Field(min_length=1, max_length=200, description="With its extension, e.g. guide.pdf")],
        size: Annotated[int, Field(gt=0, description="Bytes (e.g. `wc -c < file`); up to 2 GB")],
        content_type: Annotated[str | None, Field(max_length=120)] = None,
    ) -> dict[str, Any]:
        """Signed URLs to upload a product file or image. PUT each part's bytes to its url, then finish_store_file_upload."""
        try:
            out = client()._start_signed_upload("/api/v1/store/uploads", filename=filename, size=size,
                                                content_type=content_type)
        except Exception as exc:
            return err(exc)
        out["next"] = ("PUT bytes [offset, offset+length) of the file to each part's url, e.g. `tail -c +$((offset+1)) "
                       "FILE | head -c LENGTH | curl -sf -X PUT --data-binary @- \"URL\"` (one part: `curl -sf -X PUT "
                       "--upload-file FILE \"URL\"`). Then finish_store_file_upload(key, upload_id, product_id). "
                       "URLs expire in 1 hour.")
        return out

    @mcp.tool(title="Finish store file upload", annotations=write)
    def finish_store_file_upload(
        key: Annotated[str, Field(min_length=1)],
        upload_id: Annotated[str, Field(min_length=1)],
        product_id: Annotated[str | None, Field(description="Attach it to this product now (omit to attach later with save_store_product upload_key)")] = None,
        as_image: Annotated[bool, Field(description="It is a product image, not the file buyers get")] = False,
        publish: Annotated[bool | None, Field(description="Put the product on sale when the file arrives (only after the user approved)")] = None,
    ) -> dict[str, Any]:
        """Close a store upload; with product_id, attach it as the product's file (copied to Kelviq) or as an image."""
        done = _call("POST", "/api/v1/store/uploads/complete", {"key": key, "upload_id": upload_id})
        if not isinstance(done, dict) or "error" in done or not product_id:
            if isinstance(done, dict) and "error" not in done:
                done["next"] = ("Attach it: save_store_product(product_id, upload_key) for the file buyers get, or "
                                "add_store_product_image(product_id, upload_key) for an image.")
            return done
        upload_key = done.get("upload_key") or key
        if as_image:
            return _call("POST", f"/api/v1/store/products/{_seg(product_id)}/images", {"upload_key": upload_key})
        return _call("POST", f"/api/v1/store/products/{_seg(product_id)}/file",
                     {"upload_key": upload_key, "publish": publish})

    @mcp.tool(title="Product images", annotations=write)
    def add_store_product_image(
        product_id: Annotated[str, Field(min_length=8)],
        image_url: Annotated[str | None, Field(max_length=2000, description="A public https image (copied to Cliptude)")] = None,
        upload_key: Annotated[str | None, Field(description="An image sent with start/finish_store_file_upload")] = None,
        cover: Annotated[bool, Field(description="Put the new image first (the cover)")] = False,
        remove_image_id: Annotated[int | None, Field(description="Remove this image instead")] = None,
        image_order: Annotated[list[int] | None, Field(max_length=8, description="Reorder: image ids, the cover first")] = None,
    ) -> dict[str, Any]:
        """Add a product image (up to 8; the first is the cover), or remove or reorder them."""
        base = f"/api/v1/store/products/{_seg(product_id)}/images"
        if remove_image_id is not None:
            return _call("DELETE", f"{base}/{int(remove_image_id)}")
        if image_order:
            return _call("POST", f"{base}/order", {"image_ids": image_order})
        return _call("POST", base, {"image_url": image_url, "upload_key": upload_key, "cover": cover or None})

    @mcp.tool(title="List store sales", annotations=read)
    def list_store_sales(
        product_id: Annotated[str | None, Field(description="Only this product")] = None,
        limit: Annotated[int | None, Field(ge=1, le=200)] = None,
    ) -> dict[str, Any]:
        """Sales totals, recent sales and buyer reviews of the user's store."""
        return _call("GET", "/api/v1/store/sales", params={"product_id": product_id, "limit": limit})

    # --- Campaign links (cliptude.me/l/<code>) --------------------------------------------------------------------

    @mcp.tool(title="Create store link", annotations=write)
    def create_store_link(
        product_id: Annotated[str | None, Field(description="The product it opens; omit for the store home")] = None,
        name: Annotated[str | None, Field(max_length=120, description="Usually the video title")] = None,
        youtube_url: Annotated[str | None, Field(max_length=300, description="The YouTube video it is posted under")] = None,
        utm_source: Annotated[str | None, Field(max_length=100)] = None,
        utm_medium: Annotated[str | None, Field(max_length=100)] = None,
        utm_campaign: Annotated[str | None, Field(max_length=100)] = None,
        utm_content: Annotated[str | None, Field(max_length=100)] = None,
    ) -> dict[str, Any]:
        """A trackable short link (cliptude.me/l/<code>) to a product or the store, for a video description: clicks and sales are counted per link and per YouTube video."""
        return _call("POST", "/api/v1/store/links", {
            "product_id": product_id, "name": name, "youtube_url": youtube_url, "utm_source": utm_source,
            "utm_medium": utm_medium, "utm_campaign": utm_campaign, "utm_content": utm_content})

    @mcp.tool(title="Update store link", annotations=write)
    def update_store_link(
        code: Annotated[str, Field(min_length=4, max_length=16)],
        youtube_url: Annotated[str | None, Field(max_length=300, description="Set the YouTube video (\"\" clears it)")] = None,
        name: Annotated[str | None, Field(max_length=120)] = None,
        product_id: Annotated[str | None, Field(description="Point it at another product (\"\" = the store home)")] = None,
        utm_source: Annotated[str | None, Field(max_length=100)] = None,
        utm_medium: Annotated[str | None, Field(max_length=100)] = None,
        utm_campaign: Annotated[str | None, Field(max_length=100)] = None,
        utm_content: Annotated[str | None, Field(max_length=100)] = None,
        archived: Annotated[bool | None, Field(description="true archives it (it keeps working and counting)")] = None,
    ) -> dict[str, Any]:
        """Change a store link (only the fields given): its YouTube video, name, product, utm values, or archive it."""
        return _call("POST", f"/api/v1/store/links/{_seg(code)}", {
            "youtube_url": youtube_url, "name": name, "product_id": product_id, "utm_source": utm_source,
            "utm_medium": utm_medium, "utm_campaign": utm_campaign, "utm_content": utm_content,
            "archived": archived})

    @mcp.tool(title="List store links", annotations=read)
    def list_store_links(
        include_archived: bool = False,
    ) -> dict[str, Any]:
        """The store's campaign links: url, product, YouTube video, utm values, all-time clicks."""
        return _call("GET", "/api/v1/store/links", params={"archived": "1" if include_archived else None})

    @mcp.tool(title="Store link stats", annotations=read)
    def store_link_stats(
        range: Annotated[Literal["7", "30", "90", "all"], Field(description="Days, or all")] = "30",
        code: Annotated[str | None, Field(max_length=16, description="One link only")] = None,
    ) -> dict[str, Any]:
        """Clicks, sales and revenue per link and per YouTube video, plus sales from other sources and direct."""
        if code:
            return _call("GET", f"/api/v1/store/links/{_seg(code)}", params={"range": range})
        return _call("GET", "/api/v1/store/links/stats", params={"range": range})

    # --- Ebooks -------------------------------------------------------------------------------------------------

    @mcp.tool(title="Ebook ideas", annotations=read)
    def ebook_ideas() -> dict[str, Any]:
        """Ebook ideas from the user's finished Cliptude videos, with ebook prices and their credit balance."""
        out = _call("GET", "/api/v1/ebooks/ideas")
        prices = _call("GET", "/api/v1/ebooks/options")
        if isinstance(out, dict) and isinstance(prices, dict) and "error" not in prices:
            out = {**out, "options": dict(prices)}
        return out

    @mcp.tool(title="Create ebook", annotations=write)
    def create_ebook(
        topic: Annotated[str, Field(min_length=8, max_length=4000, description="What the book covers, for whom, what it adds")],
        pages: Annotated[int, Field(description="48, 96 or 150")] = 96,
        title: Annotated[str | None, Field(max_length=160)] = None,
        audience: Annotated[str | None, Field(max_length=300)] = None,
        kind: Annotated[Literal["field_guide", "workbook", "reference", "planner"] | None, Field()] = None,
        pictures: Annotated[Literal["illustrations", "diagrams", "frames"] | None, Field(description="frames needs source_video_id")] = None,
        source_video_id: Annotated[str | None, Field(description="One of the user's finished videos to build on")] = None,
        make_epub: bool | None = None,
        make_sample: bool | None = None,
        review_token: Annotated[str | None, Field(description="Only after the user approved the review this call answered with")] = None,
    ) -> dict[str, Any]:
        """Write a researched, illustrated printable ebook to sell (paid in credits). The first call answers with a 428 price review: show it, and send review_token only after the user says yes."""
        return _call("POST", "/api/v1/ebooks", {
            "topic": topic, "pages": pages, "title": title, "audience": audience, "kind": kind,
            "pictures": pictures, "source_video_id": source_video_id, "make_epub": make_epub,
            "make_sample": make_sample, "review_token": review_token})

    @mcp.tool(title="Get ebook", annotations=read)
    def get_ebook(
        ebook_id: Annotated[str | None, Field(description="Omit to list the user's ebooks")] = None,
        view: Annotated[Literal["summary", "outline", "pages", "covers", "downloads"], Field()] = "summary",
        problems_only: Annotated[bool, Field(description="view=pages: only pages the checks flagged")] = False,
    ) -> dict[str, Any]:
        """An ebook's progress and next step, or its outline, pages with check reports, cover designs, or PDF downloads."""
        if not ebook_id:
            return _call("GET", "/api/v1/ebooks")
        return _call("GET", f"/api/v1/ebooks/{_seg(ebook_id)}",
                     params={"view": view, "problems_only": "1" if problems_only else None})

    @mcp.tool(title="Edit ebook outline", annotations=write)
    def edit_ebook_outline(
        ebook_id: Annotated[str, Field(min_length=8)],
        chapters: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=40, description="The whole outline as get_ebook view=outline gives it, edited: [{key?, title, part?, pages: [{id?, title, kind?, brief?, notes?, picture_heavy?}]}]. Pages without id are new; pages left out are dropped")],
        title: Annotated[str | None, Field(max_length=160)] = None,
        subtitle: Annotated[str | None, Field(max_length=300)] = None,
    ) -> dict[str, Any]:
        """Replace an ebook's outline with the user's edits (before the outline is approved)."""
        return _call("POST", f"/api/v1/ebooks/{_seg(ebook_id)}/outline",
                     {"chapters": chapters, "title": title, "subtitle": subtitle})

    @mcp.tool(title="Approve ebook step", annotations=write)
    def approve_ebook_step(
        ebook_id: Annotated[str, Field(min_length=8)],
        step: Annotated[Literal["outline", "cover", "look", "draft", "retry"], Field(description="outline, cover (with cover), look (cover + samples), draft (makes the PDF), retry (a failed step)")],
        cover: Annotated[int | None, Field(ge=0, le=2, description="step=cover: the design the user picked")] = None,
    ) -> dict[str, Any]:
        """Move an ebook past a review point once the user approved it (free)."""
        body: dict[str, Any] = {}
        if step == "cover":
            if cover is None:
                return {"error": "step=cover needs cover (0, 1 or 2)."}
            body["index"] = cover
        return _call("POST", f"/api/v1/ebooks/{_seg(ebook_id)}/approve/{step}", body)

    @mcp.tool(title="Redo ebook page", annotations=write)
    def redo_ebook_page(
        ebook_id: Annotated[str, Field(min_length=8)],
        page_id: Annotated[str, Field(min_length=8)],
        action: Annotated[Literal["redo", "rewrite", "keep"], Field(description="redo: fix what the checks found (free); rewrite: change it as instruction says; keep: the user looked at a flagged page and keeps it")] = "redo",
        instruction: Annotated[str | None, Field(max_length=1000)] = None,
        review_token: Annotated[str | None, Field(description="Only after the user approved a rewrite's price review")] = None,
    ) -> dict[str, Any]:
        """Fix, rewrite or keep one ebook page. Rewrites past the included ones answer with a price review first."""
        return _call("POST", f"/api/v1/ebooks/{_seg(ebook_id)}/pages/{_seg(page_id)}/{action}",
                     {"instruction": instruction, "review_token": review_token})

    @mcp.tool(title="Publish ebook to store", annotations=write)
    def publish_ebook_to_store(
        ebook_id: Annotated[str, Field(min_length=8)],
        price: Annotated[Price, Field(description="Dollars; 0 = free; paid is at least 3")] = None,
        min_price: Annotated[Price, Field(description="Pay what you want: the minimum (at least 3)")] = None,
        suggested_price: Annotated[Price, Field()] = None,
        title: Annotated[str | None, Field(max_length=120)] = None,
        description: Annotated[str | None, Field(max_length=4000)] = None,
        publish: Annotated[bool, Field(description="false: keep it a draft product")] = True,
    ) -> dict[str, Any]:
        """Put a finished ebook's PDF on sale in the user's store at the price the user chose."""
        return _call("POST", f"/api/v1/ebooks/{_seg(ebook_id)}/publish", {
            "price": price, "min_price": min_price, "suggested_price": suggested_price, "title": title,
            "description": description, "publish": publish})
