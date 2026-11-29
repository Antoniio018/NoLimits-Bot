import argparse
import ast
import tomllib
from pathlib import Path

START = "<!-- STATUS:START -->\n"
END = "<!-- STATUS:END -->"
STATUS_LABEL = {
    "done": "[x] Hecho",
    "partial": "[~] Parcial",
    "pending": "[ ] Pendiente",
}
AREA_ORDER = [
    "Aplicación",
    "Handlers",
    "Servicios",
    "Modelos",
    "Utils",
    "Tests",
    "Infraestructura",
    "Documentación",
]
EXPLICIT_FILES = [
    ".dockerignore",
    ".env.example",
    ".gitattributes",
    ".github/workflows/docker.yml",
    ".github/workflows/docs-status.yml",
    ".gitignore",
    "Dockerfile",
    "README.md",
    "docker-compose.nas.yml",
    "docker-compose.yml",
    "docker-entrypoint.sh",
    "pyproject.toml",
    "requirements.txt",
    "scripts/status_manifest.toml",
]


def read_manifest(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def discover_python_symbols(path: Path) -> dict[str, str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    symbols: dict[str, str] = {}

    def visit(nodes, prefix: str = "") -> None:
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                symbols[f"{prefix}{node.name}"] = "función"
            elif isinstance(node, ast.ClassDef):
                name = f"{prefix}{node.name}"
                symbols[name] = "clase"
                visit(node.body, f"{name}.")

    visit(tree.body)
    return symbols


def discover_files(root: Path) -> dict[str, dict[str, str]]:
    paths = [root / "main.py"]
    for folder in ("src", "tests", "scripts"):
        paths.extend(sorted((root / folder).rglob("*.py")))
    paths.extend(root / name for name in EXPLICIT_FILES if (root / name).exists())
    discovered: dict[str, dict[str, str]] = {}
    for path in sorted(set(paths), key=lambda item: item.relative_to(root).as_posix()):
        relative = path.relative_to(root).as_posix()
        discovered[relative] = (
            discover_python_symbols(path) if path.suffix == ".py" else {}
        )
    return discovered


def validate_manifest(root: Path, manifest: dict) -> list[str]:
    discovered = discover_files(root)
    files = manifest.get("files", {})
    errors: list[str] = []

    for relative in discovered:
        if relative not in files:
            errors.append(f"Falta entrada en el manifest para {relative}")

    for relative in files:
        if relative not in discovered:
            errors.append(f"Entrada obsoleta en el manifest: {relative}")

    for relative, symbols in discovered.items():
        entry = files.get(relative)
        if entry is None:
            continue
        status = entry.get("status")
        if status not in STATUS_LABEL:
            errors.append(f"Estado inválido en {relative}: {status!r}")
        if not entry.get("role"):
            errors.append(f"Falta rol en {relative}")
        if entry.get("area") not in AREA_ORDER:
            errors.append(f"Área inválida en {relative}: {entry.get('area')!r}")
        if relative.startswith("tests/"):
            continue
        declared = entry.get("symbols", {})
        for symbol in symbols:
            if symbol not in declared:
                errors.append(f"Falta estado para {relative}::{symbol}")
        for symbol in declared:
            if symbol not in symbols:
                errors.append(f"Símbolo obsoleto en el manifest: {relative}::{symbol}")
        for symbol, data in declared.items():
            symbol_status = data.get("status")
            if symbol_status not in STATUS_LABEL:
                errors.append(
                    f"Estado inválido en {relative}::{symbol}: {symbol_status!r}"
                )
            if symbol_status != "done" and not data.get("note"):
                errors.append(f"Falta nota pendiente en {relative}::{symbol}")

    return errors


def build_report(root: Path, manifest: dict) -> str:
    discovered = discover_files(root)
    files = manifest.get("files", {})
    meta = manifest.get("meta", {})
    stats = {
        area: {"files": 0, "done": 0, "partial": 0, "pending": 0}
        for area in AREA_ORDER
    }
    details: dict[str, list[str]] = {area: [] for area in AREA_ORDER}
    pending: list[str] = []

    for item in meta.get("global_pending", []):
        pending.append(f"- Global — {item}")

    for relative, symbols in discovered.items():
        entry = files[relative]
        area = entry.get("area", "Infraestructura")
        file_status = entry.get("status", "done")
        role = entry.get("role", "")
        file_pending = entry.get("pending", [])
        symbol_rows: list[tuple[str, str, str, str]] = []

        for symbol, kind in symbols.items():
            if relative.startswith("tests/"):
                status = "done"
                note = f"Cubre {symbol.removeprefix('test_').replace('_', ' ')}."
            else:
                data = entry.get("symbols", {}).get(symbol, {})
                status = data.get("status", "done")
                note = data.get("note", "Implementado.")
            rendered = f"`{symbol}`" if kind == "clase" else f"`{symbol}()`"
            symbol_rows.append((rendered, status, note, kind))
            stats[area]["done" if status == "done" else "partial" if status == "partial" else "pending"] += 1
            if status != "done":
                pending.append(f"- `{relative}::{symbol}` — {note}")

        stats[area]["files"] += 1
        pending_count = sum(1 for _, status, _, _ in symbol_rows if status != "done")
        pending_count += len(file_pending)
        for item in file_pending:
            pending.append(f"- `{relative}` — {item}")
        if file_status != "done":
            pending.append(f"- `{relative}` — estado {STATUS_LABEL[file_status]}")

        file_label = STATUS_LABEL[file_status]
        map_row = (
            f"| `{relative}` | {area} | {role} | {len(symbols)} | "
            f"{file_label} | {pending_count} |"
        )
        details[area].append(f"#### `{relative}`")
        details[area].append("")
        details[area].append(f"Rol: {role}")
        details[area].append("")
        details[area].append(f"Estado: {file_label}")
        details[area].append("")
        if symbol_rows:
            for rendered, status, note, _ in symbol_rows:
                details[area].append(f"- {STATUS_LABEL[status]} {rendered} — {note}")
        else:
            details[area].append("- Sin símbolos Python.")
        details[area].append("")
        stats[area].setdefault("rows", []).append(map_row)

    lines = [
        "## Estado actual del bot",
        "",
        "> Bloque generado desde el código y `scripts/status_manifest.toml`. "
        "No editar manualmente.",
        "",
        "### Resumen por área",
        "",
        "| Área | Archivos | Hechos | Parciales | Pendientes |",
        "|---|---:|---:|---:|---:|",
    ]
    for area in AREA_ORDER:
        data = stats[area]
        if data["files"]:
            lines.append(
                f"| {area} | {data['files']} | {data['done']} | "
                f"{data['partial']} | {data['pending']} |"
            )
    lines.extend(["", "### Hitos completados", ""])
    lines.extend(f"- {item}" for item in meta.get("highlights", []))
    lines.extend(
        [
            "",
            "### Mapa por archivo",
            "",
            "| Archivo | Área | Rol | Símbolos | Estado | Pendientes |",
            "|---|---|---|---:|---|---:|",
        ]
    )
    for area in AREA_ORDER:
        lines.extend(stats[area].get("rows", []))
    lines.extend(["", "### Detalle por archivo y función", ""])
    for area in AREA_ORDER:
        if not details[area]:
            continue
        lines.extend([f"### {area}", ""])
        lines.extend(details[area])
    lines.extend(["", "### Pendientes agregados", ""])
    lines.extend(pending if pending else ["- Ninguno."])
    return "\n".join(lines) + "\n"


def extract_block(readme: str) -> str:
    if START not in readme or END not in readme:
        raise ValueError("README.md no contiene los marcadores de estado")
    start = readme.index(START) + len(START)
    end = readme.index(END, start)
    return readme[start:end]


def replace_block(readme: str, generated: str) -> str:
    if START not in readme or END not in readme:
        raise ValueError("README.md no contiene los marcadores de estado")
    start = readme.index(START) + len(START)
    end = readme.index(END, start)
    return readme[:start] + generated + readme[end:]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    root = Path(__file__).resolve().parents[1]
    manifest = read_manifest(root / "scripts" / "status_manifest.toml")
    errors = validate_manifest(root, manifest)
    if errors:
        for error in errors:
            print(error)
        return 1

    generated = build_report(root, manifest)
    readme_path = root / "README.md"
    current = readme_path.read_text(encoding="utf-8")

    if args.write:
        readme_path.write_text(replace_block(current, generated), encoding="utf-8")
        print("README.md actualizado")
        return 0

    if extract_block(current) != generated:
        print("El bloque de estado no está actualizado. Ejecuta --write.")
        return 1

    print("Estado del README actualizado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
