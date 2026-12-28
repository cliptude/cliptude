"""The Claude directory profile (/directory/mcp) must stay free of media-generation and voice-cloning tools.

The directory's policy check refused plugin v1.0.31 for "AI media generation is the main purpose" and "Clones a real
person's voice"; see cliptude_mcp/directory_profile.py.
"""

import asyncio
import json
import os
import re
import unittest
from unittest.mock import patch

from cliptude_mcp.directory_profile import ALLOWED_TOOLS
from cliptude_mcp.server import build_server

# Words the scanner reads as generation / cloning, or names of tools the profile does not have.
FORBIDDEN = re.compile(
    r"generat|clon|avatar|run_agent|create_job|create_plan_job|create_short|continue_job|create_script|"
    r"create_voiceover|create_template|update_template|start_media_upload|start_brand_upload|upload_plan_media|"
    r"get_plan_review|get_template_options|text_to_speech|lipsync|talking|\bAI\b|voice|curl",
    re.IGNORECASE,
)


def _tools(server):
    return asyncio.run(server.list_tools())


class DirectoryProfileTests(unittest.TestCase):
    def test_only_allowed_tools(self):
        names = {t.name for t in _tools(build_server(with_http_auth=False, profile="directory"))}
        self.assertEqual(names, set(ALLOWED_TOOLS))
        for banned in ("create_job", "run_agent", "clone_voice", "create_avatar", "generate_image", "generate_video",
                       "generate_music", "text_to_speech", "talking_photo", "lipsync_video", "create_plan_job"):
            self.assertNotIn(banned, names)

    def test_no_generation_wording(self):
        server = build_server(with_http_auth=False, profile="directory")
        self.assertIsNone(FORBIDDEN.search(server.instructions or ""))
        for tool in _tools(server):
            blob = json.dumps({"title": tool.title, "description": tool.description, "schema": tool.input_schema})
            match = FORBIDDEN.search(blob)
            self.assertIsNone(match, f"{tool.name}: {match and blob[max(0, match.start() - 80):match.end() + 40]}")

    def test_no_prompts_and_only_used_widgets(self):
        server = build_server(with_http_auth=False, profile="directory")
        self.assertEqual(server._prompt_manager._prompts, {})
        uris = list(server._resource_manager._resources)
        self.assertTrue(all(u.startswith("ui://") for u in uris))
        for gone in ("ui://cliptude/avatars.html", "ui://cliptude/voices.html", "ui://cliptude/characters.html"):
            self.assertNotIn(gone, uris)

    def test_full_server_unchanged(self):
        names = {t.name for t in _tools(build_server(with_http_auth=False))}
        self.assertIn("create_job", names)
        self.assertIn("clone_voice", names)
        self.assertGreater(len(names), len(ALLOWED_TOOLS))

    def test_directory_resource_url(self):
        from cliptude_mcp.auth import directory_resource_url, protected_resource_metadata

        with patch.dict(os.environ, {"MCP_RESOURCE_URL": "https://mcp.cliptude.com/mcp"}, clear=False):
            os.environ.pop("MCP_DIRECTORY_RESOURCE_URL", None)
            self.assertEqual(directory_resource_url(), "https://mcp.cliptude.com/directory/mcp")
            doc = protected_resource_metadata(directory_resource_url())
            self.assertEqual(doc["resource"], "https://mcp.cliptude.com/directory/mcp")
            self.assertEqual(protected_resource_metadata()["resource"], "https://mcp.cliptude.com/mcp")

    def test_every_tool_has_title_and_hints(self):
        from cliptude_mcp.directory_profile import DESTRUCTIVE_TOOLS

        tools = _tools(build_server(with_http_auth=False, profile="directory"))
        self.assertTrue(DESTRUCTIVE_TOOLS <= {t.name for t in tools})
        for tool in tools:
            a = tool.annotations
            self.assertIsNotNone(a, tool.name)
            self.assertLessEqual(len(tool.name), 64)
            self.assertRegex(tool.name, r"^[a-z0-9_]+$")
            self.assertTrue(tool.title, tool.name)
            self.assertTrue(a.title, tool.name)
            self.assertIsInstance(a.read_only_hint, bool, tool.name)
            if a.read_only_hint:
                self.assertNotIn(tool.name, DESTRUCTIVE_TOOLS)
                self.assertNotEqual(a.destructive_hint, True, tool.name)
            else:
                # Writes say explicitly whether they change or remove something the user already has.
                self.assertIsInstance(a.destructive_hint, bool, tool.name)
                self.assertEqual(a.destructive_hint, tool.name in DESTRUCTIVE_TOOLS, tool.name)
            self.assertTrue((tool.description or "").strip(), tool.name)
        by_name = {t.name: t.annotations for t in tools}
        for name in ("delete_brand_kit", "edit_timeline", "restore_editor_version", "update_brand_kit"):
            self.assertTrue(by_name[name].destructive_hint, name)
        for name in ("get_account", "list_jobs", "view_scenes", "search_docs", "find_media_source"):
            self.assertTrue(by_name[name].read_only_hint, name)

    def test_descriptions_do_not_steer_or_promote(self):
        steer = re.compile(r"call it as soon as|you must (?:always )?call|always call|upgrade|discount|buy credits",
                           re.IGNORECASE)
        server = build_server(with_http_auth=False, profile="directory")
        self.assertIsNone(steer.search(server.instructions or ""))
        for tool in _tools(server):
            self.assertIsNone(steer.search(tool.description or ""), tool.name)

    def test_excluded_tool_call_refused(self):
        from mcp.server.mcpserver.exceptions import ToolError

        server = build_server(with_http_auth=False, profile="directory")
        for banned in ("create_job", "generate_video", "generate_image", "generate_music", "generate_sound_effect",
                       "text_to_speech", "clone_voice", "create_avatar", "run_agent", "talking_photo",
                       "create_short", "meta_ads_write", "create_3d_scene"):
            with self.assertRaises(ToolError, msg=banned):
                asyncio.run(server.call_tool(banned, {}))

    def test_server_name(self):
        from cliptude_mcp.directory_profile import SERVER_NAME

        self.assertEqual(build_server(with_http_auth=False, profile="directory").name, SERVER_NAME)
        self.assertEqual(build_server(with_http_auth=False).name, "Cliptude")


class DirectoryOAuthTests(unittest.TestCase):
    """What the directory's connector check reads over HTTP, against the app _run_http serves (no network)."""

    RESOURCE = "https://mcp.cliptude.com/mcp"
    DIRECTORY = "https://mcp.cliptude.com/directory/mcp"

    def setUp(self):
        from cliptude_mcp import server as server_mod

        env = {"MCP_RESOURCE_URL": self.RESOURCE, "OAUTH_ISSUER": "https://cliptude.com"}
        self._env = patch.dict(os.environ, env, clear=False)
        self._env.start()
        os.environ.pop("MCP_DIRECTORY_RESOURCE_URL", None)
        self._mode = dict(server_mod._SERVER_MODE)
        self.addCleanup(self._restore, server_mod)

    def _restore(self, server_mod):
        server_mod._SERVER_MODE.clear()
        server_mod._SERVER_MODE.update(self._mode)
        self._env.stop()

    def _client(self):
        from mcp.server.transport_security import TransportSecuritySettings
        from starlette.testclient import TestClient

        from cliptude_mcp.server import _discovery_starlette, _streamable_app

        security = TransportSecuritySettings(enable_dns_rebinding_protection=False)
        inner = _streamable_app(build_server(with_http_auth=True), "127.0.0.1", security)
        directory = _streamable_app(build_server(with_http_auth=True, profile="directory"), "127.0.0.1", security)
        return TestClient(_discovery_starlette(inner, directory), base_url="https://mcp.cliptude.com")

    def test_protected_resource_is_the_mcp_url_exactly(self):
        client = self._client()
        doc = client.get("/.well-known/oauth-protected-resource/directory/mcp").json()
        self.assertEqual(doc["resource"], self.DIRECTORY)
        self.assertEqual(doc["authorization_servers"], ["https://cliptude.com"])
        self.assertEqual(client.get("/.well-known/oauth-protected-resource/mcp").json()["resource"], self.RESOURCE)

    def test_unauthenticated_call_gets_401_with_resource_metadata(self):
        client = self._client()
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
        resp = client.post("/directory/mcp", json=body,
                           headers={"Accept": "application/json, text/event-stream"})
        self.assertEqual(resp.status_code, 401)
        header = resp.headers.get("www-authenticate", "")
        self.assertTrue(header.startswith("Bearer"), header)
        self.assertIn(
            'resource_metadata="https://mcp.cliptude.com/.well-known/oauth-protected-resource/directory/mcp"', header
        )

    def test_authorization_server_metadata(self):
        doc = self._client().get("/.well-known/oauth-authorization-server").json()
        self.assertEqual(doc["issuer"], "https://cliptude.com")
        self.assertEqual(doc["code_challenge_methods_supported"], ["S256"])
        self.assertTrue(doc["registration_endpoint"].startswith("https://cliptude.com/"))
        self.assertTrue(doc["token_endpoint"].startswith("https://cliptude.com/"))
        self.assertIn("authorization_code", doc["grant_types_supported"])
        self.assertIn("refresh_token", doc["grant_types_supported"])
        self.assertIn("none", doc["token_endpoint_auth_methods_supported"])


if __name__ == "__main__":
    unittest.main()
