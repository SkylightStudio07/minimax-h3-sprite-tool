"""Gemini layer separation without any network call: plan, spending guard, resume, layer list, route."""
from contextlib import closing
import base64
import io
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw
from werkzeug.security import generate_password_hash

import rigging_gemini as gemini
import rigging_v2

SIZE = (240, 400)  # width, height
CANVAS, OFFSET = (240, 427), (0, 13)  # what layer_tool pads it to: 9:16 is the nearest supported aspect
SHAPES = {  # back to front
    "back_hair": [((60, 20, 180, 200), (90, 60, 40))],
    "legwear": [((90, 260, 115, 380), (240, 200, 180)), ((125, 260, 150, 380), (240, 200, 180))],
    "topwear": [((85, 130, 155, 270), (60, 90, 160))],
    "arms": [((55, 140, 80, 250), (200, 80, 80)), ((160, 140, 185, 250), (200, 80, 80))],
    "face": [((85, 40, 155, 125), (250, 220, 200))],
    "features": [((95, 75, 110, 85), (40, 40, 60)), ((130, 75, 145, 85), (40, 40, 60)), ((112, 105, 128, 110), (180, 60, 70))],
    "front_hair": [((80, 25, 160, 65), (110, 75, 50))],
}


def picture(names, background=(0, 0, 0, 0)):
    image = Image.new("RGBA", SIZE, background)
    draw = ImageDraw.Draw(image)
    for name in SHAPES:
        if name in names:
            for box, colour in SHAPES[name]:
                draw.rectangle(box, fill=(*colour, 255))
    return image


def on_canvas(image):
    canvas = Image.new("RGBA", CANVAS, (255, 0, 255, 255))
    canvas.alpha_composite(image, OFFSET)
    return canvas


def box_2d(box):
    x0, y0, x1, y1 = box
    (width, height), (left, top) = CANVAS, OFFSET
    return [round((y0 + top) / height * 1000), round((x0 + left) / width * 1000), round((y1 + top) / height * 1000), round((x1 + left) / width * 1000)]


def analysis():
    joints = {"head": (120, 80), "neck": (120, 128), "shoulder_l": (75, 145), "arm_l": (68, 195), "hand_l": (68, 245),
              "shoulder_r": (165, 145), "arm_r": (172, 195), "hand_r": (172, 245), "hips": (120, 260),
              "knee_l": (102, 320), "foot_l": (102, 372), "knee_r": (138, 320), "foot_r": (138, 372)}
    def point(value):
        y0, x0, _, _ = box_2d((*value, *value))
        return {"x": x0, "y": y0}
    return {"subject": "a girl", "parts": [
        {"id": name, "description": "the " + name, "boxes": [box_2d(box) for box, _ in SHAPES[name]] if name == "arms" else [box_2d(SHAPES[name][0][0])]}
        for name in SHAPES if name != "features"],
        "features": [{"id": key, "box_2d": box_2d(box)} for key, (box, _) in zip(("eye_left", "eye_right", "mouth"), SHAPES["features"])],
        "front_to_back": ["front_hair", "face", "arms", "topwear", "legwear", "back_hair"],
        "joints": {key: point(value) for key, value in joints.items()}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.calls = []
        self.lock = threading.Lock()
        env = {"RIGGING_GEMINI": "team", "GEMINI_PROVIDER": "api-key", "GEMINI_API_KEY": "test", "RIGGING_GEMINI_DAILY_USD": "5"}
        for key in ("RIGGING_GEMINI_MODEL", "RIGGING_GEMINI_SIZE", "RIGGING_GEMINI_USD_PER_IMAGE"):
            env[key] = ""
        for item in (patch.dict(os.environ, env), patch.object(gemini, "WORK_ROOT", self.root / "work"),
                     patch.object(gemini, "LEDGER", self.root / "spend.jsonl"),
                     patch.object(gemini, "analyse", side_effect=lambda canvas: analysis()),
                     patch.object(gemini, "generate", side_effect=self.generate)):
            item.start()
            self.addCleanup(item.stop)
        self.addCleanup(self.tmp.cleanup)
        self.source = self.root / "source.png"
        picture(SHAPES).save(self.source)

    def generate(self, prompt, source, aspect):
        name = next(name for name in SHAPES if f"KEEP ONLY: the {name}" in prompt) if "only the eyes" not in prompt else "features"
        with self.lock:
            self.calls.append(name)
        stream = io.BytesIO()
        on_canvas(picture([name])).convert("RGB").save(stream, "JPEG", quality=95)
        return stream.getvalue(), ".jpg"


class SeparationTests(Base):
    def test_layers_keep_source_pixels_order_and_see_through_names(self):
        messages = []
        result = gemini.separate("job1", self.source, lambda **change: messages.append(change["message"]))
        info = json.loads(result["layers"].read_text(encoding="utf-8"))
        names = [item["name"] for item in info["layers"]]
        self.assertEqual((info["width"], info["height"]), SIZE)
        self.assertEqual([n for n in names if n != "residual"][0], "back hair")
        self.assertEqual(names[-1], "front hair")
        self.assertTrue({"handwear-r", "handwear-l", "eyewhite-r", "eyewhite-l", "mouth", "face", "topwear"} <= set(names))
        self.assertLess(names.index("face"), names.index("eyewhite-r"))
        layers = {item["name"]: item for item in info["layers"]}
        self.assertLess(layers["handwear-r"]["left"], layers["handwear-l"]["left"])  # -r is the smaller x, as in See-through
        self.assertEqual((info["layers"][0]["depth_median"], info["layers"][-1]["depth_median"]), (1, 0))
        stacked = Image.new("RGBA", SIZE)
        for item in info["layers"]:
            with Image.open(result["layers"].parent / item["filename"]) as part:
                stacked.alpha_composite(part.convert("RGBA"), (item["left"], item["top"]))
        difference = np.abs(np.asarray(stacked).astype(int) - np.asarray(picture(SHAPES)).astype(int))
        self.assertLess(difference.mean(), 2)
        self.assertEqual((result["images"], len(self.calls)), (7, 7))
        self.assertAlmostEqual(result["usd"], 7 * .0504, places=3)
        self.assertTrue(result["preview"].is_file())
        self.assertIn("7/7", " ".join(messages))
        self.assertAlmostEqual(result["pose"]["hips"]["x"], 120, delta=2)
        self.assertAlmostEqual(result["pose"]["hips"]["y"], 260, delta=2)
        self.assertEqual(set(result["pose"]), set(rigging_v2.POSE_KEYS))

    def test_failure_stops_without_retry_and_next_request_pays_only_for_the_rest(self):
        original = self.generate
        def broken(prompt, source, aspect):
            if len(self.calls) == 3:
                self.calls.append("refused")
                raise RuntimeError("refused")
            return original(prompt, source, aspect)
        with patch.object(gemini, "WORKERS", 1), patch.object(gemini, "generate", side_effect=broken):
            with self.assertRaisesRegex(RuntimeError, "3장은 저장해 뒀어요.*남은 4장"):
                gemini.separate("job1", self.source, lambda **change: None)
        self.assertEqual((len(self.calls), self.calls[-1]), (4, "refused"))
        self.assertAlmostEqual(gemini.spent_today(), 4 * .0504)
        self.calls.clear()
        result = gemini.separate("job2", self.source, lambda **change: None)
        self.assertEqual(len(self.calls), 4)
        self.assertAlmostEqual(result["usd"], 4 * .0504, places=3)
        self.calls.clear()  # a finished picture starts over as a new version
        gemini.separate("job3", self.source, lambda **change: None)
        self.assertEqual(len(self.calls), 7)

    def test_wrong_setting_costs_one_call(self):
        with patch.object(gemini, "generate", side_effect=RuntimeError("404")) as call:
            with self.assertRaises(RuntimeError):
                gemini.separate("job1", self.source, lambda **change: None)
        self.assertEqual(call.call_count, 1)

    def test_daily_limit_and_unusable_analysis_stop_before_any_image(self):
        with patch.dict(os.environ, {"RIGGING_GEMINI_DAILY_USD": "0.2"}):
            with self.assertRaisesRegex(RuntimeError, "한도"):
                gemini.separate("job1", self.source, lambda **change: None)
        with patch.object(gemini, "WORK_ROOT", self.root / "other"), patch.object(gemini, "analyse", return_value={"parts": []}):
            with self.assertRaisesRegex(ValueError, "파츠를 충분히"):
                gemini.separate("job1", self.source, lambda **change: None)
        self.assertEqual(self.calls, [])

    def test_visible_rim_uses_source_colour_but_covered_rim_stays_generated(self):
        work = self.root / "edges"
        (work / "layers").mkdir(parents=True)
        Image.new("RGBA", (60, 60), (250, 220, 200, 255)).save(work / "source.png")
        def layer(name, box):
            image = Image.new("RGBA", (60, 60)); ImageDraw.Draw(image).rectangle(box, fill=(20, 60, 20, 255)); image.save(work / "layers" / name)
        layer("near.png", (0, 0, 29, 59)); layer("far.png", (10, 5, 50, 55))
        gemini.restore_edges(work, ["near", "far"])
        with Image.open(work / "layers" / "far.png") as far:
            self.assertEqual(far.getpixel((50, 30))[:3], (250, 220, 200))
            self.assertEqual(far.getpixel((10, 30))[:3], (20, 60, 20))
            self.assertEqual(far.getpixel((30, 6))[:3], (20, 60, 20))

    def test_order_repairs_a_wrong_analysis(self):
        present = ["front_hair", "features", "topwear", "face", "back_hair"]
        order = gemini.order_parts(present, ["back_hair", "face", "front_hair", "front_hair", "wings"])
        self.assertEqual(sorted(order), sorted(present))
        self.assertEqual(order.index("features") + 1, order.index("face"))
        self.assertLess(order.index("front_hair"), order.index("features"))

    def test_key_colour_avoids_the_characters_own_colours(self):
        self.assertEqual(gemini.key_colour(Image.new("RGBA", (40, 40), (240, 40, 230, 255))), "green")
        self.assertEqual(gemini.key_colour(Image.new("RGBA", (40, 40), (30, 230, 40, 255))), "magenta")

    def test_request_uses_image_mode_and_hides_provider_errors(self):
        class Response:
            ok = True
            def json(self):
                stream = io.BytesIO(); Image.new("RGB", (4, 4)).save(stream, "PNG")
                return {"candidates": [{"content": {"parts": [{"text": "ok"}, {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(stream.getvalue()).decode()}}]}}]}
        real = REAL_GENERATE
        with patch.object(gemini.music_prompts, "_gemini_post", return_value=Response()) as call:
            self.assertEqual(real("p", b"x", "2:3")[1], ".png")
        body = call.call_args.args[0]
        self.assertEqual(body["generationConfig"], {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "2:3", "imageSize": "2K"}})
        with patch.object(gemini.music_prompts, "_gemini_post", side_effect=RuntimeError("url?key=PRIVATE")):
            with self.assertRaises(RuntimeError) as caught:
                real("p", b"x", "2:3")
        self.assertNotIn("PRIVATE", str(caught.exception))


REAL_GENERATE = gemini.generate


class AccessTests(Base):
    def test_off_by_default_and_each_reason(self):
        with patch.dict(os.environ, {"RIGGING_GEMINI": ""}):
            self.assertEqual(gemini.status_payload("admin")["reason"], "off")
        with patch.dict(os.environ, {"RIGGING_GEMINI": "admin"}):
            self.assertTrue(gemini.status_payload("admin")["available"])
            self.assertEqual(gemini.status_payload("user")["reason"], "admin-only")
        with patch.dict(os.environ, {"RIGGING_GEMINI_MODEL": "unknown-model"}):
            self.assertEqual(gemini.status_payload("admin")["reason"], "unknown-price")
        with patch.dict(os.environ, {"RIGGING_GEMINI_DAILY_USD": "0.05"}):
            self.assertEqual(gemini.status_payload("admin")["reason"], "daily-limit")
        self.assertTrue(gemini.status_payload("user")["available"])
        self.assertLessEqual(set(gemini.REASONS), {"off", "not-configured", "unknown-price", "admin-only", "daily-limit"})

    def test_route_needs_permission_and_consent_and_worker_skips_the_gpu(self):
        import team_server as server
        data = self.root / "data"
        ran = threading.Event()
        app = server.create_app(data, runner=lambda *_: None)
        with closing(sqlite3.connect(data / "team.sqlite3")) as con, con:
            con.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?)", (1, "owner", "o", generate_password_hash("owner-password-1"), "approved", "admin", time.time()))
        client, headers = app.test_client(), {"X-Sprite-Request": "1"}
        client.post("/api/login", json=dict(username="owner", password="owner-password-1"), headers=headers)
        def data_url(image):
            stream = io.BytesIO(); image.save(stream, "PNG")
            return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()
        def mask(box):
            image = Image.new("RGBA", SIZE); ImageDraw.Draw(image).rectangle(box, fill=(255, 255, 255, 255)); return data_url(image)
        eye_left, eye_right, mouth = [box for box, _ in SHAPES["features"]]
        body = dict(imageData=data_url(picture(SHAPES)), separationBackend="gemini-layers", eyeLeftMask=mask(eye_left), eyeRightMask=mask(eye_right), mouthMask=mask(mouth))
        def post(**extra):
            return client.post("/api/rigging/generate", json=body | extra, headers=headers)
        with patch.dict(os.environ, {"RIGGING_GEMINI": "off"}):
            self.assertEqual(post(costAccepted=True).status_code, 403)
        self.assertEqual(post().status_code, 400)
        self.assertEqual(post(costAccepted="yes").status_code, 400)
        response = post(costAccepted=True)
        self.assertEqual(response.status_code, 202)
        self.assertTrue(client.get("/api/status").json["rigging"]["geminiLayers"]["available"])
        page = client.get("/rig-viewer/index.html")
        self.assertEqual(page.status_code, 200)
        page.close()
        self.assertEqual(client.get("/rig-viewer/README.md").status_code, 404)
        self.assertEqual(app.test_client().get("/rig-viewer/index.html").status_code, 401)
        original = server.rigging.update_job
        with patch.object(server.rigging, "start_comfy") as start, patch.object(server.rigging, "comfy_ready") as ready, \
             patch.object(server.rigging, "run_job", side_effect=lambda jid, p: ran.set()):
            try:
                thread = app.start_worker()
                self.assertTrue(ran.wait(4))
            finally:
                app.stop_worker(); thread.join(4); server.rigging.update_job = original
            start.assert_not_called(); ready.assert_not_called()

    def test_whole_job_reaches_a_rig_with_the_analysed_skeleton(self):
        import rigging_engine as engine
        if not engine.PYTHON.is_file():
            self.skipTest("rigging runtime is not installed")
        def data_url(image):
            stream = io.BytesIO(); image.save(stream, "PNG")
            return base64.b64encode(stream.getvalue()).decode()
        def mask(box):
            image = Image.new("RGBA", SIZE); ImageDraw.Draw(image).rectangle(box, fill=(255, 255, 255, 255)); return data_url(image)
        eye_left, eye_right, mouth = [box for box, _ in SHAPES["features"]]
        states = {}
        with patch.object(engine, "RESULT_ROOT", self.root / "results"), patch.object(engine, "INPUT_ROOT", self.root / "input"), \
             patch.object(engine, "update_job", side_effect=lambda jid, **change: states.update(change)), patch.object(engine.requests, "post") as gpu:
            engine.run_job("job9", dict(imageData=data_url(picture(SHAPES)), separationBackend="gemini-layers",
                                        eyeLeftMask=mask(eye_left), eyeRightMask=mask(eye_right), mouthMask=mask(mouth)))
        gpu.assert_not_called()
        self.assertEqual(states["state"], "complete")
        self.assertIn("7장", states["message"])
        folder = self.root / "results" / "job9"
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        hips = next(bone for bone in manifest["rigEditor"]["bones"] if bone["name"] == "hips")
        self.assertAlmostEqual(hips["y"], 260, delta=2)
        self.assertNotIn("mouth", [part["runtimeName"] for part in manifest["parts"]])
        self.assertTrue((folder / "character.psd").is_file())
        self.assertGreater(rigging_v2.build_package(folder, Path(__file__).parent / "unity-v2", 0)["bones"], 17)


if __name__ == "__main__":
    unittest.main()
