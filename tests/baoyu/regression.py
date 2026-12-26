"""Offline CLI regressions. Run with Python 3, Pillow, Bun and installed skill dependencies."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]


class Regression(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.env = {k: v for k, v in os.environ.items() if k.upper() in
                    ("PATH", "SYSTEMROOT", "PATHEXT", "COMSPEC", "WINDIR", "SYSTEMDRIVE")}
        for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "TEMP", "TMP"):
            self.env[key] = str(self.base)
        self.env["PYTHONUTF8"] = "1"
        self.env["npm_config_offline"] = "true"

    def cli(self, skill, *args, entry="main", ok=True):
        cmd = [sys.executable] if skill == "gzh-design" else ["bun", "--no-install"]
        module = ROOT / (skill if skill == "gzh-design" else "baoyu-" + skill)
        cmd.append(module / "scripts" / (entry + (".py" if skill == "gzh-design" else ".ts")))
        result = subprocess.run([*cmd, *args], env=self.env, cwd=self.base, timeout=120,
                                capture_output=True, encoding="utf8", errors="replace",
                                stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout

    def check_export(self, skill, names, manifest):
        for i, name in enumerate(names):
            Image.new("RGB", (100 + i, 80), "blue").save(self.base / name)
        Image.new("RGB", (999, 80), "red").save(self.base / (names[1][:-4] + "-backup-20261201-123456.png"))
        out = self.base / "pages.pdf"
        plan = self.base / manifest

        def check(active):
            log = self.cli(skill, ".", "-o", out, entry="merge-to-pdf")
            self.assertEqual(re.findall(r"Added: (\S+)", log), active)
            js = 'const pdf=await (await import("pdf-lib")).PDFDocument.load(await Bun.file(process.argv[1]).arrayBuffer()); console.log(JSON.stringify(pdf.getPages().map(p=>p.getWidth())))'
            widths = subprocess.check_output(["bun", "--no-install", "-e", js, out], cwd=ROOT, env=self.env)
            self.assertEqual(json.loads(widths), [100 + names.index(n) for n in active])
            if skill == "slide-deck":
                ppt = self.base / "pages.pptx"
                self.cli(skill, ".", "-o", ppt, entry="merge-to-pptx")
                with ZipFile(ppt) as archive:
                    slides = [n for n in archive.namelist() if re.fullmatch(r"ppt/slides/slide\d+.xml", n)]
                    images = [archive.read(n) for n in archive.namelist() if n.startswith("ppt/media/") and n.endswith(".png")]
                self.assertEqual(len(slides), len(active))
                self.assertEqual(images, [(self.base / n).read_bytes() for n in active])

        check(names)
        plan.write_text("".join("**Filename**: " + n + "\n" for n in names[:-1]), encoding="utf8")
        check(names[:-1])
        for invalid in [names[0], "03-page-missing.png" if skill == "comic" else "03-slide-missing.png"]:
            plan.write_text(f"Filename: {names[0]}\nFilename: {invalid}\n", encoding="utf8")
            self.cli(skill, ".", entry="merge-to-pdf", ok=False)

    def test_comic(self):
        self.check_export("comic", ["00-cover-test.png", "01-page-first.png", "02-page-小雪.png"], "storyboard.md")

    def test_slides(self):
        self.check_export("slide-deck", ["01-slide-一.png", "02-slide-二.png", "03-slide-三.png"], "outline.md")

    def test_format(self):
        self.assertIn("Usage", self.cli("format-markdown", "--help"))
        self.cli("format-markdown", "absent.md", ok=False)
        doc = self.base / "示例 1.md"
        doc.write_text('我说"好"。 `&#x41;`\n\n```txt\n&#x0041;\n```\n', encoding="utf8")
        self.cli("format-markdown", doc, "--quotes", "--no-spacing")
        text = doc.read_text(encoding="utf8")
        self.assertIn("“好”", text)
        self.assertIn("`&#x41;`", text)
        self.assertIn("&#x0041;", text)

    def test_gemini(self):
        self.env["GEMINI_WEB_DATA_DIR"] = str(self.base)
        skill = "danger-gemini-web"
        self.assertIn("Usage", self.cli(skill, "--help"))
        for args in (["--login"], ["demo"]):
            self.cli(skill, *args, ok=False)
        sessions = self.base / "sessions"
        sessions.mkdir()
        js = 'import {resolveGeminiWebSessionPath as key} from "./baoyu-danger-gemini-web/scripts/gemini-webapi/utils/paths.ts"; console.log(JSON.stringify([key("方案甲"),key("方案乙")]))'
        a, b = json.loads(subprocess.check_output(["bun", "--no-install", "-e", js], cwd=ROOT, env=self.env))
        self.assertNotEqual(a, b)
        self.assertEqual(Path(a).parent, sessions)

    def test_compress(self):
        src = self.base / "images"
        (src / "nested").mkdir(parents=True)
        for name in ("a.png", "nested/b.png"):
            Image.new("RGB", (20, 20), "green").save(src / name)
        before = {p: p.read_bytes() for p in src.rglob("*.png")}
        dest = self.base / "out"
        args = ("compress-image", src, "-r", "-o", dest, "--json")
        self.assertEqual(len(json.loads(self.cli(*args))["files"]), 2)
        self.assertEqual(before, {p: p.read_bytes() for p in src.rglob("*") if p.is_file()})
        self.assertTrue((dest / "nested/b.webp").is_file())
        self.assertEqual(len(json.loads(self.cli(*args, ok=False))["errors"]), 2)
        (src / "bad.png").write_text("invalid")
        Image.new("RGB", (20, 20), "green").save(src / "a.jpg")
        output = json.loads(self.cli("compress-image", src, "-r", "-o", "new", "--json", ok=False))
        self.assertEqual(len(output["files"]), 1)
        self.assertEqual(len(output["errors"]), 3)
        self.assertFalse((self.base / "new/a.webp").exists())

    def test_build_batch(self):
        docs = self.base / "docs"
        prompts = docs / "prompts"
        prompts.mkdir(parents=True)
        (docs / "outline.md").write_text("## Illustration 1\n**Filename**: 01-abc.png\n")
        (prompts / "01-abc-backup-20260101-123456.md").write_text("old")
        args = ("image-gen", "--outline", "docs/outline.md", "--prompts", "docs/prompts",
                "--output", "docs/tasks.json", "--images-dir", "images")
        self.cli(*args, entry="build-batch", ok=False)
        target = docs / "tasks.json"
        self.assertFalse(target.exists())
        (prompts / "01-abc.md").write_text("active")
        self.cli(*args, entry="build-batch")
        task, = json.loads(target.read_text(encoding="utf8"))["tasks"]
        self.assertNotIn("provider", task)
        self.assertEqual((docs / task["promptFiles"][0]).read_text(), "active")
        self.assertEqual(task["image"], "images/01-abc.png")

    def test_transcript(self):
        cache = self.base / "cache"
        cache.mkdir()
        js = """
        import { registerVideoDir, matchesCaption } from './baoyu-youtube-transcript/scripts/storage.ts';
        const root = process.argv[1];
        const list = ['AAAAAAAAAAA', 'aaaaaaaaaaa'].map(id => registerVideoDir(id,'demo','example',root));
        const meta = {videoId:'AAAAAAAAAAA',language:{code:'en',isGenerated:true}};
        const opts = { languages:['en'], translate:'', excludeGenerated:false, excludeManual:false };
        console.log(JSON.stringify([list, matchesCaption(meta, meta.videoId, opts),
          matchesCaption(meta, 'aaaaaaaaaaa', opts),
          matchesCaption(meta, meta.videoId, {...opts,excludeGenerated:true}),
          matchesCaption(meta, meta.videoId, {...opts,translate:'en'})]));
        """
        dirs, *flags = json.loads(subprocess.check_output(["bun", "--no-install", "-e", js, cache],
                                                         cwd=ROOT, env=self.env))
        self.assertNotEqual(dirs[0].lower(), dirs[1].lower())
        self.assertEqual(flags, [True, False, False, False])
        for directory, letter in zip(map(Path, dirs), "Aa"):
            directory.mkdir(parents=True)
            meta = dict(videoId=letter * 11, title="Title", channel="Channel", description="", publishDate="",
                        url="", duration=2, chapters=[], coverImage="", language=dict(code="en", isGenerated=True))
            (directory / "meta.json").write_text(json.dumps(meta))
            raw = [dict(text=letter * 3 + ".", start=0, duration=1)]
            (directory / "transcript-raw.json").write_text(json.dumps(raw))
        args = ("youtube-transcript", "AAAAAAAAAAA", "--output-dir", cache)
        self.cli(*args, "--format", "srt", "invalid", ok=False)
        d = Path(dirs[0])
        self.assertIn("AAA.", (d / "transcript.srt").read_text())
        self.assertFalse((d / "transcript-sentences.json").exists())
        self.cli(*args)
        self.assertIn("AAA.", (d / "transcript-sentences.json").read_text())

    def test_wechat(self):
        src = self.base / "article.md"
        src.write_text("---\ntitle: Example\ncover_image: cover.png\nsummary: Summary\n---\n\n## Test\n\nHello\n\n![photo](cover.png)\n")
        Image.new("RGB", (16, 16), "blue").save(self.base / "cover.png")
        self.env.update(TELEGRAM_BOT_TOKEN="fixture", TELEGRAM_CHAT_ID="fixture")
        script = (ROOT / "baoyu-post-to-wechat/scripts/wechat-article.ts").read_text(encoding="utf8")
        self.assertNotRegex(script.lower(), r"telegram|capturescreenshot")
        self.assertIn("Local preview only", self.cli("post-to-wechat", "--markdown", src, entry="wechat-article"))
        output = self.cli("post-to-wechat", src, "--dry-run", entry="wechat-api")
        self.assertIn("Example", output)

    def test_svg(self):
        for attr in ["viewBox='0 0 80 45'", 'viewBox="0 0 80 45"', "width='80px' height='45px'",""]:
            (self.base / "a.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" {attr}><rect width="2" height="2"/></svg>')
            self.cli("diagram", "a.svg", ok=bool(attr))
            if attr:
                with Image.open(self.base / "a@2x.png") as image:
                    self.assertEqual(image.size, (160, 90))

    def test_wait_mode(self):
        js = """
        import { parseArgs } from './baoyu-url-to-markdown/scripts/lib/cli.ts';
        const choices = ['', 'none', 'interaction', 'force'].map(value => {
          const opts = parseArgs(['bun', 'cli.ts', 'https://example.com', ...(value ? ['--wait-for', value] : [])]);
          return [opts.waitMode, opts.headless];
        });
        console.log(JSON.stringify(choices));
        """
        result = subprocess.check_output(["bun", "--no-install", "-e", js], cwd=ROOT, env=self.env)
        self.assertEqual(json.loads(result), [["none", True], ["none", True], ["interaction", False], ["force", False]])

    def test_html_backups(self):
        out = self.base / "demo.html"
        out.write_text("original")
        src = self.base / "demo.md"
        Image.new("RGB", (20, 20)).save(self.base / "cover.png")
        history = []
        for i in range(3):
            history.append(out.read_bytes())
            src.write_text(f"# Demo\n\nBody {i}\n\n![photo](cover.png)\n")
            self.cli("markdown-to-html", src)
            self.assertNotIn("MDTOHTMLIMGPH_", out.read_text(encoding="utf8"))
        self.assertCountEqual([p.read_bytes() for p in self.base.glob("demo.html.bak-*")], history)
        self.assertFalse(list(self.base.glob("*.tmp-*")))

    def test_maps(self):
        js = """
        import { restoreFromMap } from './baoyu-electron-extract/scripts/main.ts';
        import { writeFileSync } from 'node:fs';
        import path from 'node:path';
        const root = process.argv[1], out=path.join(root,'out'), file=path.join(root,'demo.map');
        const warnings = [];
        const run = data => {
          writeFileSync(file,JSON.stringify(data));
          return restoreFromMap(file,root,out,warnings);
        };
        const sources=['src/main.ts','src/main.ts','src/main.ts'];
        console.log(JSON.stringify([run({sources}), run({sources,sourcesContent:['A','B','A']}), warnings]));
        """
        result = subprocess.check_output(["bun", "--no-install", "-e", js, self.base], cwd=ROOT, env=self.env)
        missing, count, warnings = json.loads(result)
        self.assertEqual((missing, count, len(warnings)), (0, 2, 2))
        self.assertCountEqual([p.read_text() for p in (self.base / "out").rglob("*.ts")], ["A", "B"])

    def test_translate(self):
        input_file = self.base / "input.md"
        args = ("translate", "chunk", input_file, "--max-words", "20", "--output-dir", "results")
        input_file.write_text("---\ntitle: Test\n---\n\n" + "中" * 100, encoding="utf8")
        first = json.loads(self.cli(*args))
        self.assertEqual(first["words_per_chunk"], [20] * 5)
        input_file.write_text("short")
        second = json.loads(self.cli(*args))
        self.assertNotEqual(first["output_dir"], second["output_dir"])
        out = self.base / second["output_dir"]
        self.assertFalse((out / "frontmatter.md").exists())
        self.assertEqual(second, json.loads((out / "manifest.json").read_text(encoding="utf8")))
        self.assertEqual(second["files"], ["chunk-01.md"])
        input_file.write_text("```\n" + "long " * 30 + "\n```\n")
        self.assertEqual(json.loads(self.cli(*args))["words_per_chunk"], [30])

    def test_gzh(self):
        for text, accepted in [
            ('<section><span leaf="">示例代码 class="title" position:fixed</span></section>', True),
            ('<section><span leaf="">Example</span></section>', True),
            ('<section><span leaf="" class="x">text</span></section>', False),
            ('<section style="display:grid"><span leaf="">Hi</span></section>', False),
            ('<section>English</section>', False), ('<div>中文</div>', False),
        ]:
            (self.base / "demo.html").write_text(text, encoding="utf8")
            self.cli("gzh-design", "demo.html", entry="validate_gzh_html", ok=accepted)
        src = self.base / "demo.docx"
        with ZipFile(src, "w") as archive:
            archive.writestr("word/document.xml", """
             <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
              <w:body><w:tbl><w:tr><w:tc><w:t>A|B</w:t></w:tc><w:tc><w:t>C</w:t></w:tc></w:tr></w:tbl></w:body>
             </w:document>""")
        self.cli("gzh-design", src, entry="extract_docx")
        lines = (self.base / "demo.md").read_text(encoding="utf8").splitlines()
        self.assertIn("|---|---|", lines)
        self.assertIn("| A\\|B | C |", lines)

    def test_weibo(self):
        self.assertIn("Usage", self.cli("post-to-weibo", "--help", entry="weibo-post"))
        doc = self.base / "post.md"
        doc.write_text("---\ntitle: " + "A" * 40 + "\n---\n\nHello\n")
        original = doc.read_bytes()
        self.cli("post-to-weibo", doc, entry="weibo-article", ok=False)
        self.assertEqual(doc.read_bytes(), original)

    def test_guides(self):
        def read(skill, doc="SKILL.md"):
            return (ROOT / skill / doc).read_text(encoding="utf8")
        news = read("aihot")
        for phrase in ["当日零点", "page.nextCursor", "本页取回 N 条", "按 `id` 去重"]:
            self.assertIn(phrase, news)
        cover = "baoyu-cover-image"
        for doc in ["SKILL.md", "references/codex-imagegen.md", "references/workflow/prompt-template.md"]:
            self.assertIn("prompts/cover.md", read(cover, doc))
            self.assertNotIn("prompts/01-cover-", read(cover, doc))
        for doc in ["SKILL.md", "references/workflow/confirm-options.md"]:
            self.assertIn("`default_aspect`, then `16:9`", read(cover, doc))
        xhs = read("baoyu-xhs-images")
        self.assertNotRegex(xhs.lower(), r"without `--ref`")
        self.assertIn("Stop the batch", xhs)
        graphics = "baoyu-infographic"
        info = read(graphics)
        count = len(list((ROOT / graphics / "references/styles").glob("*.md")))
        self.assertIn(f"{count} style definitions", info)
        self.assertIn(f"Style Gallery ({count})", read(graphics, "references/config/preferences-schema.md"))
        self.assertIn("高密度信息大图 before 信息图", info)
        guide = read("baoyu-danger-x-to-markdown")
        self.assertIn("{tweet-id}/{content-slug}.md", read("baoyu-danger-x-to-markdown", "references/config/first-time-setup.md"))
        for term in ["APPDATA", "X_DATA_DIR", "markdownPath", "{tweet-id}/{content-slug}.md"]:
            self.assertIn(term, guide)

    def test_cursor(self):
        import runpy
        select = runpy.run_path(str(ROOT / "baoyu-wechat-summary/scripts/cursor.py"))["select"]
        old = {"last_message_time": "2026-12-31T18:45:10+08:00", "last_message_ids": ["1"]}
        messages = [{"id": n, "timestamp": f"2026-12-31T18:45:{sec}+08:00"}
                    for n, sec in [(1, 10), (2, 10), (3, 50), (3, 50)]]
        same, same_cursor = select(messages[:2], old)
        self.assertEqual([m["id"] for m in same], [2])
        self.assertEqual(same_cursor["last_message_ids"], ["1", "2"])
        selected, new = select(messages, old)
        self.assertEqual([m["id"] for m in selected], [2, 3])
        self.assertEqual(select(messages[:2], new), ([], None))
        _, newer = select([{"id": 4, "timestamp": "2027-01-01T00:00:00+08:00"}], new)
        self.assertEqual(newer["last_message_ids"], ["4"])
        with self.assertRaises(ValueError):
            select(messages, {"last_message_time": "12-31 18:45"})
        with self.assertRaises(ValueError):
            select([{"timestamp": "2027-01-01T00:00:00+08:00"}], new)

    def test_x_entry(self):
        self.assertIn("Usage", self.cli("post-to-x", "--help", entry="x-article"))

if __name__ == "__main__":
    unittest.main()
