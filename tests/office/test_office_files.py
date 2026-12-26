"""Offline fixtures for Office files and mocked media adapters."""
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch, Mock

from PIL import Image
import openpyxl
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[2]


def script(name):
    skill, source = name.split("/")
    return ROOT / ("huashu-" + skill) / "scripts" / (source + ".py")


def run(name, *args, success=True):
    result = subprocess.run([sys.executable, "-B", str(script(name)), *map(str, args)],
                            capture_output=True, encoding="utf8", env={**os.environ, "PYTHONUTF8": "1"})
    if (result.returncode == 0) != success:
        raise AssertionError(result.stderr)
    return result.stdout


def client_call(name, *args, size=(640, 360)):
    image = io.BytesIO()
    Image.new("RGB", size).save(image, "PNG")
    generate = Mock(return_value=NS(parts=[NS(text=None, inline_data=NS(data=image.getvalue()))], text="mock"))
    client = NS(models=NS(generate_content=generate))
    types = NS(GenerateContentConfig=dict, ImageConfig=dict, Part=dict, Blob=dict, Content=dict,
               VideoMetadata=dict, FileData=dict)
    sdk = NS(Client=lambda **kw: client, types=types)
    with patch.dict(sys.modules, {"google": NS(genai=sdk), "google.genai": sdk}), \
            patch.dict(os.environ, {"GEMINI_BASE_URL": "", "GEMINI_API_KEY": "test"}), \
            patch.object(sys, "argv", [str(script(name)), *map(str, args)]):
        runpy.run_path(str(script(name)), run_name="__main__")
    assert generate.call_count == 1
    return generate.call_args.kwargs


class FileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_json(self):
        book = openpyxl.Workbook()
        for sheet in [book.active, book.create_sheet("第二")]:
            sheet.append(["日期", "值"])
            sheet.append(["周一", 100])
        xls = self.root / "表.xlsx"
        book.save(xls)
        for flags in ([], ["--summary"]):
            result = json.loads(run("data-pro/read_excel", xls, "--format", "json", *flags))
            self.assertEqual(len(result["sheets"]), 2)
        self.assertIn("周一", run("data-pro/read_excel", xls))

    def test_slides(self):
        paths = [self.root / f"{i}.png" for i in range(3)]
        for path in paths[::2]:
            Image.new("RGB", (640, 360)).save(path)
        output = self.root / "deck.pptx"
        args = (*paths, "--layout", "title_above", "--titles", "A", "B", "C", "-o", output)
        run("slides/create_slides", *args, success=False)
        self.assertFalse(output.exists())
        run("slides/create_slides", *args, "--skip-missing")
        text = [[s.text for s in page.shapes if s.has_text_frame] for page in Presentation(output).slides]
        self.assertEqual(text, [["A"], ["C"]])
        for flags in ([], ["--inventory"]):
            result = json.loads(run("data-pro/read_pptx", output, "--format", "json", *flags))
            self.assertEqual(len(result["slides"]), 2)

    def test_video(self):
        source = self.root / "fake.mp4"
        source.write_bytes(b"test")
        for path in [source, "https://example.invalid/v.mp4"]:
            request = client_call("douyin-script/analyze_video", "--video", path, "--prompt", "sample",
                                  "--start", 3, "--end", 6, "--fps", 4)
            self.assertEqual(request["contents"]["parts"][0]["video_metadata"],
                             {"start_offset": "3s", "end_offset": "6s", "fps": 4})
        extract = runpy.run_path(str(script("douyin-script/download_douyin")))["extract_douyin_urls"]
        self.assertEqual(extract(["https://v.douyin.com/x/ 分享文字", "https://v.douyin.com.evil/test"]),
                         ["https://v.douyin.com/x/"])
        video = runpy.run_path(str(script("douyin-script/analyze_video")))
        client = Mock()
        for state in ("FAILED", "PROCESSING"):
            client.files.upload.return_value = NS(name="test", state=NS(name=state))
            with patch.object(video["time"], "monotonic", side_effect=[0, 301]), self.assertRaises(SystemExit):
                video["upload_and_wait"](client, "test")

    def test_images(self):
        for aspect, ratio, given, expected in [("cover", "21:9", (700, 300), (1800, 766)),
                                                ("square", "1:1", (320, 320), (1080, 1080)),
                                                ("wide", "16:9", (640, 360), (1920, 1080)),
                                                ("standard", "4:3", (640, 480), (1440, 1080)),
                                                ("", "3:4", (360, 480), (1080, 1440))]:
            script_name = "wechat-image/generate_image" if aspect else "xhs-image/generate_image"
            path = self.root / ((aspect or "xhs") + ".png")
            args = ["--prompt", "x", "--filename", path] + (["--aspect", aspect] if aspect else [])
            with self.assertRaises(SystemExit):
                client_call(script_name, *args, size=(500, 200))
            self.assertTrue(path.with_suffix(".pending.png").is_file())
            self.assertFalse(path.exists())
            request = client_call(script_name, *args, size=given)
            self.assertEqual(request["config"]["image_config"]["aspect_ratio"], ratio)
            with Image.open(path) as image:
                self.assertEqual(image.size, expected)

    def test_pdf_preflight(self):
        from contextlib import nullcontext
        from urllib.parse import unquote
        import re
        # Inspect real HTML without loading PDF native libraries.
        src = self.root / "sample.md"
        image = self.root / "图.png"
        Image.new("RGB", (64, 48)).save(image)
        heading = "### 1.1 " + "汉" * 55
        src.write_text("# 标题\n\n## 1. 说明\n\n" + heading + "\n\n" + heading +
                       "\n\n~~~markdown\n## 2. 假标题\n~~~\n\n" + chr(96)*3 +
                       "\n## 3. 示例\n" + chr(96)*3 + "\n\n![图片](图.png)\n", encoding="utf8")
        source = ROOT / "huashu-md-to-pdf/scripts/convert.py"
        hv = ROOT / "hv-analysis/scripts/md_to_pdf.py"
        for tool in [source, hv]:
            output = self.root / (tool.stem + ".pdf")
            args = [str(tool), str(src)] + (["-o"] if tool == source else []) + [str(output), "--html-only"]
            with patch.object(sys, "argv", args), self.assertRaises(SystemExit) if tool == source else nullcontext() as done:
                runpy.run_path(str(tool), run_name="__main__")
            if tool == source:
                self.assertEqual(done.exception.code, 0)
            content = output.with_suffix(".html").read_text(encoding="utf8")
            self.assertIn("图.png", unquote(content))
            self.assertIn("file:", content)
            self.assertNotIn("数字生命卡兹克", content)
            if tool == source:
                ids = re.findall(r'href="#([^"]+)"', content)
                self.assertEqual(len(ids), 3)
                self.assertEqual(len(set(ids)), 3)
                self.assertTrue(all(content.count('id="' + anchor + '"') == 1 for anchor in ids))
                self.assertIn("## 2. 假标题", content)
                self.assertIn("## 3. 示例", content)

    def test_human_writing(self):
        path = ROOT / "human-writing/scripts/check_prose.py"
        self.assertEqual(len(list(path.parents[1].rglob("SKILL.md"))), 1)
        checker = runpy.run_path(str(path))
        for fence in ("~"*3, chr(96)*3, chr(96)*4):
            text = fence + "python\nif ready:\n    run()\n" + fence + "\n正文：继续。"
            masked = checker["mask_non_prose"](text)
            self.assertNotIn("if ready", masked)
            self.assertEqual(masked.index("正文"), text.index("正文"))
        for spaces in ("", "  ", "\t"):
            with patch.object(sys, "argv", [str(path), "-"]), \
                    patch.object(sys, "stdin", io.StringIO("小明说：" + spaces + "“再吃一碗。”")):
                self.assertEqual(checker["main"](), 0)
