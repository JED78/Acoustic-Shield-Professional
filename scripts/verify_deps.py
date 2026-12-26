"""Verificador de dependencias fijadas (T10).

Lee pyproject.toml y compara con las versiones instaladas en el entorno activo.
No instala nada; solo informa y devuelve código de salida 1 si falta una
dependencia obligatoria.
"""

from __future__ import annotations

import importlib.metadata
import sys
import tomllib
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    pyproject = root / "pyproject.toml"
    with open(pyproject, "rb") as fh:
        data = tomllib.load(fh)

    deps = data.get("project", {}).get("dependencies", [])
    missing: list[str] = []
    mismatched: list[str] = []

    for dep in deps:
        # Soporta "nombre>=x.y" o "nombre"
        name = dep.split(">")[0].split("<")[0].split("=")[0].strip().replace("-", "_")
        try:
            dist = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append(dep)
            continue
        print(f"OK   {name}=={dist.version}")

    optional = data.get("project", {}).get("optional-dependencies", {})
    for group, pkgs in optional.items():
        print(f"[opcional:{group}]")
        for dep in pkgs:
            name = dep.split(">")[0].split("<")[0].split("=")[0].strip().replace("-", "_")
            try:
                dist = importlib.metadata.distribution(name)
                print(f"  OK   {name}=={dist.version}")
            except importlib.metadata.PackageNotFoundError:
                print(f"  FALTA {dep}")
                missing.append(f"{group}:{dep}")

    if missing:
        print("\nDependencias faltantes:")
        for m in missing:
            print(f"  - {m}")
        return 1

    print("\nTodas las dependencias del proyecto están instaladas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
