from pathlib import Path

from scripts import generate_readme_status as status

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "scripts" / "status_manifest.toml"
README = ROOT / "README.md"


def test_readme_status_markers() -> None:
    readme = README.read_text(encoding="utf-8")
    assert status.START in readme
    assert status.END in readme


def test_manifest_covers_all_files_and_symbols() -> None:
    manifest = status.read_manifest(MANIFEST)
    assert status.validate_manifest(ROOT, manifest) == []


def test_readme_status_block_is_current() -> None:
    manifest = status.read_manifest(MANIFEST)
    readme = README.read_text(encoding="utf-8")
    assert status.extract_block(readme) == status.build_report(ROOT, manifest)
