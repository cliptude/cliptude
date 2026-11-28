"""measure_script on a synthetic channel: one reused thumbnail, one title formula, one recycled script."""

import tempfile
from pathlib import Path
from unittest import TestCase, skipUnless
import importlib.util

from cliptude_mcp import channel_similarity as cs


def _video(root: Path, name: str, title: str, script: str, colour, thumb_from: Path | None = None):
    from PIL import Image, ImageDraw
    d = root / name
    (d / "frames").mkdir(parents=True)
    (d / "title.txt").write_text(title)
    (d / "transcript.txt").write_text(script)
    if thumb_from:
        (d / "thumb.jpg").write_bytes(thumb_from.read_bytes())
    else:
        im = Image.new("RGB", (480, 360), colour)
        ImageDraw.Draw(im).rectangle((40 + hash(name) % 200, 40, 300, 300), fill=(255 - colour[0], 90, 30))
        im.save(d / "thumb.jpg")
    Image.new("RGB", (480, 270), colour).save(d / "frames" / "f05.jpg")
    return d


@skipUnless(importlib.util.find_spec("PIL"), "Pillow runs on the agent's side; not a package dependency")
class MeasureTests(TestCase):
    def test_finds_reuse_formula_and_recycled_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            same = "in this video we look at how one decision changed everything for the company and its people " * 5
            a = _video(root, "a", "1 Year Locked In a School", same, (200, 30, 30))
            _video(root, "b", "1 Year Locked In a Warehouse", same, (30, 200, 30), thumb_from=a / "thumb.jpg")
            _video(root, "c", "Why Rome Fell", "the empire did not fall in a day it rotted from within slowly", (30, 30, 200))
            out = cs.measure(root)
        self.assertEqual(out["videos"], 3)
        ab = next(r for r in out["closest"]["thumbnails"] if {r["a"], r["b"]} == {"a", "b"})
        self.assertEqual(ab["thumb_bits"], 0)
        self.assertEqual(out["closest"]["titles"][0]["title_formula"], 1.0)
        self.assertGreaterEqual(out["closest"]["scripts"][0]["script"], 0.9)
        self.assertIn("thumbs_sheet", out["sheets_to_look_at"])
        self.assertIn("frames_sheet", out["sheets_to_look_at"])

    def test_title_formula_ignores_topic_words(self):
        self.assertEqual(cs.title_formula("Why Rome Fell"), cs.title_formula("Why Apple Collapsed"))
        self.assertNotEqual(cs.title_formula("Why Rome Fell"), cs.title_formula("Rome: The Complete Story"))
