#!/usr/bin/env python3
"""Build the unified Scientific Knowledge Base PDFs (English and Spanish).

Reads the Markdown sources under ``docs/scientific-knowledge-base/en`` (with an
English translation override for the one source note that was still in Spanish)
and the full Spanish translations under ``pdf_build/es``. Produces two matching,
professionally typeset PDFs in ``docs/scientific-knowledge-base/pdf``.

Requirements: Python 3.10+, ``reportlab``, ``markdown-it-py`` and the Segoe UI,
Georgia and Consolas fonts included with Windows.
"""

from __future__ import annotations

import html
import os
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

from markdown_it import MarkdownIt
from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

BUILD_DIR = Path(__file__).resolve().parent
KNOWLEDGE_ROOT = BUILD_DIR.parent
EN_SOURCE_DIR = KNOWLEDGE_ROOT / "en"
EN_OVERRIDE_DIR = BUILD_DIR / "en"
ES_SOURCE_DIR = BUILD_DIR / "es"
OUTPUT_DIR = KNOWLEDGE_ROOT / "pdf"

OUTPUT_NAMES = {
    "en": "Scientific_Knowledge_Base_EN.pdf",
    "es": "Base_de_Conocimiento_Cientifico_ES.pdf",
}

# Curated reading order of the nine documents.
ORDER: list[tuple[str, str]] = [
    ("V2K_RESEARCH", "V2K_RESEARCH.md"),
    ("RNM_RESEARCH", "RNM_RESEARCH.md"),
    ("FREY_EFFECT", "FREY_EFFECT.md"),
    ("AUDIO_TECHNOLOGY", "AUDIO_TECHNOLOGY.md"),
    ("TINNITUS_AND_SOUND_THERAPY", "TINNITUS_AND_SOUND_THERAPY.md"),
    ("HEARING_SAFETY", "HEARING_SAFETY.md"),
    ("TECHNICAL_IMPLEMENTATION", "TECHNICAL_IMPLEMENTATION.md"),
    ("SIGNAL_MODULATION", "signal-modulation-miscellaneous.md"),
    ("REFERENCES", "REFERENCES.md"),
]

# ---------------------------------------------------------------------------
# Palette and geometry
# ---------------------------------------------------------------------------

NAVY = "#0B2540"
NAVY_DARK = "#071A2E"
TEAL = "#0E9384"
TEAL_DARK = "#0A6B61"
TEAL_BRIGHT = "#2DD4BF"
PALE_TEAL = "#EDF8F6"
INK = "#172B3A"
MUTED = "#5B6B7B"
LINE = "#DCE5ED"
PALE = "#F6F9FC"
AMBER = "#E8A23A"
WHITE = "#FFFFFF"

PAGE_W, PAGE_H = A4
MARGIN_X = 48.0
CONTENT_W = PAGE_W - 2 * MARGIN_X
BOTTOM_MARGIN = 58.0
TOP_MARGIN = 58.0
COVER_X = 54.0

# ---------------------------------------------------------------------------
# Fonts and styles
# ---------------------------------------------------------------------------

FONT_FILES = {
    "SegoeUI": "segoeui.ttf",
    "SegoeUI-Bold": "segoeuib.ttf",
    "SegoeUI-Italic": "segoeuii.ttf",
    "SegoeUI-BoldItalic": "segoeuiz.ttf",
    "SegoeUI-Semi": "seguisb.ttf",
    "SegoeUI-Light": "segoeuil.ttf",
    "Georgia": "georgia.ttf",
    "Georgia-Bold": "georgiab.ttf",
    "Georgia-Italic": "georgiai.ttf",
    "Georgia-BoldItalic": "georgiaz.ttf",
    "Consolas": "consola.ttf",
    "Consolas-Bold": "consolab.ttf",
}


def register_fonts() -> None:
    font_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    missing = [fn for fn in FONT_FILES.values() if not (font_dir / fn).exists()]
    if missing:
        raise FileNotFoundError(
            "Required Windows fonts are missing: " + ", ".join(missing)
        )
    for name, filename in FONT_FILES.items():
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(font_dir / filename)))
    pdfmetrics.registerFontFamily(
        "SegoeUI",
        normal="SegoeUI",
        bold="SegoeUI-Bold",
        italic="SegoeUI-Italic",
        boldItalic="SegoeUI-BoldItalic",
    )
    pdfmetrics.registerFontFamily(
        "Georgia",
        normal="Georgia",
        bold="Georgia-Bold",
        italic="Georgia-Italic",
        boldItalic="Georgia-BoldItalic",
    )
    pdfmetrics.registerFontFamily(
        "Consolas",
        normal="Consolas",
        bold="Consolas-Bold",
        italic="Consolas",
        boldItalic="Consolas-Bold",
    )


class Styles:
    def __init__(self) -> None:
        self.body = ParagraphStyle(
            "Body",
            fontName="SegoeUI",
            fontSize=9.7,
            leading=14.6,
            textColor=HexColor(INK),
            spaceAfter=5.8,
            alignment=TA_LEFT,
            splitLongWords=1,
        )
        self.h2 = ParagraphStyle(
            "H2",
            fontName="SegoeUI-Semi",
            fontSize=12.4,
            leading=16.2,
            textColor=HexColor(NAVY),
            spaceBefore=10.5,
            spaceAfter=4.2,
            keepWithNext=1,
        )
        self.h3 = ParagraphStyle(
            "H3",
            fontName="SegoeUI-Semi",
            fontSize=11.0,
            leading=14.6,
            textColor=HexColor(NAVY),
            spaceBefore=8.0,
            spaceAfter=3.4,
            keepWithNext=1,
        )
        self.bullet = ParagraphStyle(
            "Bullet",
            parent=self.body,
            leftIndent=14.5,
            bulletIndent=1.5,
            bulletFontName="SegoeUI-Bold",
            bulletFontSize=8.6,
            bulletColor=HexColor(TEAL),
            spaceAfter=3.3,
        )
        self.ordered = ParagraphStyle(
            "Ordered",
            parent=self.body,
            leftIndent=21.0,
            bulletIndent=1.5,
            bulletFontName="SegoeUI-Semi",
            bulletFontSize=9.0,
            bulletColor=HexColor(TEAL_DARK),
            spaceAfter=4.0,
        )
        self.status = ParagraphStyle(
            "Status",
            fontName="SegoeUI",
            fontSize=9.05,
            leading=13.1,
            textColor=HexColor(INK),
            spaceAfter=0,
        )
        self.quote = ParagraphStyle(
            "Quote",
            fontName="SegoeUI-Italic",
            fontSize=9.2,
            leading=13.6,
            textColor=HexColor("#24455A"),
            spaceAfter=0,
        )
        self.table_head = ParagraphStyle(
            "TableHead",
            fontName="SegoeUI-Semi",
            fontSize=8.55,
            leading=11.6,
            textColor=HexColor(WHITE),
            spaceAfter=0,
            splitLongWords=1,
        )
        self.table_body = ParagraphStyle(
            "TableBody",
            fontName="SegoeUI",
            fontSize=8.55,
            leading=12.2,
            textColor=HexColor(INK),
            spaceAfter=0,
            splitLongWords=1,
        )
        self.toc_row = ParagraphStyle(
            "TocRow",
            fontName="SegoeUI",
            fontSize=10.0,
            leading=13.0,
            textColor=HexColor(INK),
            spaceAfter=0,
            splitLongWords=1,
        )
        self.toc_num = ParagraphStyle(
            "TocNum",
            fontName="Georgia-Bold",
            fontSize=15.5,
            leading=18.0,
            textColor=HexColor(TEAL),
            alignment=TA_CENTER,
            spaceAfter=0,
        )
        self.toc_page = ParagraphStyle(
            "TocPage",
            fontName="SegoeUI-Bold",
            fontSize=11.3,
            leading=14.0,
            textColor=HexColor(TEAL_DARK),
            alignment=TA_RIGHT,
            spaceAfter=0,
        )
        self.toc_intro = ParagraphStyle(
            "TocIntro",
            fontName="SegoeUI",
            fontSize=9.5,
            leading=14.1,
            textColor=HexColor("#42586A"),
            spaceAfter=0,
        )
        self.about = ParagraphStyle(
            "About",
            fontName="SegoeUI",
            fontSize=8.55,
            leading=12.3,
            textColor=HexColor(INK),
            spaceAfter=0,
        )


STYLES: Styles


# ---------------------------------------------------------------------------
# Language strings
# ---------------------------------------------------------------------------

T: dict[str, dict] = {
    "en": {
        "doc_title": "Scientific Knowledge Base — Sound, Perception and Hearing Safety",
        "doc_subject": "Unified reference: V2K and RNM scope boundaries, Frey effect, audio technology, tinnitus, hearing safety, technical implementation and references.",
        "doc_keywords": "scientific knowledge base, acoustics, sound masking, hearing safety, tinnitus, Frey effect, V2K, RNM, audio technology",
        "cover_kicker": "SCIENTIFIC KNOWLEDGE BASE",
        "cover_top_right": "UNIFIED EDITION · 2026",
        "cover_title_lines": ["Scientific", "Knowledge Base"],
        "cover_subtitle": "Sound, perception and hearing safety",
        "cover_deck": "A unified reference across acoustics, auditory phenomena, hearing health and responsible engineering.",
        "cover_pillars": [
            ("01", "Acoustics & audio", "Generation, formats and acoustic masking"),
            ("02", "Hearing & comfort", "Safety guidance, tinnitus notes and limits"),
            ("03", "Scope & evidence", "Clear boundaries around V2K, RNM and Frey"),
        ],
        "cover_disclaimer_label": "SCOPE & DISCLAIMER",
        "cover_disclaimer": (
            "Informational and educational material — not medical advice. This "
            "compilation does not describe or endorse V2K detection, blocking or "
            "counter-frequency features, attacker identification, or neural "
            "interception. Experimental and unverified claims are labelled as such."
        ),
        "cover_footer_left": "9 documents · Unified edition",
        "cover_footer_right": "English edition",
        "header_left": "SCIENTIFIC KNOWLEDGE BASE",
        "footer_left": "AcousticShield · Scientific Knowledge Base",
        "page_fmt": "Page {page} of {total}",
        "toc_kicker": "SCIENTIFIC KNOWLEDGE BASE  ·  UNIFIED EDITION",
        "toc_title": "Contents",
        "toc_intro": (
            "Nine complementary references arranged as one reading path — from "
            "scope boundaries and auditory phenomena to audio engineering, hearing "
            "safety and implementation guidance. Each document keeps its original "
            "status label and evidence caveats."
        ),
        "about_label": "ABOUT THIS COMPILATION",
        "about_title": "One volume, nine perspectives",
        "about_body": (
            "The compilation preserves the scope of every source document: "
            "definitions and claims are separated from established methods, safety "
            "notes are not medical advice, and engineering recommendations "
            "deliberately exclude V2K detection, blocking or counter-frequency "
            "features, attacker identification and neural interception. Select any "
            "title in the contents to jump to its section; the PDF bookmarks mirror "
            "the same structure."
        ),
    },
    "es": {
        "doc_title": "Base de conocimiento científico — Sonido, percepción y seguridad auditiva",
        "doc_subject": "Referencia unificada: límites de alcance de V2K y RNM, efecto Frey, tecnología de audio, tinnitus, seguridad auditiva, implementación técnica y referencias.",
        "doc_keywords": "base de conocimiento científico, acústica, enmascaramiento sonoro, seguridad auditiva, tinnitus, efecto Frey, V2K, RNM, tecnología de audio",
        "cover_kicker": "BASE DE CONOCIMIENTO CIENTÍFICO",
        "cover_top_right": "EDICIÓN UNIFICADA · 2026",
        "cover_title_lines": ["Base de", "conocimiento", "científico"],
        "cover_subtitle": "Sonido, percepción y seguridad auditiva",
        "cover_deck": "Una referencia unificada sobre acústica, fenómenos auditivos, salud auditiva e ingeniería responsable.",
        "cover_pillars": [
            ("01", "Acústica y audio", "Generación, formatos y enmascaramiento acústico"),
            ("02", "Audición y confort", "Guía de seguridad, notas sobre tinnitus y límites"),
            ("03", "Alcance y evidencia", "Límites claros sobre V2K, RNM y Frey"),
        ],
        "cover_disclaimer_label": "ALCANCE Y AVISO",
        "cover_disclaimer": (
            "Material informativo y educativo; no es consejo médico. Esta "
            "recopilación no describe ni respalda funciones de detección, bloqueo "
            "o frecuencias contra V2K, identificación de atacantes ni interceptación "
            "neural. Las afirmaciones experimentales o no verificadas se etiquetan "
            "como tales."
        ),
        "cover_footer_left": "9 documentos · Edición unificada",
        "cover_footer_right": "Edición en español",
        "header_left": "BASE DE CONOCIMIENTO CIENTÍFICO",
        "footer_left": "AcousticShield · Base de conocimiento científico",
        "page_fmt": "Página {page} de {total}",
        "toc_kicker": "BASE DE CONOCIMIENTO CIENTÍFICO  ·  EDICIÓN UNIFICADA",
        "toc_title": "Contenido",
        "toc_intro": (
            "Nueve referencias complementarias ordenadas como un único recorrido de "
            "lectura: de los límites del alcance y los fenómenos auditivos a la "
            "ingeniería de audio, la seguridad auditiva y la implementación. Cada "
            "documento conserva su etiqueta de estado y sus advertencias sobre la "
            "evidencia."
        ),
        "about_label": "SOBRE ESTA RECOPILACIÓN",
        "about_title": "Un volumen, nueve perspectivas",
        "about_body": (
            "La recopilación respeta el alcance de cada documento fuente: las "
            "definiciones y afirmaciones se separan de los métodos establecidos, "
            "las notas de seguridad no sustituyen el consejo médico y las "
            "recomendaciones de ingeniería excluyen deliberadamente la detección, "
            "el bloqueo o las frecuencias contra V2K, la identificación de atacantes "
            "y la interceptación neural. Selecciona cualquier título del contenido "
            "para ir a su sección; los marcadores del PDF siguen la misma estructura."
        ),
    },
}


DOC_META: dict[str, dict[str, dict[str, str]]] = {
    "V2K_RESEARCH": {
        "en": {
            "short": "Voice-to-Skull (V2K)",
            "category": "Scope boundary",
            "desc": "Definitions, public claims and the limits of evidence for alleged voice-to-skull transmission.",
        },
        "es": {
            "short": "Voice-to-Skull (V2K)",
            "category": "Límites del alcance",
            "desc": "Definiciones, afirmaciones públicas y límites de la evidencia sobre la supuesta transmisión voice-to-skull.",
        },
    },
    "RNM_RESEARCH": {
        "en": {
            "short": "Remote Neural Monitoring (RNM)",
            "category": "Scope boundary",
            "desc": "Claims about remote neural reading, contrasted with established clinical and research methods.",
        },
        "es": {
            "short": "Remote Neural Monitoring (RNM)",
            "category": "Límites del alcance",
            "desc": "Afirmaciones sobre lectura neural remota frente a los métodos clínicos y de investigación establecidos.",
        },
    },
    "FREY_EFFECT": {
        "en": {
            "short": "Frey Effect",
            "category": "Physics & perception",
            "desc": "Microwave auditory effect: history, thermoelastic theory, evidence and practical limits.",
        },
        "es": {
            "short": "Efecto Frey",
            "category": "Física y percepción",
            "desc": "Efecto auditivo de microondas: historia, teoría termoelástica, evidencia y límites prácticos.",
        },
    },
    "AUDIO_TECHNOLOGY": {
        "en": {
            "short": "Audio Technology",
            "category": "Audio engineering",
            "desc": "Noise colours, nature sounds, formats, acoustic masking and comfort-oriented sound enrichment.",
        },
        "es": {
            "short": "Tecnología de audio",
            "category": "Ingeniería de audio",
            "desc": "Tipos de ruido, sonidos naturales, formatos, enmascaramiento acústico y enriquecimiento sonoro para el confort.",
        },
    },
    "TINNITUS_AND_SOUND_THERAPY": {
        "en": {
            "short": "Tinnitus and Sound Therapy",
            "category": "Hearing health",
            "desc": "Sound enrichment and masking for tinnitus, what the evidence supports and when to seek assessment.",
        },
        "es": {
            "short": "Tinnitus y terapia de sonido",
            "category": "Salud auditiva",
            "desc": "Enriquecimiento sonoro y enmascaramiento para el tinnitus, qué respalda la evidencia y cuándo buscar evaluación.",
        },
    },
    "HEARING_SAFETY": {
        "en": {
            "short": "Hearing Safety",
            "category": "Hearing health",
            "desc": "Safe listening practices, exposure limits, listening breaks and software safeguards.",
        },
        "es": {
            "short": "Seguridad auditiva",
            "category": "Salud auditiva",
            "desc": "Prácticas de escucha segura, límites de exposición, pausas y salvaguardas de software.",
        },
    },
    "TECHNICAL_IMPLEMENTATION": {
        "en": {
            "short": "Technical Implementation",
            "category": "Engineering guide",
            "desc": "Architecture, audio generation, playback controls, safety integration, privacy, accessibility and testing.",
        },
        "es": {
            "short": "Implementación técnica",
            "category": "Guía de ingeniería",
            "desc": "Arquitectura, generación de audio, controles de reproducción, seguridad, privacidad, accesibilidad y pruebas.",
        },
    },
    "SIGNAL_MODULATION": {
        "en": {
            "short": "Signal Modulation",
            "category": "Reference note",
            "desc": "A concise overview of miscellaneous modulation techniques, from CW and adaptive schemes to spread spectrum.",
        },
        "es": {
            "short": "Modulación de señales",
            "category": "Nota de referencia",
            "desc": "Panorama conciso de técnicas misceláneas de modulación, de la onda continua y adaptativa al espectro ensanchado.",
        },
    },
    "REFERENCES": {
        "en": {
            "short": "References",
            "category": "Bibliography",
            "desc": "Sources grouped by theme, with a note on evidence quality and the limits of patents and web claims.",
        },
        "es": {
            "short": "Referencias",
            "category": "Bibliografía",
            "desc": "Fuentes agrupadas por tema, con una nota sobre la calidad de la evidencia y los límites de patentes y páginas web.",
        },
    },
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def esc(text: str) -> str:
    return _xml_escape(text)


def fit_text(text: str, font: str, size: float, max_width: float, ellipsis: str = "…") -> str:
    if pdfmetrics.stringWidth(text, font, size) <= max_width:
        return text
    out = text
    while out and pdfmetrics.stringWidth(out + ellipsis, font, size) > max_width:
        out = out[:-1]
    return out.rstrip() + ellipsis


def draw_spaced_text(
    canv: canvas.Canvas,
    x: float,
    y: float,
    text: str,
    font: str,
    size: float,
    color_hex: str,
    spacing: float,
    align: str = "left",
) -> None:
    """Draw text with letter spacing using a PDF text object."""
    width = (
        pdfmetrics.stringWidth(text, font, size)
        + spacing * max(0, len(text) - 1)
    )
    tx = x - width if align == "right" else x
    text_obj = canv.beginText(tx, y)
    text_obj.setFont(font, size)
    text_obj.setCharSpace(spacing)
    text_obj.setFillColor(HexColor(color_hex))
    text_obj.textOut(text)
    canv.drawText(text_obj)


def register_paragraph_markup() -> None:
    # No XML entity beyond the standard ones is used; keep ReportLab defaults.
    pass


URL_RE = re.compile(r'https?://[^\s<>"]+')


def _linkify_escaped(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        url = match.group(0)
        trailing = ""
        while url and url[-1] in ".,;:)":
            trailing = url[-1] + trailing
            url = url[:-1]
        if not url:
            return match.group(0)
        return (
            f'<a href="{url}" color="{TEAL_DARK}">{url}</a>{trailing}'
        )

    return URL_RE.sub(repl, text)


def inline_to_xml(children, base_size: float = 9.7) -> str:
    parts: list[str] = []
    for token in children or []:
        kind = token.type
        if kind == "text":
            parts.append(_linkify_escaped(esc(token.content)))
        elif kind == "code_inline":
            code_size = max(7.2, round(base_size * 0.88, 1))
            parts.append(
                f'<font name="Consolas" size="{code_size}" color="#0A5F6B">'
                f"{esc(token.content)}</font>"
            )
        elif kind == "strong_open":
            parts.append("<b>")
        elif kind == "strong_close":
            parts.append("</b>")
        elif kind == "em_open":
            parts.append("<i>")
        elif kind == "em_close":
            parts.append("</i>")
        elif kind == "softbreak":
            parts.append(" ")
        elif kind == "hardbreak":
            parts.append("<br/>")
        elif kind == "link_open":
            href = token.attrGet("href") or ""
            parts.append(
                f'<a href="{html.escape(href, quote=True)}" color="{TEAL_DARK}">'
            )
        elif kind == "link_close":
            parts.append("</a>")
        elif kind in ("html_inline", "image"):
            parts.append(esc(token.content or ""))
    return "".join(parts)


def parse_status_prefix(xml: str, lang: str) -> tuple[str, str] | None:
    prefixes = {
        "en": [("Status:", "STATUS"), ("Source:", "SOURCE")],
        "es": [("Estado:", "ESTADO"), ("Fuente:", "FUENTE")],
    }[lang]
    for prefix, label in prefixes:
        if xml.startswith(prefix):
            body = xml[len(prefix) :].lstrip()
            return label, body
    return None


# ---------------------------------------------------------------------------
# Boxes and tables
# ---------------------------------------------------------------------------


def status_box(label: str, body: str, lang: str) -> Table:
    text = (
        f'<font name="SegoeUI-Bold" size="7.0" color="{TEAL_DARK}">{label}</font>'
        f"<br/>"
        f'<font name="SegoeUI" size="9.05" color="{INK}">{body}</font>'
    )
    table = Table(
        [[Paragraph(text, STYLES.status)]],
        colWidths=[CONTENT_W],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HexColor(PALE_TEAL)),
                ("LINEBEFORE", (0, 0), (0, -1), 3.0, HexColor(TEAL)),
                ("BOX", (0, 0), (-1, -1), 0.45, HexColor("#D4EAE6")),
                ("LEFTPADDING", (0, 0), (-1, -1), 11),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return table


def quote_box(xml: str) -> Table:
    table = Table(
        [[Paragraph(xml, STYLES.quote)]],
        colWidths=[CONTENT_W],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HexColor("#F2F8FB")),
                ("LINEBEFORE", (0, 0), (0, -1), 2.6, HexColor("#7BAFC4")),
                ("LEFTPADDING", (0, 0), (-1, -1), 11),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return table


def build_table(rows: list[list[str]]) -> Table:
    assert rows, "empty table"
    n_cols = max(len(r) for r in rows)
    for row in rows:
        while len(row) < n_cols:
            row.append("")

    # Column widths proportional to the longest text per column.
    max_lens = []
    for c in range(n_cols):
        longest = max(
            len(re.sub(r"<[^>]+>", "", row[c])) for row in rows
        )
        max_lens.append(max(longest, 8))
    total_len = sum(max_lens)
    shares = [min(0.64, max(0.12, length / total_len)) for length in max_lens]
    share_total = sum(shares)
    shares = [s / share_total for s in shares]
    col_widths = [CONTENT_W * s for s in shares]

    data: list[list[Paragraph]] = []
    for r_idx, row in enumerate(rows):
        style = STYLES.table_head if r_idx == 0 else STYLES.table_body
        data.append([Paragraph(cell, style) for cell in row])

    table = Table(
        data,
        colWidths=col_widths,
        repeatRows=1,
        hAlign="LEFT",
    )
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HexColor(NAVY)),
        ("TEXTCOLOR", (0, 0), (-1, 0), HexColor(WHITE)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [HexColor(WHITE), HexColor("#F5F9FC")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.45, HexColor(LINE)),
        ("BOX", (0, 0), (-1, -1), 0.6, HexColor(LINE)),
        ("LEFTPADDING", (0, 0), (-1, -1), 7.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7.5),
        ("TOPPADDING", (0, 0), (-1, -1), 6.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.2),
    ]
    table.setStyle(TableStyle(style_cmds))
    return table


# ---------------------------------------------------------------------------
# Markdown -> flowables
# ---------------------------------------------------------------------------

MD_PARSER = MarkdownIt("commonmark").enable("table")


def markdown_title(text: str) -> str:
    tokens = MD_PARSER.parse(text)
    for i, token in enumerate(tokens):
        if token.type == "heading_open" and token.tag == "h1":
            for nxt in tokens[i + 1 :]:
                if nxt.type == "inline":
                    return nxt.content.strip()
    raise ValueError("Markdown document has no H1 title")


def markdown_to_flowables(text: str, lang: str) -> tuple[str, list]:
    tokens = MD_PARSER.parse(text)
    title = ""
    start = 0
    for i, token in enumerate(tokens):
        if token.type == "heading_open" and token.tag == "h1":
            inline = tokens[i + 1]
            title = inline.content.strip()
            start = i + 3
            break
    if not title:
        raise ValueError("Markdown document has no H1 title")

    flow: list = []
    first_paragraph = True
    list_stack: list[dict] = []
    pending_marker: tuple[ParagraphStyle, str] | None = None
    in_list = 0

    i = start
    while i < len(tokens):
        token = tokens[i]

        if token.type == "heading_open" and token.tag in ("h2", "h3", "h4"):
            inline = tokens[i + 1]
            base = 12.4 if token.tag == "h2" else 11.0
            xml = inline_to_xml(inline.children, base_size=base)
            if token.tag == "h2":
                xml = re.sub(
                    r"^(\d+\.)\s+",
                    rf'<font color="{TEAL}">\1</font> ',
                    xml,
                )
                flow.append(Paragraph(xml, STYLES.h2))
            else:
                flow.append(Paragraph(xml, STYLES.h3))
            i += 3
            continue

        if token.type == "paragraph_open":
            inline = tokens[i + 1]
            xml = inline_to_xml(inline.children, base_size=9.7)
            if first_paragraph:
                first_paragraph = False
                parsed = parse_status_prefix(xml, lang)
                if parsed is not None:
                    label, body = parsed
                    flow.append(Spacer(1, 10))
                    flow.append(status_box(label, body, lang))
                    flow.append(Spacer(1, 7))
                    i += 3
                    continue
            if pending_marker is not None:
                style, marker = pending_marker
                pending_marker = None
                flow.append(Paragraph(xml, style, bulletText=marker))
            else:
                flow.append(Paragraph(xml, STYLES.body))
            i += 3
            continue

        if token.type in ("bullet_list_open", "ordered_list_open"):
            if token.type == "bullet_list_open":
                list_stack.append({"type": "bullet", "next": None})
            else:
                start_num = int((token.attrs or {}).get("start", 1))
                list_stack.append({"type": "ordered", "next": start_num})
            if in_list == 0:
                flow.append(Spacer(1, 3))
            in_list += 1
            i += 1
            continue

        if token.type in ("bullet_list_close", "ordered_list_close"):
            if list_stack:
                list_stack.pop()
            in_list -= 1
            if in_list <= 0:
                in_list = 0
                flow.append(Spacer(1, 2))
            i += 1
            continue

        if token.type == "list_item_open":
            top = list_stack[-1]
            if top["type"] == "ordered":
                marker = f'{top["next"]}.'
                top["next"] += 1
                pending_marker = (STYLES.ordered, marker)
            else:
                pending_marker = (STYLES.bullet, "•")
            i += 1
            continue

        if token.type == "list_item_close":
            pending_marker = None
            i += 1
            continue

        if token.type == "table_open":
            j = i + 1
            rows: list[list[str]] = []
            current: list[str] | None = None
            while j < len(tokens) and tokens[j].type != "table_close":
                tok = tokens[j]
                if tok.type == "tr_open":
                    current = []
                elif tok.type in ("th_open", "td_open"):
                    inline = tokens[j + 1]
                    assert current is not None
                    current.append(inline_to_xml(inline.children, base_size=8.55))
                    j += 2  # position on the closing th/td token
                elif tok.type == "tr_close":
                    if current is not None:
                        rows.append(current)
                    current = None
                j += 1
            flow.append(Spacer(1, 5))
            flow.append(build_table(rows))
            flow.append(Spacer(1, 8))
            i = j + 1
            continue

        if token.type == "blockquote_open":
            j = i + 1
            quoted: list[str] = []
            while j < len(tokens) and tokens[j].type != "blockquote_close":
                if tokens[j].type == "inline":
                    quoted.append(inline_to_xml(tokens[j].children, base_size=9.2))
                j += 1
            flow.append(Spacer(1, 5))
            flow.append(quote_box("<br/><br/>".join(quoted)))
            flow.append(Spacer(1, 6))
            i = j + 1
            continue

        # Remaining structural tokens (paragraph_close, heading_close, etc.).
        i += 1

    return title, flow


# ---------------------------------------------------------------------------
# Cover art
# ---------------------------------------------------------------------------


def _rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[idx : idx + 2], 16) / 255.0 for idx in (0, 2, 4))  # type: ignore[return-value]


def draw_vertical_gradient(
    canv: canvas.Canvas,
    x: float,
    y: float,
    w: float,
    h: float,
    top_hex: str,
    bottom_hex: str,
    steps: int = 150,
) -> None:
    top = _rgb(top_hex)
    bottom = _rgb(bottom_hex)
    canv.saveState()
    for i in range(steps):
        t = i / (steps - 1)
        canv.setFillColor(
            colors.Color(
                top[0] + (bottom[0] - top[0]) * t,
                top[1] + (bottom[1] - top[1]) * t,
                top[2] + (bottom[2] - top[2]) * t,
            )
        )
        yy = y + h - (i + 1) * h / steps
        canv.rect(x, yy, w, h / steps + 0.8, fill=1, stroke=0)
    canv.restoreState()


def draw_cover(canv: canvas.Canvas, lang: str) -> None:
    t = T[lang]
    canv.saveState()
    draw_vertical_gradient(canv, 0, 0, PAGE_W, PAGE_H, "#05182B", "#0E3550")

    # Soft glow and concentric rings — an abstract sound-field motif.
    cx, cy = 496.0, 642.0
    canv.saveState()
    canv.setFillColor(HexColor("#0E9384"))
    canv.setFillAlpha(0.11)
    canv.circle(cx, cy, 180, fill=1, stroke=0)
    canv.setFillAlpha(0.06)
    canv.circle(cx, cy, 242, fill=1, stroke=0)
    canv.restoreState()
    for radius, alpha, line_w in [
        (42, 0.42, 1.05),
        (76, 0.34, 0.95),
        (110, 0.27, 0.85),
        (144, 0.22, 0.8),
        (178, 0.17, 0.7),
        (212, 0.13, 0.65),
        (246, 0.09, 0.6),
    ]:
        canv.saveState()
        canv.setStrokeColor(HexColor("#86E8DA"))
        canv.setStrokeAlpha(alpha)
        canv.setLineWidth(line_w)
        canv.circle(cx, cy, radius, fill=0, stroke=1)
        canv.restoreState()
    canv.setFillColor(HexColor("#A7F3E8"))
    canv.circle(cx, cy, 3.2, fill=1, stroke=0)

    # Decorative waveform dots along the right edge.
    canv.saveState()
    canv.setFillAlpha(0.35)
    for idx, amp in enumerate([7, 12, 17, 10, 22, 15, 9, 18, 12, 6, 14, 8]):
        bx = 493 + idx * 4.4
        by = 335 + amp
        canv.setFillColor(HexColor("#2DD4BF"))
        canv.roundRect(bx, by, 2.1, 34 - amp, 1.0, fill=1, stroke=0)
    canv.restoreState()

    # Top kicker.
    draw_spaced_text(
        canv, COVER_X, 767, t["cover_kicker"], "SegoeUI-Semi", 7.6,
        "#78E3D2", 1.65,
    )
    draw_spaced_text(
        canv, PAGE_W - COVER_X, 767, t["cover_top_right"], "SegoeUI-Semi", 7.2,
        "#8FB9CA", 0.9, align="right",
    )
    canv.setStrokeColor(HexColor(TEAL_BRIGHT))
    canv.setLineWidth(1.7)
    canv.line(COVER_X, 750, COVER_X + 42, 750)

    # Title.
    lines: list[str] = t["cover_title_lines"]
    title_size = 40.0
    while (
        max(pdfmetrics.stringWidth(line, "Georgia-Bold", title_size) for line in lines)
        > 438
        and title_size > 26
    ):
        title_size -= 0.5
    leading = title_size * 1.15
    first_baseline = 690.0
    canv.setFillColor(HexColor(WHITE))
    canv.setFont("Georgia-Bold", title_size)
    for n, line in enumerate(lines):
        canv.drawString(COVER_X, first_baseline - n * leading, line)
    last_baseline = first_baseline - (len(lines) - 1) * leading

    # Subtitle.
    sub_size = 17.2
    while (
        pdfmetrics.stringWidth(t["cover_subtitle"], "Georgia-Italic", sub_size) > CONTENT_W
        and sub_size > 12
    ):
        sub_size -= 0.5
    sub_baseline = last_baseline - 52
    canv.setFont("Georgia-Italic", sub_size)
    canv.setFillColor(HexColor("#9CE9DD"))
    canv.drawString(COVER_X, sub_baseline, t["cover_subtitle"])

    # Deck.
    deck_style = ParagraphStyle(
        "CoverDeck",
        fontName="SegoeUI",
        fontSize=10.4,
        leading=15.6,
        textColor=HexColor("#C9DCE9"),
    )
    deck = Paragraph(esc(t["cover_deck"]), deck_style)
    _, deck_h = deck.wrap(355, 200)
    deck_top = sub_baseline - 19
    deck.drawOn(canv, COVER_X, deck_top - deck_h)

    # Three editorial pillars.
    pillar_y = 318.0
    pillar_h = 92.0
    gap = 10.0
    tile_w = (CONTENT_W - 2 * gap) / 3.0
    pillar_num_style = ParagraphStyle(
        "PillarNum",
        fontName="SegoeUI-Bold",
        fontSize=7.2,
        leading=9.0,
        textColor=HexColor("#6EE7D8"),
        spaceAfter=0,
    )
    pillar_body_style = ParagraphStyle(
        "PillarBody",
        fontName="SegoeUI",
        fontSize=8.0,
        leading=12.0,
        textColor=HexColor("#B8D0DE"),
        spaceAfter=0,
    )
    for idx, (num, head, desc) in enumerate(t["cover_pillars"]):
        px = COVER_X + idx * (tile_w + gap)
        canv.saveState()
        canv.setFillColor(HexColor("#0A2741"))
        canv.setFillAlpha(0.78)
        canv.setStrokeColor(HexColor("#2B5A75"))
        canv.setStrokeAlpha(0.65)
        canv.setLineWidth(0.7)
        canv.roundRect(px, pillar_y, tile_w, pillar_h, 8, fill=1, stroke=1)
        canv.restoreState()

        canv.setFillColor(HexColor("#6EE7D8"))
        canv.setFont("SegoeUI-Bold", 7.4)
        canv.drawString(px + 13, pillar_y + pillar_h - 19, num)
        body_xml = (
            f'<font name="SegoeUI-Semi" size="9.6" color="#FFFFFF">{esc(head)}</font>'
            f"<br/>"
            f'<font name="SegoeUI" size="8.0" color="#B8D0DE">{esc(desc)}</font>'
        )
        body_para = Paragraph(body_xml, pillar_body_style)
        _, body_h = body_para.wrap(tile_w - 26, pillar_h)
        body_para.drawOn(canv, px + 13, pillar_y + pillar_h - 30 - body_h)

    # Disclaimer card, anchored above the footer.
    card_y = 118.0
    card_pad = 15.0
    label_style = ParagraphStyle(
        "CoverLabel",
        fontName="SegoeUI-Bold",
        fontSize=7.0,
        leading=9.0,
        textColor=HexColor("#F6C35B"),
    )
    label_para = Paragraph(esc(t["cover_disclaimer_label"]), label_style)
    card_text_style = ParagraphStyle(
        "CoverCardText",
        fontName="SegoeUI",
        fontSize=8.8,
        leading=12.6,
        textColor=HexColor("#D5E3EE"),
    )
    card_para = Paragraph(esc(t["cover_disclaimer"]), card_text_style)
    _, label_h = label_para.wrap(CONTENT_W - 2 * card_pad - 4, 80)
    _, card_h_text = card_para.wrap(CONTENT_W - 2 * card_pad - 4, 200)
    card_h = 15 + label_h + 7 + card_h_text + 15
    canv.saveState()
    canv.setFillColor(HexColor("#0B2B43"))
    canv.setFillAlpha(0.94)
    canv.roundRect(COVER_X, card_y, CONTENT_W, card_h, 9, fill=1, stroke=0)
    canv.setFillColor(HexColor(AMBER))
    canv.setFillAlpha(0.96)
    canv.roundRect(COVER_X + 1, card_y + 7, 3.2, card_h - 14, 1.6, fill=1, stroke=0)
    canv.restoreState()
    label_para.drawOn(
        canv, COVER_X + card_pad + 4, card_y + card_h - 15 - label_h
    )
    card_para.drawOn(
        canv,
        COVER_X + card_pad + 4,
        card_y + card_h - 15 - label_h - 7 - card_h_text,
    )

    # Cover footer.
    canv.setStrokeColor(HexColor("#24506A"))
    canv.setLineWidth(0.65)
    canv.line(COVER_X, 83, PAGE_W - COVER_X, 83)
    canv.setFont("SegoeUI", 8.1)
    canv.setFillColor(HexColor("#9FC3D6"))
    canv.drawString(COVER_X, 63, t["cover_footer_left"])
    canv.setFont("SegoeUI-Semi", 8.1)
    canv.drawRightString(PAGE_W - COVER_X, 63, t["cover_footer_right"])

    canv.restoreState()


# ---------------------------------------------------------------------------
# Section banner and document template
# ---------------------------------------------------------------------------


class SectionBanner(Flowable):
    """Coloured section opener card with number, category, title and summary."""

    def __init__(
        self,
        number: str,
        title: str,
        category: str,
        desc: str,
        short: str,
        key: str,
    ) -> None:
        super().__init__()
        self.number = number
        self.title = title
        self.category = category
        self.desc = desc
        self.short = short
        self.key = key
        self.width = CONTENT_W
        self.height = 0.0
        self._title_para = Paragraph(
            esc(title),
            ParagraphStyle(
                "BannerTitle",
                fontName="Georgia-Bold",
                fontSize=21.0,
                leading=26.8,
                textColor=HexColor(NAVY),
            ),
        )
        self._desc_para = Paragraph(
            esc(desc),
            ParagraphStyle(
                "BannerDesc",
                fontName="SegoeUI",
                fontSize=9.1,
                leading=13.3,
                textColor=HexColor("#42586A"),
            ),
        )
        self.pad_x = 18.0
        self.pad_top = 16.0
        self.pad_bottom = 15.0

    def wrap(self, availWidth: float, availHeight: float) -> tuple[float, float]:
        self.width = availWidth
        inner_w = self.width - 2 * self.pad_x
        _, self._title_h = self._title_para.wrap(inner_w, 400)
        _, self._desc_h = self._desc_para.wrap(inner_w, 400)
        self.height = (
            self.pad_top
            + 20.0
            + 10.0
            + self._title_h
            + 6.0
            + self._desc_h
            + self.pad_bottom
        )
        return self.width, self.height

    def draw(self) -> None:
        canv = self.canv
        w, h = self.width, self.height
        canv.saveState()
        # Card background and border.
        canv.setFillColor(HexColor("#F4F9FB"))
        canv.setStrokeColor(HexColor("#DCE9EF"))
        canv.setLineWidth(0.7)
        canv.roundRect(0, 0, w, h, 9, fill=1, stroke=1)
        # Left accent bar.
        canv.setFillColor(HexColor(TEAL))
        canv.roundRect(0, 8, 4.2, h - 16, 2.1, fill=1, stroke=0)

        # Number pill.
        pill_x = self.pad_x
        pill_y = h - self.pad_top - 20.0
        canv.setFillColor(HexColor(NAVY))
        canv.roundRect(pill_x, pill_y, 34, 20, 5, fill=1, stroke=0)
        canv.setFillColor(HexColor(WHITE))
        canv.setFont("SegoeUI-Bold", 9.6)
        canv.drawCentredString(pill_x + 17, pill_y + 6.5, self.number)

        # Category label.
        draw_spaced_text(
            canv, pill_x + 44, pill_y + 6.4, self.category.upper(),
            "SegoeUI-Semi", 7.3, TEAL_DARK, 1.15,
        )

        # Title and description.
        title_y = h - self.pad_top - 20.0 - 10.0 - self._title_h
        self._title_para.drawOn(canv, self.pad_x, title_y)
        desc_y = title_y - 6.0 - self._desc_h
        self._desc_para.drawOn(canv, self.pad_x, desc_y)
        canv.restoreState()


class KnowledgeDoc(BaseDocTemplate):
    def __init__(
        self,
        filename: str,
        lang: str,
        known_pages: dict[str, int],
        known_total: int,
    ) -> None:
        self.doc_lang = lang
        self.section_pages: dict[str, int] = {}
        self.total_pages = known_total
        self.current_section = T[lang]["toc_title"]
        self.current_short = T[lang]["toc_title"]
        self._outline_started = False
        super().__init__(
            filename,
            pagesize=A4,
            leftMargin=MARGIN_X,
            rightMargin=MARGIN_X,
            topMargin=TOP_MARGIN,
            bottomMargin=BOTTOM_MARGIN,
            title=T[lang]["doc_title"],
            author="AcousticShield",
            subject=T[lang]["doc_subject"],
            creator="AcousticShield · Scientific Knowledge Base PDF builder",
            keywords=T[lang]["doc_keywords"],
        )
        cover_frame = Frame(
            0,
            0,
            PAGE_W,
            PAGE_H,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
            id="cover_frame",
            showBoundary=0,
        )
        body_frame = Frame(
            MARGIN_X,
            BOTTOM_MARGIN,
            CONTENT_W,
            PAGE_H - BOTTOM_MARGIN - TOP_MARGIN,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
            id="body_frame",
            showBoundary=0,
        )
        self.addPageTemplates(
            [
                PageTemplate(
                    id="cover",
                    frames=[cover_frame],
                    onPage=lambda c, d: draw_cover(c, self.doc_lang),
                ),
                PageTemplate(
                    id="body",
                    frames=[body_frame],
                    onPageEnd=self._draw_body_chrome,
                ),
            ]
        )

    def _draw_body_chrome(self, canv: canvas.Canvas, doc: "KnowledgeDoc") -> None:
        t = T[self.doc_lang]
        canv.saveState()
        # Header.
        canv.setFillColor(HexColor(TEAL))
        canv.roundRect(MARGIN_X, PAGE_H - 37.6, 6.2, 6.2, 1.2, fill=1, stroke=0)
        draw_spaced_text(
            canv, MARGIN_X + 12, PAGE_H - 35.4, t["header_left"],
            "SegoeUI-Semi", 6.9, MUTED, 1.15,
        )
        canv.setFillColor(HexColor(MUTED))
        canv.setFont("SegoeUI", 7.25)
        right = fit_text(self.current_short, "SegoeUI", 7.25, CONTENT_W - 190)
        canv.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 35.4, right)
        canv.setStrokeColor(HexColor(LINE))
        canv.setLineWidth(0.55)
        canv.line(MARGIN_X, PAGE_H - 45, PAGE_W - MARGIN_X, PAGE_H - 45)

        # Footer.
        canv.line(MARGIN_X, 45, PAGE_W - MARGIN_X, 45)
        canv.setFont("SegoeUI", 7.05)
        canv.setFillColor(HexColor(MUTED))
        canv.drawString(MARGIN_X, 30.5, t["footer_left"])
        total_label = str(self.total_pages) if self.total_pages else "—"
        label = t["page_fmt"].format(page=self.page, total=total_label)
        canv.drawRightString(PAGE_W - MARGIN_X, 30.5, label)
        canv.restoreState()

    def afterFlowable(self, flowable) -> None:  # type: ignore[override]
        if isinstance(flowable, SectionBanner):
            self.current_section = flowable.title
            self.current_short = flowable.short
            self.section_pages[flowable.key] = self.page
            dest = f"sec_{flowable.key}"
            self.canv.bookmarkPage(dest)
            self.canv.addOutlineEntry(flowable.title, dest, level=0, closed=False)
            if not self._outline_started:
                self._outline_started = True
                self.canv.showOutline()


# ---------------------------------------------------------------------------
# Story assembly
# ---------------------------------------------------------------------------


def source_path(lang: str, key: str, filename: str) -> Path:
    if lang == "en":
        override = EN_OVERRIDE_DIR / filename
        if override.exists():
            return override
        return EN_SOURCE_DIR / filename
    return ES_SOURCE_DIR / filename


def toc_story(
    lang: str, section_pages: dict[str, int], doc: KnowledgeDoc
) -> list:
    t = T[lang]
    story: list = [
        Paragraph(
            esc(t["toc_kicker"]),
            ParagraphStyle(
                "TocKicker",
                fontName="SegoeUI-Bold",
                fontSize=7.1,
                leading=9.5,
                textColor=HexColor(TEAL_DARK),
                spaceAfter=0,
            ),
        ),
        Spacer(1, 7),
        Paragraph(
            esc(t["toc_title"]),
            ParagraphStyle(
                "TocTitle",
                fontName="Georgia-Bold",
                fontSize=27.0,
                leading=32.0,
                textColor=HexColor(NAVY),
                spaceAfter=0,
            ),
        ),
        Spacer(1, 5),
    ]
    # Thin teal underline.
    underline = Table([[""]], colWidths=[44], rowHeights=[2.2], hAlign="LEFT")
    underline.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HexColor(TEAL)),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(underline)
    story.append(Spacer(1, 9))
    story.append(Paragraph(esc(t["toc_intro"]), STYLES.toc_intro))
    story.append(Spacer(1, 12))

    rows = []
    for idx, (key, filename) in enumerate(ORDER, start=1):
        text = source_path(lang, key, filename).read_text(encoding="utf-8")
        title = markdown_title(text)
        meta = DOC_META[key][lang]
        page = section_pages.get(key, 0)
        row_xml = (
            f'<a href="#sec_{key}" color="{NAVY}"><b>{esc(title)}</b></a><br/>'
            f'<font name="SegoeUI-Semi" size="7.1" color="{TEAL_DARK}">'
            f"{esc(meta['category'].upper())}</font>"
            f'<font name="SegoeUI" size="8.45" color="{MUTED}">'
            f"  ·  {esc(meta['desc'])}</font>"
        )
        rows.append(
            [
                Paragraph(f"{idx:02d}", STYLES.toc_num),
                Paragraph(row_xml, STYLES.toc_row),
                Paragraph(
                    f'<a href="#sec_{key}" color="{TEAL_DARK}">{page:02d}</a>',
                    STYLES.toc_page,
                ),
            ]
        )

    toc_table = Table(
        rows,
        colWidths=[30, CONTENT_W - 30 - 38, 38],
        hAlign="LEFT",
    )
    toc_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 6.6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6.6),
                ("LEFTPADDING", (1, 0), (1, -1), 9),
                ("RIGHTPADDING", (1, 0), (1, -1), 9),
                ("RIGHTPADDING", (2, 0), (2, -1), 3),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [HexColor(WHITE), HexColor("#F6FAFC")]),
                ("LINEBELOW", (0, 0), (-1, -1), 0.45, HexColor(LINE)),
                ("BOX", (0, 0), (-1, -1), 0.55, HexColor(LINE)),
                ("LINEBEFORE", (0, 0), (0, -1), 2.4, HexColor(TEAL)),
            ]
        )
    )
    story.append(toc_table)
    story.append(Spacer(1, 11))

    about_xml = (
        f'<font name="SegoeUI-Bold" size="6.9" color="{TEAL_DARK}">'
        f"{esc(t['about_label'])}</font><br/>"
        f'<font name="SegoeUI-Semi" size="10.2" color="{NAVY}">'
        f"{esc(t['about_title'])}</font><br/>"
        f'<font name="SegoeUI" size="8.45" color="{INK}">'
        f"{esc(t['about_body'])}</font>"
    )
    about_para = Paragraph(about_xml, STYLES.about)
    about_table = Table([[about_para]], colWidths=[CONTENT_W], hAlign="LEFT")
    about_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HexColor("#F1F8F7")),
                ("LINEBEFORE", (0, 0), (0, -1), 2.8, HexColor(TEAL)),
                ("BOX", (0, 0), (-1, -1), 0.45, HexColor("#D6EAE7")),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(about_table)
    return story


def build_story(lang: str, doc: KnowledgeDoc, section_pages: dict[str, int]) -> list:
    story: list = [NextPageTemplate("body"), PageBreak()]
    story.extend(toc_story(lang, section_pages, doc))
    story.append(PageBreak())
    for idx, (key, filename) in enumerate(ORDER, start=1):
        text = source_path(lang, key, filename).read_text(encoding="utf-8")
        title, content = markdown_to_flowables(text, lang)
        meta = DOC_META[key][lang]
        story.append(
            SectionBanner(
                f"{idx:02d}",
                title,
                meta["category"],
                meta["desc"],
                meta["short"],
                key,
            )
        )
        story.extend(content)
        if idx != len(ORDER):
            story.append(PageBreak())
    return story


def build_pdf(lang: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUTPUT_DIR / OUTPUT_NAMES[lang]
    section_pages: dict[str, int] = {}
    total_pages = 0
    doc: KnowledgeDoc | None = None
    for _attempt in range(5):
        doc = KnowledgeDoc(str(out_path), lang, dict(section_pages), total_pages)
        story = build_story(lang, doc, dict(section_pages))
        doc.build(story)
        if doc.section_pages == section_pages and doc.page == total_pages:
            break
        section_pages = dict(doc.section_pages)
        total_pages = doc.page
    else:
        # One extra render with the latest pagination values.
        doc = KnowledgeDoc(str(out_path), lang, dict(section_pages), total_pages)
        story = build_story(lang, doc, dict(section_pages))
        doc.build(story)
    actual_total = doc.page if doc is not None else 0
    first_page = section_pages.get("V2K_RESEARCH", 0)
    print(
        f"[{lang}] {out_path.name}: {actual_total} pages; "
        f"first section starts on page {first_page}; "
        f"sections: { ', '.join(f'{k}={v}' for k, v in section_pages.items()) }"
    )
    return out_path


def main() -> None:
    global STYLES
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    register_fonts()
    register_paragraph_markup()
    STYLES = Styles()
    for lang in ("en", "es"):
        # Validate that every expected source exists before rendering.
        for key, filename in ORDER:
            path = source_path(lang, key, filename)
            if not path.exists():
                raise FileNotFoundError(f"Missing source for {lang}/{key}: {path}")
        build_pdf(lang)
    print("Done.")


if __name__ == "__main__":
    main()
