"""Sponsor-finder MCP tools: listed only when Provider Settings -> Sponsor Finder is on, never in the directory profile."""

import os
from unittest import TestCase
from unittest.mock import MagicMock, patch

from cliptude_mcp import sponsor_tools

NAMES = {"find_sponsors", "get_sponsor_brand", "get_channel_income", "find_brand_contact"}


def _names(mcp):
    return {t.name for t in mcp._tool_manager.list_tools()}


class SponsorToolsTests(TestCase):
    def build(self, switch, profile="full"):
        from cliptude_mcp.server import build_server

        env = {"CLIPTUDE_BASE_URL": "https://api.test.invalid", "CLIPTUDE_API_KEY": "clp_test",
               "CLIPTUDE_SPONSOR_TOOLS": switch}
        with patch.dict(os.environ, env):
            return build_server(profile=profile)

    def test_off_lists_no_sponsor_tools(self):
        self.assertFalse(NAMES & _names(self.build("off")))

    def test_on_lists_them_on_the_full_server_only(self):
        self.assertTrue(NAMES <= _names(self.build("on")))
        self.assertFalse(NAMES & _names(self.build("on", profile="directory")))

    def test_status_is_asked_once_and_a_failure_means_off(self):
        sponsor_tools._checked.clear()
        with patch.dict(os.environ, {"CLIPTUDE_SPONSOR_TOOLS": ""}), \
                patch.object(sponsor_tools.httpx, "get", side_effect=OSError("down")) as get:
            self.assertFalse(sponsor_tools.sponsor_finder_enabled("https://x.invalid"))
            self.assertFalse(sponsor_tools.sponsor_finder_enabled("https://x.invalid"))
        self.assertEqual(get.call_count, 1)
        sponsor_tools._checked.clear()
        ok = MagicMock(status_code=200, json=lambda: {"enabled": True})
        with patch.dict(os.environ, {"CLIPTUDE_SPONSOR_TOOLS": ""}), patch.object(sponsor_tools.httpx, "get", return_value=ok):
            self.assertTrue(sponsor_tools.sponsor_finder_enabled("https://y.invalid"))
        sponsor_tools._checked.clear()

    def test_contact_lookup_sends_the_review_token(self):
        mcp = self.build("on")
        tool = {t.name: t for t in mcp._tool_manager.list_tools()}["find_brand_contact"]
        with patch("cliptude_mcp.client.CliptudeClient.request", return_value={"people": []}) as req:
            tool.fn(domain="Gusto.com ", review_token="tok")
        args, kwargs = req.call_args
        self.assertEqual(args, ("POST", "/api/v1/sponsors/gusto.com/people"))
        self.assertEqual(kwargs["json_body"], {"review_token": "tok"})
