"""`cliptude store ...` (Creator Stores: /api/v1/store) and `cliptude ebook ...` (the ebook builder: /api/v1/ebooks)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

STORE_EPILOG = (
    "examples:\n"
    "  cliptude store status\n"
    "  cliptude store create --name \"Iron & Empire\" --handle ironandempire --email me+store@gmail.com\n"
    "  cliptude store product-create --title \"Roman Legion Field Guide\" --price 14 --file guide.pdf \\\n"
    "      --image cover.png --description \"96 printable pages ...\"\n"
    "  cliptude store product-update <id> --min-price 9 --suggested-price 14\n"
    "  cliptude store publish <id>\n"
    "  cliptude store sales\n"
    "  cliptude store link-create --product <id> --name \"Legion video\" --youtube https://youtu.be/abc123XYZ_0\n"
    "  cliptude store link-update <code> --youtube https://youtu.be/abc123XYZ_0 | --archive\n"
    "  cliptude store links\n"
    "  cliptude store link-stats --range 30 [--code <code>]\n"
)
EBOOK_EPILOG = (
    "examples:\n"
    "  cliptude ebook ideas\n"
    "  cliptude ebook create --topic \"A field guide to the Roman legion for history fans\" --pages 96\n"
    "      (prints the price review; approve with --review-token)\n"
    "  cliptude ebook status <id>\n"
    "  cliptude ebook outline <id> [--save edited.json]\n"
    "  cliptude ebook approve <id> outline | cover --cover 1 | look | draft\n"
    "  cliptude ebook pages <id> --problems\n"
    "  cliptude ebook redo <id> <page-id> [--rewrite \"Add a timeline\" | --keep]\n"
    "  cliptude ebook publish <id> --price 14\n"
    "Every answer has `next` (the step to take now) and review_url (the page to check on cliptude.com)."
)


def _print(payload: Any) -> None:
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")


def _seg(value: str) -> str:
    return quote(str(value or "").strip(), safe="")


def _price_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--price", type=float, help="Dollars (0 = free; paid is at least 3)")
    p.add_argument("--min-price", type=float, help="Pay what you want: the minimum (at least 3)")
    p.add_argument("--suggested-price", type=float, help="Pay what you want: the pre-filled amount")
    p.add_argument("--free", action="store_true", help="A free download")


def _product_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--title")
    p.add_argument("--description", help="Text, or @file.txt to read it from a file")
    _price_args(p)
    p.add_argument("--fact", action="append", default=[], help="VALUE|LABEL, e.g. \"96 pages|US Letter PDF\" (up to 3)")
    p.add_argument("--pages", type=int, help="Page count shown on the product")
    p.add_argument("--button", help="Buy button text (up to 24 characters)")
    p.add_argument("--file", help="The file buyers get (a local PDF, video, ZIP...; up to 2 GB)")
    p.add_argument("--image", action="append", default=[], help="A local image or https link (repeatable; the first is the cover)")
    p.add_argument("--publish", action="store_true", help="Put it on sale (when the file has arrived)")


def add_parser(sub: Any) -> None:
    st = sub.add_parser("store", help="Your Creator Store: products, prices, publishing, sales",
                        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=STORE_EPILOG)
    s = st.add_subparsers(dest="store_cmd", required=True)
    s.add_parser("status", help="Your store: URL, test mode, setup checklist, sales total")
    c = s.add_parser("create", help="Open your store (paid plans)")
    c.add_argument("--name", required=True)
    c.add_argument("--email", required=True, help="Email for your Kelviq account (must not already have one)")
    c.add_argument("--handle", help="cliptude.me/<handle>")
    s.add_parser("products", help="List your products")
    g = s.add_parser("product", help="One product in full")
    g.add_argument("product_id")
    pc = s.add_parser("product-create", help="Create a product (draft unless --publish), uploading --file and --image")
    _product_args(pc)
    pu = s.add_parser("product-update", help="Change a product (only the flags given)")
    pu.add_argument("product_id")
    _product_args(pu)
    for name, text in (("publish", "Put a product on sale"), ("unpublish", "Take a product off sale"),
                       ("delete", "Delete a draft that never sold")):
        a = s.add_parser(name, help=text)
        a.add_argument("product_id")
    sa = s.add_parser("sales", help="Sales totals, recent sales and reviews")
    sa.add_argument("--product")
    sa.add_argument("--limit", type=int)
    ls = s.add_parser("links", help="Your campaign links (cliptude.me/l/<code>)")
    ls.add_argument("--archived", action="store_true", help="Include archived links")
    for name, text in (("link-create", "A trackable link to a product (or --store-home) for a video description"),
                       ("link-update", "Change a link (only the flags given)")):
        lc = s.add_parser(name, help=text)
        if name == "link-update":
            lc.add_argument("code")
        lc.add_argument("--product", help="Product id it opens")
        lc.add_argument("--store-home", action="store_true", help="Open the store home instead of a product")
        lc.add_argument("--name")
        lc.add_argument("--youtube", help="The YouTube video it is posted under (\"\" clears it)")
        for utm in ("source", "medium", "campaign", "content"):
            lc.add_argument(f"--utm-{utm}")
        if name == "link-update":
            g2 = lc.add_mutually_exclusive_group()
            g2.add_argument("--archive", dest="archived", action="store_const", const=True, default=None)
            g2.add_argument("--unarchive", dest="archived", action="store_const", const=False)
    lst = s.add_parser("link-stats", help="Clicks, sales and revenue per link and per YouTube video")
    lst.add_argument("--range", choices=["7", "30", "90", "all"], default="30")
    lst.add_argument("--code", help="One link only")

    eb = sub.add_parser("ebook", help="Make a printable ebook to sell in your store",
                        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=EBOOK_EPILOG)
    e = eb.add_subparsers(dest="ebook_cmd", required=True)
    e.add_parser("list", help="Your ebooks")
    e.add_parser("options", help="Lengths, prices in credits, your balance")
    e.add_parser("ideas", help="Ideas from your finished videos")
    ec = e.add_parser("create", help="Start an ebook (paid; prints the price review first)")
    ec.add_argument("--topic", required=True)
    ec.add_argument("--pages", type=int, default=96)
    ec.add_argument("--title")
    ec.add_argument("--audience")
    ec.add_argument("--kind", choices=["field_guide", "workbook", "reference", "planner"])
    ec.add_argument("--pictures", choices=["illustrations", "diagrams", "frames"])
    ec.add_argument("--video", help="One of your finished videos to build on (its id)")
    ec.add_argument("--epub", action="store_true")
    ec.add_argument("--review-token", help="Approve the review the first call printed")
    es = e.add_parser("status", help="Progress and the next step")
    es.add_argument("ebook_id")
    eo = e.add_parser("outline", help="Print the outline (JSON), or --save an edited one")
    eo.add_argument("ebook_id")
    eo.add_argument("--save", help="A JSON file: {title?, subtitle?, chapters: [...]} as printed, edited")
    ea = e.add_parser("approve", help="Approve a review point: outline | cover --cover N | look | draft | retry")
    ea.add_argument("ebook_id")
    ea.add_argument("step", choices=["outline", "cover", "look", "draft", "retry"])
    ea.add_argument("--cover", type=int, choices=[0, 1, 2])
    ep = e.add_parser("pages", help="Pages with what the checks found")
    ep.add_argument("ebook_id")
    ep.add_argument("--problems", action="store_true", help="Only pages that need attention")
    e.add_parser("covers", help="The cover designs and sample pages").add_argument("ebook_id")
    er = e.add_parser("redo", help="Fix a flagged page (free), --rewrite it, or --keep it as it is")
    er.add_argument("ebook_id")
    er.add_argument("page_id")
    group = er.add_mutually_exclusive_group()
    group.add_argument("--rewrite", help="What to change on the page")
    group.add_argument("--keep", action="store_true", help="You looked at the flagged page and keep it")
    er.add_argument("--review-token")
    e.add_parser("downloads", help="PDF / EPUB links (1 hour)").add_argument("ebook_id")
    epb = e.add_parser("publish", help="Put the finished PDF on sale in your store")
    epb.add_argument("ebook_id")
    _price_args(epb)
    epb.add_argument("--title")
    epb.add_argument("--draft", action="store_true", help="Keep it a draft product")


def _description(raw: str | None) -> str | None:
    if raw and raw.startswith("@"):
        return Path(raw[1:]).read_text(encoding="utf-8")
    return raw


def _pricing(args) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if getattr(args, "free", False):
        out["price_mode"] = "free"
    for name in ("price", "min_price", "suggested_price"):
        value = getattr(args, name, None)
        if value is not None:
            out[name] = value
    return out


def _product_body(args) -> dict[str, Any]:
    body: dict[str, Any] = {"title": args.title, "description": _description(args.description),
                            "page_count": args.pages, "buy_button_text": args.button, **_pricing(args)}
    if args.fact:
        body["facts"] = [dict(zip(("value", "label"), (f.split("|", 1) + [""])[:2])) for f in args.fact[:3]]
    return {k: v for k, v in body.items() if v is not None}


def _add_images(client, product_id: str, images: list[str]) -> list:
    added = []
    for image in images:
        if image.startswith("https://"):
            body = {"image_url": image}
        else:
            body = {"upload_key": client.upload_store_file(image)["upload_key"]}
        added.append(client.request("POST", f"/api/v1/store/products/{_seg(product_id)}/images", json_body=body))
    return added


def _run_store(client, args) -> None:
    cmd = args.store_cmd
    if cmd == "status":
        _print(client.request("GET", "/api/v1/store"))
    elif cmd == "create":
        _print(client.request("POST", "/api/v1/store", json_body={"name": args.name, "email": args.email,
                                                                    "handle": args.handle}))
    elif cmd == "products":
        _print(client.request("GET", "/api/v1/store/products"))
    elif cmd == "product":
        _print(client.request("GET", f"/api/v1/store/products/{_seg(args.product_id)}"))
    elif cmd in ("product-create", "product-update"):
        body = _product_body(args)
        if args.file:
            up = client.upload_store_file(args.file)
            body.update({"upload_key": up["upload_key"], "file_name": up.get("file_name"),
                         "publish": bool(args.publish)})
        if cmd == "product-create":
            if not args.title:
                raise SystemExit("--title is required.")
            out = client.request("POST", "/api/v1/store/products", json_body=body)
            product_id = out["product"]["id"]
        else:
            product_id = args.product_id
            out = client.request("POST", f"/api/v1/store/products/{_seg(product_id)}", json_body=body)
        if args.image:
            _add_images(client, product_id, args.image)
            out = client.request("GET", f"/api/v1/store/products/{_seg(product_id)}")
        if args.publish and not args.file:
            out = client.request("POST", f"/api/v1/store/products/{_seg(product_id)}/publish", json_body={})
        _print(out)
    elif cmd in ("publish", "unpublish"):
        _print(client.request("POST", f"/api/v1/store/products/{_seg(args.product_id)}/{cmd}", json_body={}))
    elif cmd == "delete":
        _print(client.request("DELETE", f"/api/v1/store/products/{_seg(args.product_id)}"))
    elif cmd == "sales":
        params = {k: v for k, v in (("product_id", args.product), ("limit", args.limit)) if v}
        _print(client.request("GET", "/api/v1/store/sales", params=params or None))
    elif cmd == "links":
        _print(client.request("GET", "/api/v1/store/links", params={"archived": "1"} if args.archived else None))
    elif cmd == "link-create":
        _print(client.request("POST", "/api/v1/store/links", json_body=_link_body(args)))
    elif cmd == "link-update":
        _print(client.request("POST", f"/api/v1/store/links/{_seg(args.code)}", json_body=_link_body(args)))
    elif cmd == "link-stats":
        path = f"/api/v1/store/links/{_seg(args.code)}" if args.code else "/api/v1/store/links/stats"
        _print(client.request("GET", path, params={"range": args.range}))


def _link_body(args) -> dict[str, Any]:
    body: dict[str, Any] = {}
    if args.store_home:
        body["product_id"] = ""
    elif args.product:
        body["product_id"] = args.product
    for key, value in (("name", args.name), ("youtube_url", args.youtube),
                       *((f"utm_{u}", getattr(args, f"utm_{u}")) for u in ("source", "medium", "campaign", "content"))):
        if value is not None:
            body[key] = value
    if getattr(args, "archived", None) is not None:
        body["archived"] = args.archived
    return body


def _run_ebook(client, args) -> None:
    cmd = args.ebook_cmd
    base = f"/api/v1/ebooks/{_seg(getattr(args, 'ebook_id', '') or '')}"
    if cmd == "list":
        _print(client.request("GET", "/api/v1/ebooks"))
    elif cmd == "options":
        _print(client.request("GET", "/api/v1/ebooks/options"))
    elif cmd == "ideas":
        _print(client.request("GET", "/api/v1/ebooks/ideas"))
    elif cmd == "create":
        from cliptude_mcp.cli import _reviewed

        body = {"topic": args.topic, "pages": args.pages, "title": args.title, "audience": args.audience,
                "kind": args.kind, "pictures": args.pictures, "source_video_id": args.video,
                "make_epub": True if args.epub else None}
        body = {k: v for k, v in body.items() if v is not None}
        _print(_reviewed(args, lambda token, _acks: client.request(
            "POST", "/api/v1/ebooks", json_body={**body, **({"review_token": token} if token else {})}),
            heading="Review this ebook before it is started:", question="Start this ebook?"))
    elif cmd == "status":
        _print(client.request("GET", base))
    elif cmd == "outline":
        if args.save:
            data = json.loads(Path(args.save).read_text(encoding="utf-8"))
            data = data.get("outline", data) if isinstance(data, dict) else {}
            _print(client.request("POST", f"{base}/outline", json_body=data))
        else:
            _print(client.request("GET", f"{base}/outline"))
    elif cmd == "approve":
        body = {}
        if args.step == "cover":
            if args.cover is None:
                raise SystemExit("approve cover needs --cover 0, 1 or 2.")
            body["index"] = args.cover
        _print(client.request("POST", f"{base}/approve/{args.step}", json_body=body))
    elif cmd == "pages":
        _print(client.request("GET", base, params={"view": "pages", **({"problems_only": "1"} if args.problems else {})}))
    elif cmd == "covers":
        _print(client.request("GET", base, params={"view": "covers"}))
    elif cmd == "downloads":
        _print(client.request("GET", base, params={"view": "downloads"}))
    elif cmd == "redo":
        from cliptude_mcp.cli import _reviewed

        action = "keep" if args.keep else ("rewrite" if args.rewrite else "redo")
        body = {"instruction": args.rewrite} if args.rewrite else {}
        _print(_reviewed(args, lambda token, _acks: client.request(
            "POST", f"{base}/pages/{_seg(args.page_id)}/{action}",
            json_body={**body, **({"review_token": token} if token else {})}),
            heading="This rewrite is paid:", question="Rewrite the page?"))
    elif cmd == "publish":
        body = {**_pricing(args), "publish": not args.draft}
        if args.title:
            body["title"] = args.title
        _print(client.request("POST", f"{base}/publish", json_body=body))


def run(client, args) -> None:
    if args.cmd == "store":
        _run_store(client, args)
    else:
        _run_ebook(client, args)
