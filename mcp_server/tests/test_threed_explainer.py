"""3D Explainer over MCP and the CLI: template settings with object branding go out unchanged, and the options,
topic check and quote tools exist (videos/threed_explainer/ on the server)."""

import asyncio
import io
import json
from contextlib import redirect_stdout
from unittest import TestCase
from unittest.mock import patch

from cliptude_mcp import cli
from cliptude_mcp.client import CliptudeClient

THREED = {"art_direction": "museum_clay",
          "object_branding": {"text": "GLASSBOX GARAGE", "placements": ["number_plates", "hull_lettering"],
                              "color": "brand_kit", "font": "brand_kit"},
          "realism": "mixed", "hero_seconds_max": 10}


class ClientThreeDTests(TestCase):
    def setUp(self):
        self.client = CliptudeClient(base_url="https://cliptude.com", api_key="clp_test")

    def test_create_and_update_template_send_threed(self):
        with patch.object(self.client, "request", return_value={"id": "t"}) as req:
            self.client.create_template(name="G", format="blender_3d_explainer", settings={"voice_id": "v"}, threed=THREED)
            self.client.update_template("11111111-1111-1111-1111-111111111111", threed={"art_direction": "flat_toy"})
        create, update = [c.kwargs["json_body"] for c in req.call_args_list]
        self.assertEqual(create["format"], "blender_3d_explainer")
        self.assertEqual(create["settings"]["threed"], THREED)
        self.assertEqual(update, {"threed": {"art_direction": "flat_toy"}})

    def test_options_check_and_quote(self):
        with patch.object(self.client, "request", return_value={}) as req:
            self.client.threed_options()
            self.client.threed_check(title="How a gearbox works")
            self.client.threed_quote(template_id="t1", duration="6-8", hero_seconds=8)
        calls = [(c.args[0], c.args[1], c.kwargs.get("json_body")) for c in req.call_args_list]
        self.assertEqual(calls[0][:2], ("GET", "/api/v1/3d-explainer/options"))
        self.assertEqual(calls[1], ("POST", "/api/v1/3d-explainer/suitability", {"title": "How a gearbox works"}))
        self.assertEqual(calls[2], ("POST", "/api/v1/3d-explainer/quote",
                                    {"template_id": "t1", "duration": "6-8", "hero_seconds": 8}))


class CliThreeDTests(TestCase):
    def _run(self, argv, ret=None):
        out = io.StringIO()
        with patch.object(CliptudeClient, "request", return_value=ret or {"ok": True}) as req, \
                patch("cliptude_mcp.cli._client", create=True), redirect_stdout(out):
            try:
                cli.main(argv)
            except SystemExit:
                pass
        return req, out.getvalue()

    def test_template_create_with_threed_flag(self):
        req, _out = self._run(["template-create", "--name", "G", "--format", "blender_3d_explainer",
                               "--set", "voice_id=v", "--threed", json.dumps(THREED)])
        body = req.call_args.kwargs["json_body"]
        self.assertEqual(body["settings"]["threed"]["object_branding"]["text"], "GLASSBOX GARAGE")

    def test_3d_commands(self):
        req, _ = self._run(["3d-check", "--title", "How a rocket engine works"])
        self.assertEqual(req.call_args.args[1], "/api/v1/3d-explainer/suitability")
        req, _ = self._run(["3d-quote", "--duration", "8-10", "--hero-seconds", "5"])
        self.assertEqual(req.call_args.kwargs["json_body"], {"duration": "8-10", "hero_seconds": 5.0})
        req, _ = self._run(["3d-options"])
        self.assertEqual(req.call_args.args[1], "/api/v1/3d-explainer/options")


class McpToolsTests(TestCase):
    def test_tools_exist_and_template_tools_take_threed(self):
        from cliptude_mcp.server import build_server

        tools = {t.name: t for t in asyncio.run(build_server().list_tools())}
        for name in ("get_3d_explainer_options", "check_3d_topic", "quote_3d_film"):
            self.assertIn(name, tools)
        self.assertIn("threed", tools["create_template"].input_schema["properties"])
        self.assertIn("threed", tools["update_template"].input_schema["properties"])


class OwnNarrationTests(TestCase):
    """A 3D film from the user's own script or voiceover: the check judges the script, the quote prices a voiceover
    by its length (e2e run, 1 Dec 2026)."""

    def setUp(self):
        self.client = CliptudeClient(base_url="https://cliptude.com", api_key="clp_test")

    def test_client_sends_script_and_voiceover_seconds(self):
        with patch.object(self.client, "request", return_value={}) as req:
            self.client.threed_check(title="Gears", script="A small gear drives a big one.")
            self.client.threed_quote(voiceover_seconds=420.0)
        check, quote = [c.kwargs["json_body"] for c in req.call_args_list]
        self.assertEqual(check["script"], "A small gear drives a big one.")
        self.assertEqual(quote, {"voiceover_seconds": 420.0})

    def test_cli_script_file_and_voiceover(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as d:
            script = Path(d) / "vo.txt"
            script.write_text("A small gear drives a big one.", encoding="utf-8")
            req, _ = CliThreeDTests._run(self, ["3d-check", "--title", "Gears", "--script-file", str(script)])
            self.assertEqual(req.call_args.kwargs["json_body"]["script"], "A small gear drives a big one.")
            req, _ = CliThreeDTests._run(self, ["3d-quote", "--script-file", str(script)])
            self.assertEqual(req.call_args.kwargs["json_body"]["script"], "A small gear drives a big one.")
            audio = Path(d) / "vo.mp3"
            audio.write_bytes(b"x")
            with patch("cliptude_mcp.client._probe_local_video_duration_seconds", return_value=432.0):
                req, _ = CliThreeDTests._run(self, ["3d-quote", "--voiceover", str(audio)])
            self.assertEqual(req.call_args.kwargs["json_body"]["voiceover_seconds"], 432.0)

    def test_mcp_tools_take_script_and_voiceover_seconds(self):
        from cliptude_mcp.server import build_server

        tools = {t.name: t for t in asyncio.run(build_server().list_tools())}
        self.assertIn("script", tools["check_3d_topic"].input_schema["properties"])
        self.assertIn("voiceover_seconds", tools["quote_3d_film"].input_schema["properties"])
