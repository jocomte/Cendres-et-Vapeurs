"""Un seul numéro de version partout (#19, CONTRIBUTING.md § 2) : l'API, frontend/package.json et la
dernière version publiée du CHANGELOG. Ce test échoue si l'un des trois est oublié lors d'une publication."""
import json
import re
from pathlib import Path

from app.main import app

ROOT = Path(__file__).resolve().parents[2]
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def changelog_versions() -> list[str]:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    return re.findall(r"^## \[(\d+\.\d+\.\d+)\] — \d{4}-\d{2}-\d{2}$", text, flags=re.M)


def test_versions_are_semver_and_identical():
    front = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))["version"]
    released = changelog_versions()
    assert SEMVER.match(app.version) and SEMVER.match(front)
    assert app.version == front == released[0], (
        f"API {app.version}, package.json {front}, CHANGELOG {released[0]} : mettre les trois au même numéro")


def test_changelog_versions_are_dated_and_in_descending_order():
    released = changelog_versions()
    as_tuples = [tuple(map(int, v.split("."))) for v in released]
    assert as_tuples == sorted(as_tuples, reverse=True) and len(set(as_tuples)) == len(as_tuples)
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    for version in released:  # chaque version a son lien de comparaison en bas du fichier
        assert re.search(rf"^\[{re.escape(version)}\]: https://github\.com/", text, flags=re.M), version
