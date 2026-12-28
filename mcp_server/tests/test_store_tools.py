"""MCP Creator Stores + ebook tools: registered with short descriptions, call the right /api/v1 routes, pass the 428
price review through untouched, and the CLI `store` / `ebook` commands."""

import asyncio
import io
import json
import os
import tempfile
import warnings
from contextlib import redirect_stdout
from unittest import TestCase
from unittest.mock import patch

from cliptude_mcp import server as srv
from cliptude_mcp.apps import REVIEW_TOOLS
from cliptude_mcp.client import CliptudeApiError, CliptudeClient
from cliptude_mcp.store_tools import EBOOK_TOOLS, STORE_TOOLS

REVIEW = {"error": "review_required", "review": {"credits": {"credits_required": 300}}, "review_token": "tok-1"}


def setUpModule():
    global _env
    _env = patch.dict(os.environ, {"CLIPTUDE_BASE_URL": "https://api.test.invalid", "CLIPTUDE_API_KEY": "clp_test",
                                   "CLIPTUDE_BROWSER_PICKER": "0"})
    _env.start()


def tearDownModule():
    _env.stop()


def _call(mcp, name, args):
    result = asyncio.run(mcp.call_tool(name, args))
    content = result[0] if isinstance(result, tuple) else result
    if hasattr(content, "structured_content") and content.structured_content:
        return content.structured_content
    if isinstance(result, tuple) and isinstance(result[1], dict):
        return result[1].get("result", result[1])
    items = content.content if hasattr(content, "content") else content
    return json.loads(items[0].text)


class StoreToolTests(TestCase):
    def setUp(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.mcp = srv.build_server(with_http_auth=True)
        self.tools = {t.name: t for t in self.mcp._tool_manager.list_tools()}

    def test_registered_with_short_descriptions(self):
        for name in (*STORE_TOOLS, *EBOOK_TOOLS):
            self.assertIn(name, self.tools)
            self.assertLess(len(self.tools[name].description), 260, name)
        self.assertIn("create_ebook", REVIEW_TOOLS)
        self.assertIn("review_token", self.tools["create_ebook"].parameters["properties"])

    def test_routes(self):
        cases = [
            ("get_store", {}, "GET", "/api/v1/store"),
            ("list_store_products", {}, "GET", "/api/v1/store/products"),
            ("get_store_product", {"product_id": "abcdef12"}, "GET", "/api/v1/store/products/abcdef12"),
            ("publish_store_product", {"product_id": "abcdef12"}, "POST", "/api/v1/store/products/abcdef12/publish"),
            ("publish_store_product", {"product_id": "abcdef12", "on_sale": False}, "POST",
             "/api/v1/store/products/abcdef12/unpublish"),
            ("delete_store_product", {"product_id": "abcdef12"}, "DELETE", "/api/v1/store/products/abcdef12"),
            ("list_store_sales", {}, "GET", "/api/v1/store/sales"),
            ("get_ebook", {}, "GET", "/api/v1/ebooks"),
            ("get_ebook", {"ebook_id": "eb123456", "view": "pages"}, "GET", "/api/v1/ebooks/eb123456"),
            ("approve_ebook_step", {"ebook_id": "eb123456", "step": "outline"}, "POST",
             "/api/v1/ebooks/eb123456/approve/outline"),
            ("redo_ebook_page", {"ebook_id": "eb123456", "page_id": "pg123456"}, "POST",
             "/api/v1/ebooks/eb123456/pages/pg123456/redo"),
            ("publish_ebook_to_store", {"ebook_id": "eb123456", "price": 14}, "POST",
             "/api/v1/ebooks/eb123456/publish"),
            ("create_store_link", {"product_id": "abcdef12"}, "POST", "/api/v1/store/links"),
            ("update_store_link", {"code": "k3x9qa7", "archived": True}, "POST", "/api/v1/store/links/k3x9qa7"),
            ("list_store_links", {}, "GET", "/api/v1/store/links"),
            ("store_link_stats", {"range": "90"}, "GET", "/api/v1/store/links/stats"),
            ("store_link_stats", {"code": "k3x9qa7"}, "GET", "/api/v1/store/links/k3x9qa7"),
        ]
        for name, args, method, path in cases:
            with patch.object(CliptudeClient, "request", return_value={"ok": True}) as req:
                _call(self.mcp, name, args)
            self.assertEqual(req.call_args_list[0].args[:2], (method, path), name)

    def test_save_store_product_creates_or_updates_and_drops_none(self):
        with patch.object(CliptudeClient, "request", return_value={"ok": True}) as req:
            _call(self.mcp, "save_store_product", {"title": "Guide", "min_price": 9, "suggested_price": 14})
        method, path = req.call_args.args[:2]
        self.assertEqual((method, path), ("POST", "/api/v1/store/products"))
        self.assertEqual(req.call_args.kwargs["json_body"], {"title": "Guide", "min_price": 9, "suggested_price": 14})
        with patch.object(CliptudeClient, "request", return_value={"ok": True}) as req:
            _call(self.mcp, "save_store_product", {"product_id": "abcdef12", "price": 12})
        self.assertEqual(req.call_args.args[1], "/api/v1/store/products/abcdef12")
        self.assertEqual(req.call_args.kwargs["json_body"], {"price": 12})
        with patch.object(CliptudeClient, "request") as req:
            out = _call(self.mcp, "save_store_product", {"price": 12})
        self.assertIn("title", out["error"])
        req.assert_not_called()

    def test_create_ebook_passes_the_428_review_through(self):
        with patch.object(CliptudeClient, "request",
                          side_effect=CliptudeApiError("review_required", status=428, payload=REVIEW)) as req:
            out = _call(self.mcp, "create_ebook", {"topic": "A field guide to Roman legions", "pages": 96})
        self.assertEqual(out["status"], 428)
        self.assertEqual(out["detail"]["review_token"], "tok-1")
        self.assertEqual(out["tool"], "create_ebook")
        self.assertNotIn("review_token", req.call_args.kwargs["json_body"])

    def test_upload_start_and_finish_attach(self):
        start = {"key": "uploads/creator-stores/s/x_guide.pdf", "upload_id": "u1", "part_size": 16, "part_count": 1}
        with patch.object(CliptudeClient, "request",
                          side_effect=[start, {"urls": {"1": "https://r2.test/p1"}}]) as req:
            out = _call(self.mcp, "start_store_file_upload", {"filename": "guide.pdf", "size": 10})
        self.assertEqual(req.call_args_list[0].args[1], "/api/v1/store/uploads/init")
        self.assertEqual(out["parts"][0]["url"], "https://r2.test/p1")
        self.assertIn("finish_store_file_upload", out["next"])
        with patch.object(CliptudeClient, "request",
                          side_effect=[{"upload_key": start["key"], "size": 10}, {"product": {}}]) as req:
            _call(self.mcp, "finish_store_file_upload", {"key": start["key"], "upload_id": "u1",
                                                         "product_id": "abcdef12", "publish": True})
        self.assertEqual(req.call_args_list[1].args[1], "/api/v1/store/products/abcdef12/file")
        self.assertEqual(req.call_args_list[1].kwargs["json_body"], {"upload_key": start["key"], "publish": True})
        with patch.object(CliptudeClient, "request",
                          side_effect=[{"upload_key": start["key"], "size": 10}, {"product": {}}]) as req:
            _call(self.mcp, "finish_store_file_upload", {"key": start["key"], "upload_id": "u1",
                                                         "product_id": "abcdef12", "as_image": True})
        self.assertEqual(req.call_args_list[1].args[1], "/api/v1/store/products/abcdef12/images")

    def test_image_tool_add_remove_reorder(self):
        for args, method, path in (
                ({"image_url": "https://x.test/a.png"}, "POST", "/api/v1/store/products/abcdef12/images"),
                ({"remove_image_id": 5}, "DELETE", "/api/v1/store/products/abcdef12/images/5"),
                ({"image_order": [5, 4]}, "POST", "/api/v1/store/products/abcdef12/images/order")):
            with patch.object(CliptudeClient, "request", return_value={}) as req:
                _call(self.mcp, "add_store_product_image", {"product_id": "abcdef12", **args})
            self.assertEqual(req.call_args.args[:2], (method, path))

    def test_link_update_sends_only_given_fields(self):
        with patch.object(CliptudeClient, "request", return_value={}) as req:
            _call(self.mcp, "update_store_link", {"code": "k3x9qa7", "youtube_url": "https://youtu.be/abc123XYZ_0"})
        self.assertEqual(req.call_args.kwargs["json_body"], {"youtube_url": "https://youtu.be/abc123XYZ_0"})
        with patch.object(CliptudeClient, "request", return_value={}) as req:
            _call(self.mcp, "store_link_stats", {"range": "all"})
        self.assertEqual(req.call_args.kwargs["params"], {"range": "all"})

    def test_cover_step_needs_the_choice(self):
        with patch.object(CliptudeClient, "request") as req:
            out = _call(self.mcp, "approve_ebook_step", {"ebook_id": "eb123456", "step": "cover"})
        self.assertIn("cover", out["error"])
        req.assert_not_called()
        with patch.object(CliptudeClient, "request", return_value={}) as req:
            _call(self.mcp, "approve_ebook_step", {"ebook_id": "eb123456", "step": "cover", "cover": 1})
        self.assertEqual(req.call_args.kwargs["json_body"], {"index": 1})


class StoreCliTests(TestCase):
    def run_cli(self, argv, responses):
        from cliptude_mcp import cli

        out = io.StringIO()
        with patch.object(CliptudeClient, "request", side_effect=responses) as req, \
                patch.object(CliptudeClient, "_upload_parts") as parts, redirect_stdout(out):
            cli.main(argv)
        return req, parts, out.getvalue()

    def test_product_create_uploads_the_file(self):
        with tempfile.NamedTemporaryFile(suffix=".pdf") as fh:
            fh.write(b"%PDF-1.4 test")
            fh.flush()
            init = {"key": "k", "upload_id": "u", "part_size": 100, "part_count": 1}
            req, parts, out = self.run_cli(
                ["store", "product-create", "--title", "Guide", "--price", "14", "--file", fh.name, "--publish"],
                [init, {"upload_key": "k", "size": 13}, {"product": {"id": "p1"}}])
        paths = [c.args[1] for c in req.call_args_list]
        self.assertEqual(paths, ["/api/v1/store/uploads/init", "/api/v1/store/uploads/complete",
                                 "/api/v1/store/products"])
        body = req.call_args_list[2].kwargs["json_body"]
        self.assertEqual((body["title"], body["price"], body["upload_key"], body["publish"]), ("Guide", 14.0, "k", True))
        parts.assert_called_once()
        self.assertIn('"p1"', out)

    def test_ebook_create_prints_the_review_when_not_a_terminal(self):
        from cliptude_mcp import cli

        with patch.object(CliptudeClient, "request",
                          side_effect=CliptudeApiError("review_required", status=428, payload=REVIEW)), \
                patch("sys.stdin.isatty", return_value=False), self.assertRaises(SystemExit):
            cli.main(["ebook", "create", "--topic", "A field guide to the Roman legion"])

    def test_link_commands(self):
        req, _p, _o = self.run_cli(["store", "link-create", "--product", "p1", "--youtube", "https://youtu.be/x",
                                    "--utm-campaign", "launch"], [{}])
        self.assertEqual(req.call_args.kwargs["json_body"],
                         {"product_id": "p1", "youtube_url": "https://youtu.be/x", "utm_campaign": "launch"})
        req, _p, _o = self.run_cli(["store", "link-update", "k3x9qa7", "--archive"], [{}])
        self.assertEqual(req.call_args.args[1], "/api/v1/store/links/k3x9qa7")
        self.assertEqual(req.call_args.kwargs["json_body"], {"archived": True})
        req, _p, _o = self.run_cli(["store", "link-stats", "--range", "7"], [{}])
        self.assertEqual(req.call_args.args[1], "/api/v1/store/links/stats")

    def test_ebook_approve_and_status(self):
        req, _p, _o = self.run_cli(["ebook", "approve", "eb1", "cover", "--cover", "2"], [{}])
        self.assertEqual(req.call_args.args[1], "/api/v1/ebooks/eb1/approve/cover")
        self.assertEqual(req.call_args.kwargs["json_body"], {"index": 2})
        req, _p, _o = self.run_cli(["ebook", "pages", "eb1", "--problems"], [{}])
        self.assertEqual(req.call_args.kwargs["params"], {"view": "pages", "problems_only": "1"})
