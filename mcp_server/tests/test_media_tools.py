"""MCP media tools: registered, bound to the review widget, and pass the server's 428 price review through untouched."""

import asyncio
import json
import os
import warnings
from unittest import TestCase
from unittest.mock import patch

from cliptude_mcp import server as srv
from cliptude_mcp.apps import BOUND_TOOLS, REVIEW_TOOLS, REVIEW_URI
from cliptude_mcp.client import CliptudeApiError, CliptudeClient
from cliptude_mcp.media_tools import PAID_MEDIA_TOOLS

REVIEW = {"error": "review_required", "review": {"credits": {"credits_required": 5}}, "review_token": "tok-1"}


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


class MediaToolRegistrationTests(TestCase):
    def setUp(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.mcp = srv.build_server(with_http_auth=True)
        self.tools = {t.name: t for t in self.mcp._tool_manager.list_tools()}

    def test_tools_exist_and_paid_ones_get_the_review_widget(self):
        for name in (*PAID_MEDIA_TOOLS, "get_generation", "search_sfx", "media_tool_prices"):
            self.assertIn(name, self.tools)
        for name in PAID_MEDIA_TOOLS:
            self.assertIn(name, REVIEW_TOOLS)
            self.assertEqual(BOUND_TOOLS[name], REVIEW_URI)
            self.assertIn("428 review", self.tools[name].description)
            self.assertIn("review_token", self.tools[name].parameters["properties"])

    def test_the_428_review_comes_back_with_its_token_and_the_arguments_go_to_the_api(self):
        with patch.object(CliptudeClient, "request",
                          side_effect=CliptudeApiError("review_required", status=428, payload=REVIEW)) as req:
            out = _call(self.mcp, "generate_image", {"prompt": "A lighthouse at dusk", "model": "grok"})
        self.assertEqual(out["status"], 428)
        self.assertEqual(out["detail"]["review_token"], "tok-1")
        method, path = req.call_args.args
        self.assertEqual((method, path), ("POST", "/api/v1/media-tools/image"))
        self.assertEqual(req.call_args.kwargs["json_body"], {"prompt": "A lighthouse at dusk", "model": "grok"})

    def test_article_graphic_posts_one_body_with_the_extras_merged_in(self):
        with patch.object(CliptudeClient, "request",
                          side_effect=CliptudeApiError("review_required", status=428, payload=REVIEW)) as req:
            out = _call(self.mcp, "article_graphic", {
                "type": "whiteboard", "layout": "loop", "title": "The loop",
                "nodes": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}, {"id": "c", "label": "C"}],
                "extra": {"footer": "@cliptude"}})
        self.assertEqual(out["status"], 428)
        self.assertEqual(req.call_args.args, ("POST", "/api/v1/media-tools/article_graphic"))
        body = req.call_args.kwargs["json_body"]
        self.assertEqual((body["type"], body["layout"], body["footer"]), ("whiteboard", "loop", "@cliptude"))
        self.assertNotIn("extra", body)
        self.assertIn("article_graphic", PAID_MEDIA_TOOLS)

    def test_motion_graphic_posts_the_graphic_and_its_fields(self):
        with patch.object(CliptudeClient, "request",
                          side_effect=CliptudeApiError("review_required", status=428, payload=REVIEW)) as req:
            out = _call(self.mcp, "motion_graphic", {"graphic": "counter_animation", "props": {"endValue": 240}})
        self.assertEqual(out["status"], 428)
        self.assertEqual(req.call_args.args, ("POST", "/api/v1/media-tools/motion_graphic"))
        self.assertEqual(req.call_args.kwargs["json_body"], {"graphic": "counter_animation", "props": {"endValue": 240}})
        self.assertIn("motion_graphic", PAID_MEDIA_TOOLS)

    def test_how_i_see_posts_the_carousel_and_waits_for_the_writing(self):
        with patch.object(CliptudeClient, "request",
                          side_effect=CliptudeApiError("review_required", status=428, payload=REVIEW)) as req:
            out = _call(self.mcp, "how_i_see", {"topic": "AI engineering components", "slide_count": 4,
                                                "handle": "cliptude"})
        self.assertEqual(out["status"], 428)
        self.assertEqual(req.call_args.args, ("POST", "/api/v1/media-tools/how_i_see"))
        self.assertEqual(req.call_args.kwargs["json_body"],
                         {"topic": "AI engineering components", "slide_count": 4, "handle": "cliptude"})
        self.assertGreaterEqual(req.call_args.kwargs["timeout"], 180)
        self.assertIn("how_i_see", self.tools)
        self.assertIn("The review shows the words", self.tools["how_i_see"].description)
        self.assertIn("review_token", self.tools["how_i_see"].parameters["properties"])

    def test_get_generation_polls_the_users_generation(self):
        with patch.object(CliptudeClient, "request", return_value={"status": "completed", "url": "https://x"}) as req:
            out = _call(self.mcp, "get_generation", {"generation_id": "1b4e28ba-2fa1-41d2-883f-0016d3cca427"})
        self.assertEqual(out["status"], "completed")
        self.assertEqual(req.call_args.args[1], "/api/v1/media-tools/generations/1b4e28ba-2fa1-41d2-883f-0016d3cca427")


class AgentToolTests(TestCase):
    def setUp(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.mcp = srv.build_server(with_http_auth=True)
        self.tools = {t.name: t for t in self.mcp._tool_manager.list_tools()}

    def test_get_skill_and_intake_exist_and_job_tools_take_intake_id(self):
        for name in ("get_skill", "intake"):
            self.assertIn(name, self.tools)
            self.assertTrue(self.tools[name].annotations.read_only_hint)
        self.assertIn("intake_id", self.tools["create_job"].parameters["properties"])
        self.assertIn("skill_version", self.tools["create_plan_job"].parameters["properties"])
        self.assertIn("skill_version", self.tools["check_plan"].parameters["properties"])

    def test_intake_and_skill_reach_the_api(self):
        with patch.object(CliptudeClient, "request", return_value={"intake_id": "i1", "ask": []}) as req:
            _call(self.mcp, "intake", {"request": "a video about Rome", "topic": "Rome"})
        self.assertEqual(req.call_args.args, ("POST", "/api/v1/intake"))
        self.assertEqual(req.call_args.kwargs["json_body"], {"request": "a video about Rome", "topic": "Rome"})
        with patch.object(CliptudeClient, "request", return_value={"text": "x"}) as req:
            _call(self.mcp, "get_skill", {"name": "cliptude-plan", "offset": 20000})
        self.assertEqual(req.call_args.args, ("GET", "/api/v1/skills/cliptude-plan"))
        self.assertEqual(req.call_args.kwargs["params"], {"offset": 20000})


class SkillCliTests(TestCase):
    """cliptude skill NAME --check / --save keep an installed SKILL.md current, byte for byte."""

    def test_check_flags_an_old_copy_and_save_makes_it_current(self):
        import hashlib
        import io
        import tempfile
        from contextlib import redirect_stdout
        from pathlib import Path
        from types import SimpleNamespace

        from cliptude_mcp import cli

        new = "---\nname: cliptude-plan\n---\nnew rules\n"
        version = hashlib.sha256(new.encode()).hexdigest()[:12]
        client = SimpleNamespace(get_skill=lambda name, raw=False, **_: {"name": name, "version": version, "raw": new})
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "SKILL.md").write_text("old rules")
            out = io.StringIO()
            with redirect_stdout(out), self.assertRaises(SystemExit):
                cli._run_skill(client, SimpleNamespace(name="cliptude-plan", check=tmp, save="", section="", json=False))
            self.assertIn("out of date", out.getvalue())
            with redirect_stdout(io.StringIO()):
                cli._run_skill(client, SimpleNamespace(name="cliptude-plan", check="", save=tmp, section="", json=False))
            self.assertEqual((Path(tmp) / "SKILL.md").read_text(), new)
            out = io.StringIO()
            with redirect_stdout(out):
                cli._run_skill(client, SimpleNamespace(name="cliptude-plan", check=tmp, save="", section="", json=False))
            self.assertIn("up to date", out.getvalue())
