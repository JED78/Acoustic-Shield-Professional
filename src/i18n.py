"""Cargador de traducciones (compatible con Translations.xml de OpenV2K)."""

from __future__ import annotations

import xml.etree.ElementTree as ET


def load_translations(path: str) -> dict[str, dict[str, str]]:
    try:
        root = ET.parse(path).getroot()
    except Exception:
        return {}
    out: dict[str, dict[str, str]] = {}
    for lang in root.findall("language"):
        code = lang.get("code")
        if not code:
            continue
        table = {s.get("key"): (s.text or "") for s in lang.findall("string") if s.get("key")}
        out[code] = table
    return out


def tr(translations: dict[str, dict[str, str]], lang: str, key: str) -> str:
    return translations.get(lang, {}).get(key) or translations.get("en", {}).get(key, key)
