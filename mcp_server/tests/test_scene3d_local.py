"""3D scenes on the user's own Blender (cliptude_mcp/blender_local, `cliptude 3d local`, run_local_blender) and the
hosted `cliptude 3d` commands. Real Blender runs when it is installed; nothing touches the network."""

from __future__ import annotations

import asyncio
import io
import json
import os
import shutil
import tempfile
import warnings
from contextlib import redirect_stdout
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import MagicMock, patch

from cliptude_mcp import blender_local, cli
from cliptude_mcp import server as srv

REPO = Path(__file__).resolve().parents[2]
BUILD = """
scene = bpy.context.scene
bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0.5)); bpy.context.object.name = "HERO_box"
cam = bpy.data.objects.new("CAM_main", bpy.data.cameras.new("CAM_main")); scene.collection.objects.link(cam)
cam.location = (0, -6, 2.5); cam.rotation_euler = (math.radians(72), 0, 0); scene.camera = cam
scene.render.engine = "BLENDER_WORKBENCH"; scene.render.resolution_x = 160; scene.render.resolution_y = 90
t = artifacts.file(name="preview.png", media_type="image/png"); scene.render.filepath = str(t.path)
scene.render.image_settings.media_type = "IMAGE"; scene.render.image_settings.file_format = "PNG"
bpy.ops.render.render(write_still=True); t.publish()
result = sorted(o.name for o in scene.objects)
"""


def _tools(remote: bool) -> set[str]:
    with patch.dict(os.environ, {"CLIPTUDE_BASE_URL": "https://api.test.invalid", "CLIPTUDE_API_KEY": "clp_test",
                                 "CLIPTUDE_BROWSER_PICKER": "0"}), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mcp = srv.build_server(with_http_auth=remote)
        return {t.name for t in asyncio.run(mcp.list_tools())}


class LocalBlenderWiringTests(TestCase):
    @skipUnless((REPO / "videos" / "scene3d").is_dir(), "not in the Cliptude repo")
    def test_runner_copies_match_the_hosted_ones(self):
        for name in ("bpy_runner.py", "studio_kit.py", "shelf.json"):
            self.assertEqual((REPO / "videos" / "scene3d" / name).read_text(),
                             (Path(blender_local.__file__).parent / name).read_text(),
                             f"copy videos/scene3d/{name} to cliptude_mcp/blender_local/")

    @skipUnless((REPO / "videos" / "scene3d").is_dir(), "not in the Cliptude repo")
    def test_shared_helpers_match_the_hosted_ones(self):
        import ast

        def funcs(path):
            src = path.read_text()
            return {n.name: ast.get_source_segment(src, n) for n in ast.parse(src).body
                    if isinstance(n, ast.FunctionDef)}

        ours = funcs(Path(blender_local.__file__).parent / "local_run.py")
        hosted = funcs(REPO / "videos" / "scene3d" / "sandbox.py")
        for name in ("_safe_rel", "_folder_size", "_evict", "resolve_resources"):
            self.assertEqual(ours[name], hosted[name], f"{name}: copy the hosted version to local_run.py")

    def test_local_tools_only_on_the_users_own_server(self):
        local, remote = _tools(remote=False), _tools(remote=True)
        self.assertTrue({"run_local_blender", "local_blender_doctor", "edit_3d_scene"} <= local)
        self.assertNotIn("run_local_blender", remote)
        self.assertNotIn("local_blender_doctor", remote)
        self.assertIn("edit_3d_scene", remote)

    def test_no_blender_is_a_clear_answer(self):
        with patch.object(blender_local, "find_blender", return_value=None):
            self.assertFalse(blender_local.doctor()["ok"])
            out = blender_local.run("x.blend", mode="run", code="result = 1")
        self.assertEqual(out["error"]["code"], "NO_BLENDER")

    def test_input_checks(self):
        with patch.object(blender_local, "find_blender", return_value="/bin/blender"):
            with self.assertRaises(ValueError):
                blender_local.run("scene.txt", mode="run", code="x = 1")
            with self.assertRaises(ValueError):
                blender_local.run("scene.blend", mode="run", code="")
            self.assertEqual(blender_local.run("/nope/scene.blend", mode="query", code="x = 1")["error"]["code"],
                             "NO_SCENE")


class HostedCliTests(TestCase):
    def test_edit_waits_and_downloads(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        code = tmp / "build.py"
        code.write_text("result = 1")
        client = MagicMock()
        done = {"id": "op1", "status": "succeeded", "artifacts": []}
        client.request.side_effect = [{"id": "op1", "status": "queued"}, done]
        with patch.object(cli, "CliptudeClient", return_value=client), patch("time.sleep"), \
                redirect_stdout(io.StringIO()) as out:
            cli.main(["3d", "edit", "11111111-2222", "--code", str(code), "--revision", "2", "--operation-id", "e1",
                      "--wait"])
        first = client.request.call_args_list[0]
        self.assertEqual(first.args, ("POST", "/api/v1/3d-scenes/11111111-2222/run"))
        self.assertEqual(first.kwargs["json_body"], {"code": "result = 1", "revision": 2, "operation_id": "e1"})
        self.assertEqual(json.loads(out.getvalue())["status"], "succeeded")


@skipUnless(blender_local.find_blender(), "Blender is not installed")
class LocalBlenderRealTests(TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def test_build_query_export_import_and_cli(self):
        scene = self.tmp / "room.blend"
        out = blender_local.run(str(scene), mode="run", code=BUILD)
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["result"], ["CAM_main", "HERO_box"])
        self.assertEqual(Path(out["artifacts"][0]["path"]).read_bytes()[:4], b"\x89PNG")
        self.assertTrue(scene.is_file())
        q = blender_local.run(str(scene), mode="query", code='result = bpy.data.objects["HERO_box"].dimensions[0]')
        self.assertAlmostEqual(q["result"], 2.0, places=3)
        ex = blender_local.run(str(scene), mode="export", out_dir=str(self.tmp / "exp"))
        glb = Path(ex["artifacts"][0]["path"])
        self.assertEqual(glb.read_bytes()[:4], b"glTF")
        im = blender_local.run(str(scene), mode="import", model=str(glb), name="copy", fit_m=0.5)
        self.assertTrue(im["ok"], im)
        self.assertEqual(im["result"]["object"], "ASSET_copy")
        self.assertTrue(scene.with_suffix(".blend1").is_file())
        bad = blender_local.run(str(scene), mode="query", code='result = bpy.data.objects["nope"]')
        self.assertEqual(bad["error"]["code"], "PYTHON_EXCEPTION")
        # the CLI: no sign-in needed
        code = self.tmp / "q.py"
        code.write_text("result = len(bpy.data.objects)")
        with redirect_stdout(io.StringIO()) as buf:
            cli.main(["3d", "local", "query", str(scene), "--code", str(code)])
        self.assertEqual(json.loads(buf.getvalue())["result"], 4)  # box, camera, ASSET_copy + its box
