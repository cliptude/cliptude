"""channel_policy_check: a static audit kit the calling agent runs itself; Cliptude's server never fetches the channel."""

import asyncio
from unittest import TestCase
from unittest.mock import patch

from cliptude_mcp import channel_policy


class AuditKitTests(TestCase):
    def test_full_kit_has_policies_checks_and_scoring(self):
        kit = channel_policy.audit_kit("https://www.youtube.com/@example", videos_to_sample=12)
        self.assertEqual(kit["channel_url"], "https://www.youtube.com/@example")
        self.assertIn("does not fetch", kit["who_runs_it"])
        self.assertIn("12 most recent", kit["before_you_start"][1])
        ids = {c["id"] for c in kit["checks"]}
        self.assertIn("interchangeable_videos", ids)
        self.assertIn("linked_channels", ids)
        for check in kit["checks"]:
            self.assertTrue(check["red_flags"] and check["fixes"] and check["how_to_check"])
            self.assertIn(check["policy"], {p["id"] for p in channel_policy.POLICIES})
        for policy in kit["policies"]:
            self.assertTrue(policy["url"].startswith("https://"))
        self.assertIn("overall", kit["scoring"])

    def test_focus_limits_checks_policies_and_levers(self):
        kit = channel_policy.audit_kit(focus=["upload_volume"])
        self.assertEqual([c["id"] for c in kit["checks"]], ["upload_volume"])
        self.assertEqual([p["id"] for p in kit["policies"]], ["spam_deceptive"])
        self.assertEqual(kit["cliptude_levers"], [])

    def test_kit_carries_collection_rubrics_and_the_measure_script(self):
        kit = channel_policy.audit_kit()
        for key in ("how_to_collect", "thumbnail_rubric", "frames_rubric", "script_review", "report_format"):
            self.assertIn(key, kit)
        self.assertIn("def measure(", kit["measure_script"])
        self.assertNotIn("measure_script", channel_policy.audit_kit(include_script=False))
        urls = {p["url"] for p in channel_policy.POLICIES}
        self.assertIn("https://support.google.com/youtube/answer/9288567", urls)  # the howyoutubeworks URL was a 404

    def test_kit_carries_the_enforcement_record_and_2027_thresholds(self):
        kit = channel_policy.audit_kit()
        self.assertIn("hand_made_is_not_safe", kit["enforcement_record"])
        self.assertIn("https://support.google.com/youtube/answer/12843009", {p["url"] for p in kit["policies"]})

    def test_dark_motion_graphics_frames_are_not_counted_as_reused(self):
        import tempfile
        from pathlib import Path

        from PIL import Image, ImageDraw

        from cliptude_mcp import channel_similarity

        with tempfile.TemporaryDirectory() as tmp:
            # same centred blob on a navy ground, different picture brightness: dHash (signs of neighbour differences)
            # calls these the same frame; the grey difference check does not
            for v, (shape, colour) in enumerate([("ellipse", "white"), ("ellipse", (70, 70, 90))]):
                d = Path(tmp) / f"v{v}" / "frames"
                d.mkdir(parents=True)
                (d.parent / "title.txt").write_text(f"video {v}")
                im = Image.new("RGB", (480, 270), (10, 12, 40))
                getattr(ImageDraw.Draw(im), shape)((160, 70, 320, 200), fill=colour)
                im.save(d / "f05.jpg")
            self.assertEqual(channel_similarity.measure(Path(tmp))["share_of_pairs"]["frames_reused"], 0.0)

    def test_unknown_focus_is_an_error(self):
        kit = channel_policy.audit_kit(focus=["nope"])
        self.assertIn("unknown check ids: nope", kit["error"])
        self.assertIn("metadata", kit["check_ids"])


class ToolTests(TestCase):
    def test_tool_is_read_only_and_never_calls_the_api(self):
        from cliptude_mcp.server import build_server

        server = build_server()
        tool = {t.name: t for t in asyncio.run(server.list_tools())}["channel_policy_check"]
        self.assertTrue(tool.annotations.read_only_hint)
        self.assertIn("YOU run the audit", tool.description)
        with patch("cliptude_mcp.server._client", side_effect=AssertionError("no API call")):
            out = asyncio.run(server.call_tool("channel_policy_check", {"channel_url": "https://www.youtube.com/@x"}))
        self.assertIn("interchangeable_videos", str(out))
