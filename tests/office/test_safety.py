"""Offline checks. Never invoke network, git, tmux or destructive operations."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[2]


def module(path):
    script = ROOT / path
    spec = importlib.util.spec_from_file_location(script.stem, script)
    mod = importlib.util.module_from_spec(spec)
    with patch.object(sys, "argv", [str(script)]):
        spec.loader.exec_module(mod)
    return mod


class OfficeSafety(unittest.TestCase):
    def test_swarm(self):
        scripts = "huashu-agent-swarm/scripts/"
        swarm = module(scripts + "swarm.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "app"
            (root / ".git").mkdir(parents=True)
            other = Path(tmp) / "app-agent-1"
            other.mkdir()
            record = dict(root=str(root), session="swarm-" + "a"*16, count=1, base="dev")
            _, tree, branch = next(swarm.trees(record))
            tree.mkdir()
            (tree / ".git").touch()
            for dirty, merged, ok in [("UU x", False, False), ("?? x", True, False),
                                      ("", False, False), ("", True, True)]:
                def fake(*args, cwd):
                    self.assertEqual(cwd, tree)
                    if args[1] == "merge-base" and not merged:
                        raise subprocess.CalledProcessError(1, args)
                    return {"status": dirty, "branch": branch,
                            "rev-parse": str(root / ".git"), "merge-base": ""}[args[1]]
                with patch.object(swarm, "run", fake):
                    self.assertEqual(not swarm.inspect_trees(root, record), ok)
                self.assertTrue(other.is_dir() and tree.is_dir())
        with patch.dict(sys.modules, {"swarm": swarm}):
            dash = module(scripts + "dashboard.py")
        req = Mock(headers={"Host": "127.0.0.1:8420"}, path="/api/status")
        dash.DashboardHandler.do_GET(req)
        req.send_response.assert_called_with(401)
        self.assertFalse(hasattr(dash.DashboardHandler, "do_POST"))
        for file in (ROOT / scripts).glob("*.sh"):
            self.assertNotRegex(file.read_text(encoding="utf8"), r"git push|rm -rf|skip-permissions|git add -A")

    def test_upload(self):
        uploader = module("huashu-image-upload/scripts/upload.py")
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"IMGBB_API_KEY": ""}), \
                patch.object(uploader, "post") as post:
            path = Path(tmp) / "test.png"
            path.write_bytes(b"\x89PNG\r\n\x1a\n")
            self.assertEqual(uploader.upload(path, True)["status"], "pending")
            uploader.os.environ["IMGBB_API_KEY"] = "fake"
            self.assertEqual(uploader.upload(path)["status"], "pending")
            post.assert_not_called()
            post.return_value = {"success": True, "data": {"url": "http://bad.example/x"}}
            with self.assertRaises(ValueError):
                uploader.upload(path, True)
            post.return_value["data"]["url"] = "https://i.ibb.co/example/x.png"
            self.assertEqual(uploader.upload(path, True)["status"], "uploaded")

    def test_materials(self):
        lib = module("huashu-material-search/scripts/search.py")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "资料.csv"
            with self.assertRaises(FileNotFoundError):
                lib.search(path, "A", ["a"])
            for data in ["作者,日期\n", "作者,日期,内容\nA,2025-02-29,abc"]:
                path.write_text(data, encoding="utf8")
                with self.assertRaises(ValueError):
                    lib.search(path, "A", ["a"])
            path.write_text('作者,日期,内容\nB,2024-02-29,abc\nA,2024-02-29,"ABC\nD"', encoding="utf8")
            rows = lib.search(path, "A", ["a"])
            self.assertEqual([r["lines"] for r in rows], [[3, 4]])
            self.assertFalse(lib.search(path, "C", ["a"]))

    def test_updates(self):
        scripts = "huashu-skill-updater/scripts/"
        updater = module(scripts + "check_updates.py")
        available = {p.name for p in ROOT.glob("huashu-*") if (p / "SKILL.md").is_file()}
        with patch.object(updater, "remote_head", side_effect=AssertionError):
            self.assertEqual(available, {x[0] for x in updater.inventory(ROOT, offline=True)
                                         if x[0].startswith("huashu-")})
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "huashu-test"
            (source / ".git").mkdir(parents=True)
            (source / "SKILL.md").write_text("test", encoding="utf8")
            with patch.object(updater, "git_source", return_value=("owner/repo", "a"*40)), \
                    patch.object(updater, "remote_head", return_value=None) as head:
                self.assertEqual(updater.inspect(source, True)[0], "unknown")
                self.assertFalse((source / ".last-update-check").exists())
                head.return_value = "a"*40
                self.assertEqual(updater.inspect(source, True)[0], "ok")
                self.assertTrue((source / ".last-update-check").exists())
                root = Path(tmp) / "install"
                root.mkdir()
                with patch.dict(sys.modules, {"check_updates": updater}):
                    installer = module(scripts + "install_copy.py")
                with patch.object(installer, "run", side_effect=["huashu-test/", "", "SKILL.md\0"]):
                    installer.install(source, root, True)
                head.return_value = "b"*40
                self.assertEqual(updater.inspect(root / source.name)[0], "different")

    def test_router(self):
        import re
        entry = ROOT / "khazix-skills/SKILL.md"
        paths = re.findall(r"\]\((\.\./[-a-z]+/SKILL.md)\)", entry.read_text(encoding="utf8"))
        self.assertEqual(len(set(paths)), 5)
        for path in paths:
            self.assertTrue((entry.parent / path).is_file(), path)

    def test_release_contract(self):
        text = (ROOT / "release-skills/SKILL.md").read_text(encoding="utf8")
        for guard in ("Push only", "Notes only", "Version only", "Dry runs stop here",
                      "unrelated staged files", "No hooks", "No version change"):
            self.assertIn(guard, text)
        for forbidden in ("git push origin main", "git add CHANGELOG*", "STILL follow all"):
            self.assertNotIn(forbidden, text)

    def test_storage(self):
        storage = module("storage-analyzer/scripts/server.py")
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            cache = home / ".cache"
            cache.mkdir()
            path = cache / "test"
            path.write_text("abc", encoding="utf8")
            protected = [home, Path(home.anchor), home / "Applications", cache]
            data = {"green": [{"trash_paths": [str(p) for p in [path, *protected]]}]}
            with patch.object(Path, "rename") as move:
                self.assertEqual(list(storage.plan(data, [path], home)), [path])
                for bad in [*protected, path, home / "unknown"]:
                    with self.assertRaises((ValueError, OSError)):
                        storage.plan(data, [path, bad], home)
                data["red"] = [{"path": str(cache)}]
                with self.assertRaises(ValueError):
                    storage.plan(data, [path], home)
                move.assert_not_called()
            report = module("storage-analyzer/scripts/build_report.py")
            src, dst = home / "data.json", home / "read.html"
            src.write_text(json.dumps({"system": {"user": "</script><script>unsafe"}}), encoding="utf8")
            with patch.object(sys, "argv", ["build", str(src), str(dst)]):
                report.main()
            html = dst.read_text(encoding="utf8")
            for blocked in ("</script><script>unsafe", "doDelete", "doBatch", "/action"):
                self.assertNotIn(blocked, html)

    def test_message_dates(self):
        from datetime import date
        filt = module("ljg-blind/Tools/filter_messages.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "2025/01/01"
            root.mkdir(parents=True)
            def event(day):
                return json.dumps(dict(type="response_item", timestamp=f"2025-01-{day}T12:00:00",
                                       payload=dict(role="user", type="message", content=[
                                           dict(type="input_text", text="sample")])))
            (root / "thread.jsonl").write_text(event("01") + "\nBAD\n" + event("07"), encoding="utf8")
            meta = json.dumps(dict(type="session_meta", payload=dict(source=dict(subagent=True))))
            (root / "child.jsonl").write_text(meta + "\n" + event("07"), encoding="utf8")
            result = filt.filter_messages([Path(tmp), root / "thread.jsonl"], date(2025, 1, 7))
            self.assertEqual(result["coverage"], dict(files=2, unreadable=0, malformed=1, subagents=1, messages=1))
            self.assertNotIn("messages", result)
            self.assertEqual(len(filt.filter_messages([Path(tmp)], date(2025, 1, 7), True)["messages"]), 1)
