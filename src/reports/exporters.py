"""Exportadores de informes (T12.1)."""

from __future__ import annotations

import csv
import json
import os
from html import escape

from .models import Report


def _ensure_parent_dir(path: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)


def export_csv(report: Report, path: str) -> None:
    _ensure_parent_dir(path)
    rows: list[tuple[str, str, str]] = []
    rows.append(("general", "version", report.version))
    rows.append(("general", "title", report.title))
    rows.append(("general", "periodo_inicio", report.period_start))
    rows.append(("general", "periodo_fin", report.period_end))
    rows.append(("general", "num_sesiones", str(report.n_sessions)))
    rows.append(("general", "perfiles_utilizados", ", ".join(report.profiles_used)))
    for field, st in report.rating_stats.items():
        rows.append(
            (
                "valoraciones",
                field,
                f"n={st['n']}, media={st['mean']:.3f}, varianza={st['variance'] if st['variance'] is not None else 0}, min={st['min']:.3f}, max={st['max']:.3f}",
            )
        )
    for trial, stats in report.trial_stats.items():
        for field, st in stats.items():
            rows.append(
                (
                    "estadisticas_por_trial",
                    f"{trial}_{field}",
                    f"n={st['n']}, media={st['mean']:.3f}",
                )
            )
    for field, diff in report.comparison_ab.items():
        rows.append(("comparacion_A_vs_B", field, f"{diff:.4f}"))
    ds = report.duration_stats
    rows.append(("duracion", "n", str(ds.get("n", 0))))
    rows.append(("duracion", "media_real", f"{ds.get('mean_real', 0.0):.3f}"))
    rows.append(("duracion", "media_percibida", f"{ds.get('mean_perceived', 0.0):.3f}"))
    rows.append(("duracion", "ratio_medio", f"{ds.get('mean_ratio', 0.0):.3f}"))
    ae = report.adverse_effects
    rows.append(("efectos_adversos", "total", str(ae.get("n_total", 0))))
    for etype, count in (ae.get("by_type", {}) or {}).items():
        rows.append(("efectos_adversos", etype, str(count)))
    for i, obs in enumerate(report.observations):
        rows.append(("observaciones", f"obs_{i + 1}", obs))
    for i, lim in enumerate(report.limitations):
        rows.append(("limitaciones", f"lim_{i + 1}", lim))

    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["seccion", "clave", "valor"])
        for section, key, value in rows:
            writer.writerow([section, key, value])


def export_json(report: Report, path: str) -> None:
    _ensure_parent_dir(path)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report.to_dict(), fh, ensure_ascii=False, indent=2)


def export_html(report: Report, path: str) -> None:
    _ensure_parent_dir(path)

    def table(headers: list[str], rows: list[list[str]]) -> str:
        head = "".join(f"<th>{escape(h)}</th>" for h in headers)
        body = "".join(
            "<tr>" + "".join(f"<td>{escape(c)}</td>" for c in row) + "</tr>" for row in rows
        )
        return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    def bars(values: list[tuple[str, float]]) -> str:
        max_v = max([abs(v) for _, v in values], default=1.0) or 1.0
        items = "".join(
            f"<li><span>{escape(name)}</span> "
            f"<div class='bar' style='width:{max(0.0, min(100.0, (v / max_v) * 100)):.0f}%' "
            f"title='{v:.3f}'>{v:.3f}</div></li>"
            for name, v in values
        )
        return f"<ul>{items}</ul>"

    parts: list[str] = []
    parts.append("<!DOCTYPE html><html><head><meta charset='utf-8'>")
    parts.append("<title>" + escape(report.title) + "</title>")
    parts.append(
        "<style>"
        "body{font-family:Arial,Helvetica,sans-serif;padding:16px;color:#111;}"
        "table{border-collapse:collapse;width:100%;margin:12px 0;}"
        "th,td{border:1px solid #ccc;padding:6px 8px;text-align:left;}"
        "th{background:#eee;}"
        "h2{margin-top:20px;font-size:16px;border-bottom:1px solid #ccc;padding-bottom:4px;}"
        "ul.bar-list{list-style:none;padding:0;}"
        "ul.bar-list li{margin:4px 0;display:flex;align-items:center;}"
        "ul.bar-list li span{width:220px;display:inline-block;}"
        ".bar{height:18px;background:#4a90e2;border-radius:3px;font-size:12px;color:#fff;padding:0 6px;box-sizing:border-box;}"
        ".small{font-size:12px;color:#555;}"
        "</style>"
    )
    parts.append("</head><body>")
    parts.append("<h1>" + escape(report.title) + "</h1>")
    parts.append(
        "<p class='small'>Versión: " + escape(report.version) + "</p>"
        "<p><strong>Período:</strong> "
        + escape(report.period_start)
        + " → "
        + escape(report.period_end)
        + "</p>"
        "<p><strong>Número de sesiones:</strong> " + str(report.n_sessions) + "</p>"
        "<p><strong>Perfiles utilizados:</strong> "
        + escape(", ".join(report.profiles_used) or "ninguno")
        + "</p>"
    )

    parts.append("<h2>Valoraciones</h2>")
    parts.append(
        table(
            ["Escala", "n", "Media", "Mín", "Máx", "Varianza"],
            [
                [
                    field,
                    str(st["n"]),
                    f"{st['mean']:.3f}",
                    f"{st['min']:.3f}",
                    f"{st['max']:.3f}",
                    f"{st['variance'] if st['variance'] is not None else 0:.3f}",
                ]
                for field, st in report.rating_stats.items()
            ],
        )
    )

    parts.append("<h2>Estadísticas por trial</h2>")
    trial_rows: list[list[str]] = []
    for trial, stats in report.trial_stats.items():
        for field, st in stats.items():
            trial_rows.append(
                [
                    trial,
                    field,
                    str(st["n"]),
                    f"{st['mean']:.3f}",
                    f"{st['min']:.3f}",
                    f"{st['max']:.3f}",
                ]
            )
    parts.append(table(["Trial", "Escala", "n", "Media", "Mín", "Máx"], trial_rows))

    parts.append("<h2>Comparación A vs B (diferencias de media)</h2>")
    comp_rows = [[field, f"{diff:.4f}"] for field, diff in report.comparison_ab.items()]
    parts.append(table(["Escala", "Diferencia A - B"], comp_rows))
    parts.append("<div>" + bars(list(report.comparison_ab.items())) + "</div>")

    parts.append("<h2>Evolución de comodidad</h2>")
    evo_rows = [[p.timestamp, p.trial, f"{p.comfort:.1f}"] for p in report.comfort_evolution]
    parts.append(table(["Timestamp", "Trial", "Comodidad"], evo_rows))

    ds = report.duration_stats
    parts.append("<h2>Duración media</h2>")
    parts.append(
        table(
            ["Métrica", "Valor"],
            [
                ["n", str(ds.get("n", 0))],
                ["Media real (s)", f"{ds.get('mean_real', 0.0):.3f}"],
                ["Media percibida (s)", f"{ds.get('mean_perceived', 0.0):.3f}"],
                ["Ratio medio", f"{ds.get('mean_ratio', 0.0):.3f}"],
            ],
        )
    )

    parts.append("<h2>Efectos adversos</h2>")
    ae = report.adverse_effects
    ae_rows = [["Tipo", "Count"], ["Total", str(ae.get("n_total", 0))]]
    for etype, count in (ae.get("by_type", {}) or {}).items():
        ae_rows.append([etype, str(count)])
    parts.append(table(["Tipo", "Count"], ae_rows))

    parts.append("<h2>Observaciones</h2>")
    parts.append(
        "<ul>" + "".join(f"<li>{escape(o)}</li>" for o in report.observations) + "</ul>"
        if report.observations
        else "<p>(ninguna)</p>"
    )

    parts.append("<h2>Limitaciones metodológicas</h2>")
    parts.append(
        "<ul>"
        + "".join(f"<li>{escape(limitation)}</li>" for limitation in report.limitations)
        + "</ul>"
    )

    parts.append("</body></html>")

    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts))


def generate_pdf(report: Report, path: str) -> None:
    """Genera un informe PDF. Requiere la dependencia opcional 'reportlab'."""
    from importlib.util import find_spec

    if find_spec("reportlab") is None:  # pragma: no cover - dependencia opcional
        raise ImportError(
            "Exportar a PDF requiere la dependencia opcional 'reportlab'. "
            "Instale: pip install reportlab"
        )
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(path, pagesize=A4)
    width, height = A4
    y = height - 40

    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, y, report.title)
    y -= 24

    c.setFont("Helvetica", 10)
    lines = [
        f"Versión: {report.version}",
        f"Período: {report.period_start} → {report.period_end}",
        f"Número de sesiones: {report.n_sessions}",
        f"Perfiles utilizados: {', '.join(report.profiles_used) or 'ninguno'}",
        "",
    ]
    for line in lines:
        c.drawString(40, y, line)
        y -= 14

    c.setFont("Helvetica-Bold", 12)
    c.drawString(40, y, "Valoraciones")
    y -= 18
    c.setFont("Helvetica", 10)
    for field, st in report.rating_stats.items():
        c.drawString(
            40,
            y,
            f"{field}: n={st['n']} media={st['mean']:.3f} min={st['min']:.3f} max={st['max']:.3f}",
        )
        y -= 14
        if y < 60:
            c.showPage()
            y = height - 40

    c.setFont("Helvetica-Bold", 12)
    c.drawString(40, y, "Comparación A vs B")
    y -= 18
    c.setFont("Helvetica", 10)
    for field, diff in report.comparison_ab.items():
        c.drawString(40, y, f"{field}: {diff:.4f}")
        y -= 14
        if y < 60:
            c.showPage()
            y = height - 40

    if report.comparison_ab:
        c.setFont("Helvetica-Bold", 11)
        c.drawString(40, y, "Gráfico: diferencias A - B")
        y -= 18
        max_abs = max([abs(float(v)) for v in report.comparison_ab.values()] or [1.0]) or 1.0
        x0 = 210.0
        c.setStrokeColorRGB(0.4, 0.4, 0.4)
        c.line(x0, y - 12, x0, y - 110)
        c.setFont("Helvetica", 9)
        for field, diff in report.comparison_ab.items():
            if y < 100:
                c.showPage()
                y = height - 40
            c.setFillColorRGB(0, 0, 0)
            c.drawString(40, y, field)
            width = max(-280.0, min(280.0, (float(diff) / max_abs) * 280.0))
            if diff >= 0:
                x = x0
                bar_width = width
                c.setFillColorRGB(0.29, 0.56, 0.89)
            else:
                x = x0 + width
                bar_width = abs(width)
                c.setFillColorRGB(0.85, 0.3, 0.35)
            c.rect(x, y - 10, bar_width, 10, fill=1, stroke=0)
            c.setFillColorRGB(0, 0, 0)
            y -= 24
        y -= 10

    c.setFont("Helvetica-Bold", 12)
    c.drawString(40, y, "Efectos adversos")
    y -= 18
    c.setFont("Helvetica", 10)
    c.drawString(40, y, f"Total: {report.adverse_effects.get('n_total', 0)}")
    y -= 14
    for etype, count in (report.adverse_effects.get("by_type", {}) or {}).items():
        c.drawString(40, y, f"{etype}: {count}")
        y -= 14

    c.showPage()
    c.save()
