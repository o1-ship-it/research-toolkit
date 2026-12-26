"""Build a local marketplace and a clean source archive from tracked project paths."""
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from manage import ROOT, SKILLS, read_json, snapshot


def build(dest):
    meta = read_json(ROOT / "plugin.json")
    prefix = "research-toolkit-" + meta["version"]
    dest.mkdir(parents=True, exist_ok=True)
    skills = [ROOT / "plugin.json"]
    for name in SKILLS:
        folder = ROOT / "skills" / name
        members = snapshot(folder)
        if not members or "SKILL.md" not in members:
            raise ValueError(name)
        for rel in members:
            if rel not in {"SKILL.md", "agents/openai.yaml"} and not (
                rel.startswith("references/") and rel.endswith(".md")
            ):
                raise ValueError("Unexpected file in skill: " + rel)
            skills.append(folder / rel)
    market = read_json(ROOT / "examples/marketplace.json")
    entry = market["plugins"][0]
    if entry["name"] != meta["name"] or entry["source"]["path"] != "./plugins/research-toolkit":
        raise ValueError("Marketplace does not match plugin")
    plugin = dest / (prefix + "-marketplace.zip")
    with ZipFile(plugin, "w", compression=ZIP_DEFLATED) as z:
        z.writestr(".agents/plugins/marketplace.json", json.dumps(market, indent=2))
        z.write(ROOT / "LICENSE", "LICENSE")
        z.write(ROOT / ".codex-plugin/plugin.json", "plugins/research-toolkit/.codex-plugin/plugin.json")
        for f in skills:
            z.write(f, "plugins/research-toolkit/" + f.relative_to(ROOT).as_posix())
    source = dest / (prefix + "-source.zip")
    paths = [ROOT / name for name in (
        ".codex-plugin/plugin.json", "README.md", "README.en.md", "CHANGELOG.md", ".gitignore", ".gitattributes",
        ".github/workflows/check.yml", "docs/design.md", "docs/maintenance.md",
        "docs/verification.md", "examples/marketplace.json", "examples/research-session.txt",
        "tests/cases.json", "tests/file-cases.json", "tests/study.md", "tests/paper.tex",
        "tests/test_toolkit.py", "tools/manage.py", "tools/discover.py", "tools/probe.py",
        "tools/start-research.ps1", "tools/package_release.py",
    )]
    if (ROOT / "LICENSE").is_file():
        paths.append(ROOT / "LICENSE")
    with ZipFile(source, "w", compression=ZIP_DEFLATED) as z:
        for f in paths + skills:
            if f.is_symlink():
                raise ValueError("Unexpected symlink: " + str(f))
            z.write(f, prefix + "/" + f.relative_to(ROOT).as_posix())
    for path in (source, plugin):
        with ZipFile(path) as z:
            if z.testzip() is not None:
                raise ValueError("Corrupt archive")
    return source, plugin


if __name__ == "__main__":
    for archive in build(ROOT / "dist"):
        print(archive)
