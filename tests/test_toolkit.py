import argparse
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import manage
import package_release


class PackageChecks(unittest.TestCase):
    def test_structure_and_context(self):
        meta = manage.read_json(ROOT / "plugin.json")
        self.assertEqual(meta["name"], "research-toolkit")
        codex = manage.read_json(ROOT / ".codex-plugin/plugin.json")
        self.assertEqual(codex["version"], meta["version"])
        self.assertEqual(codex["name"], meta["name"])
        self.assertEqual(codex["skills"], "./skills/")
        self.assertRegex(meta["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual({p.name for p in (ROOT / "skills").iterdir()}, set(manage.SKILLS))
        for name in manage.SKILLS:
            path = ROOT / "skills" / name
            entry = (path / "SKILL.md").read_text(encoding="utf-8")
            _, header, body = entry.split("---", 2)
            fields = dict(line.split(": ", 1) for line in header.strip().splitlines())
            self.assertEqual(fields["name"], name)
            desc = json.loads(fields["description"])
            self.assertRegex(desc, "[一-龥]")
            self.assertRegex(desc, "[A-Za-z]")
            self.assertLess(len(desc), 260)
            self.assertLess(len(body), 1600)
            self.assertNotIn("allow_implicit_invocation: false",
                             (path / "agents/openai.yaml").read_text(encoding="utf-8"))
            refs = re.findall(r"\]\((references/[^)]+)\)", body)
            self.assertEqual(set(refs), {p.relative_to(path).as_posix() for p in path.glob("references/*.md")})
            for ref in refs:
                self.assertTrue((path / ref).is_file())

    def test_public_content(self):
        for folder in ["skills", "docs"]:
            for path in (ROOT / folder).rglob("*"):
                if path.is_file():
                    text = path.read_text(encoding="utf-8")
                    self.assertNotRegex(text, r"(?i)[a-z]:[\\/]users[\\/]|[a-z]:[\\/][一-龥]|sk-[a-z0-9_-]{20,}|ghp_[a-zA-Z0-9]{20,}|\b\d{12}\b")

    def test_prompts_are_well_formed(self):
        cases = manage.read_json(ROOT / "tests/cases.json") + manage.read_json(ROOT / "tests/file-cases.json")
        self.assertEqual(len(cases), len({row[0] for row in cases}))
        self.assertTrue(any(not row[2] for row in cases))
        self.assertTrue(any(len(row[2]) > 1 for row in cases))
        names = {name for row in cases for name in row[2]}
        self.assertTrue(set(manage.SKILLS).issubset(names))

    def test_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, plugin = package_release.build(Path(tmp))
            with ZipFile(plugin) as z:
                self.assertIn(".agents/plugins/marketplace.json", z.namelist())
                self.assertEqual(sum(p.endswith("/SKILL.md") for p in z.namelist()), len(manage.SKILLS))
                for path in z.namelist():
                    if path.startswith("plugins/research-toolkit/"):
                        self.assertEqual(z.read(path), (ROOT / path.split("/", 2)[2]).read_bytes())
            with ZipFile(source) as z:
                for name in z.namelist():
                    rel = name.split("/", 1)[1]
                    self.assertEqual(z.read(name), (ROOT / rel).read_bytes())
                    self.assertNotRegex(z.read(name).decode("utf-8"),
                                        r"(?i)[a-z]:[\\/]users[\\/]|[a-z]:[\\/][一-龥]|sk-[a-z0-9_-]{20,}|ghp_[a-zA-Z0-9]{20,}")


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dest = Path(temp.name) / "模拟 用户" / "skills"
        self.source = Path(temp.name) / "repo"
        shutil.copytree(ROOT / "skills", self.source / "skills")
        shutil.copy2(ROOT / "plugin.json", self.source)
        self.item = Path("experiment-design/SKILL.md")

    def action(self, action):
        args = argparse.Namespace(dest=self.dest, source=self.source, action=action, reader=False)
        manage.run(args)

    def test_round_trip(self):
        self.action("install")
        self.action("install")
        entry = self.dest / self.item
        original = entry.read_bytes()
        (self.source / "skills" / self.item).write_bytes(original + b"\nNew text")
        self.action("update")
        self.assertNotEqual(entry.read_bytes(), original)
        self.action("rollback")
        self.assertEqual(entry.read_bytes(), original)
        self.action("uninstall")
        self.assertFalse(entry.exists())
        self.action("rollback")
        self.assertEqual(entry.read_bytes(), original)

    def test_custom_and_unmanaged(self):
        entry = self.dest / self.item
        entry.parent.mkdir(parents=True)
        entry.write_text("mine", encoding="utf-8")
        for action in ["install", "adopt"]:
            with self.assertRaises(ValueError):
                self.action(action)
        self.assertEqual(entry.read_text(encoding="utf-8"), "mine")
        entry.unlink()
        entry.parent.rmdir()
        self.action("install")
        entry.write_text("mine", encoding="utf-8")
        for action in ["update", "rollback", "uninstall"]:
            with self.assertRaises(ValueError):
                self.action(action)
        self.assertEqual(entry.read_text(encoding="utf-8"), "mine")

    def test_partial_update_recovers(self):
        self.action("install")
        original = manage.snapshot(self.dest)
        source = self.source / "skills" / self.item
        source.write_bytes(source.read_bytes() + b"\nNew text")
        rename = Path.rename
        def fail_at_second_install(path, target):
            if target == self.dest / "experiment-design" and path.parent.name.startswith("tmp"):
                raise PermissionError("simulated interruption")
            return rename(path, target)
        with patch.object(Path, "rename", fail_at_second_install):
            with self.assertRaises(PermissionError):
                self.action("update")
        self.assertEqual(manage.snapshot(self.dest), original)
        self.action("update")

    def test_reader_is_separate(self):
        self.action("install")
        reader = self.source / "external"
        reader.mkdir()
        (reader / "SKILL.md").write_text("---\nname: reader-first-writing\ndescription: test\n---", encoding="utf-8")
        args = argparse.Namespace(dest=self.dest, source=reader, action="install", reader=True)
        manage.run(args)
        self.action("uninstall")
        self.assertTrue((self.dest / manage.READER / "SKILL.md").exists())
        args.action = "uninstall"
        manage.run(args)
        self.assertFalse((self.dest / manage.READER).exists())
