"""Dependencies point inwards: interface (HTTP) -> application -> domain -> core.

    interface    app.main, app.api        HTTP: forms, upload reading, status codes
    application  app.services             use cases and report rendering
    domain       analyzers, semantic, insights, blueprint, structure, models, security, ai
    core         app.core                 settings, logging, exceptions, text helpers

See docs/03_ARQUITETURA.md (section "Camadas") and docs/adr/002.
"""
import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[2] / "app"
LAYERS = {
    "interface": {"main", "api"},
    "application": {"services"},
    "domain": {"analyzers", "semantic", "insights", "blueprint", "structure", "models", "security", "ai"},
    "core": {"core"},
}
ALLOWED = {
    "interface": {"interface", "application", "core"},
    "application": {"application", "domain", "core"},
    "domain": {"domain", "core"},
    "core": {"core"},
}
WEB_FRAMEWORKS = {"fastapi", "starlette", "uvicorn"}
# The only domain packages the HTTP layer may use directly: upload sanitizing
# (file name, type and size checks before any analysis) and the AI provider slot.
INTERFACE_DOMAIN_EXCEPTIONS = {"security", "ai"}


def _layer(package: str) -> str:
    return next(name for name, packages in LAYERS.items() if package in packages)


def _modules():
    for path in sorted(APP.rglob("*.py")):
        relative = path.relative_to(APP)
        package = relative.parts[0] if len(relative.parts) > 1 else relative.stem
        if package == "__init__":
            continue
        imports = []
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
            elif isinstance(node, ast.Import):
                imports.extend(alias.name for alias in node.names)
        yield relative.as_posix(), package, imports


def test_every_package_belongs_to_a_layer():
    packages = {package for _, package, _ in _modules()}
    unknown = packages - set().union(*LAYERS.values())
    assert not unknown, f"Pacote sem camada definida em {__file__}: {unknown}"


@pytest.mark.parametrize(("module", "package", "imports"), list(_modules()), ids=lambda value: value
                         if isinstance(value, str) and value.endswith(".py") else "")
def test_imports_respect_layer_direction(module, package, imports):
    layer = _layer(package)
    for name in imports:
        root = name.split(".")[0]
        if root in WEB_FRAMEWORKS:
            assert layer == "interface", f"{module} importa {name}: só a camada de interface conhece HTTP"
        if root == "app" and "." in name:
            target_package = name.split(".")[1]
            target = _layer(target_package)
            if layer == "interface" and target_package in INTERFACE_DOMAIN_EXCEPTIONS:
                continue
            assert target in ALLOWED[layer], f"{module} ({layer}) importa {name} ({target})"
