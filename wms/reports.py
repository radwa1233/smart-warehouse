from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


NAVY = colors.HexColor("#14233A")
BLUE = colors.HexColor("#2854C5")
TEAL = colors.HexColor("#0E8A78")
GREEN = colors.HexColor("#16845F")
AMBER = colors.HexColor("#BB750D")
RED = colors.HexColor("#B93F4A")
INK = colors.HexColor("#14233A")
MUTED = colors.HexColor("#68758A")
LINE = colors.HexColor("#DFE6F0")
PALE_BLUE = colors.HexColor("#F2F6FF")
PALE_GREEN = colors.HexColor("#E9F8F2")

_REPORTLAB_FONTS = Path(reportlab.__file__).resolve().parent / "fonts"
REGULAR_FONT = "WarehouseVera"
BOLD_FONT = "WarehouseVera-Bold"
pdfmetrics.registerFont(TTFont(REGULAR_FONT, _REPORTLAB_FONTS / "Vera.ttf"))
pdfmetrics.registerFont(TTFont(BOLD_FONT, _REPORTLAB_FONTS / "VeraBd.ttf"))
pdfmetrics.registerFontFamily(
    "WarehouseVera",
    normal=REGULAR_FONT,
    bold=BOLD_FONT,
    italic=REGULAR_FONT,
    boldItalic=BOLD_FONT,
)


def _text(value) -> str:
    return "-" if value is None or value == "" else str(value)


def _number(value) -> str:
    number = float(value or 0)
    if number.is_integer():
        return f"{int(number):,}"
    return f"{number:,.2f}".rstrip("0").rstrip(".")


def _paragraph(value, style):
    return Paragraph(_text(value).replace("&", "&amp;"), style)


def build_warehouse_csv(dashboard: dict) -> bytes:
    analytics = dashboard.get("analytics", {})
    intelligence = analytics.get("intelligence", {})
    financials = analytics.get("financials", {})
    settings = dashboard.get("settings", {})
    output = io.StringIO(newline="")
    writer = csv.writer(output)

    writer.writerow(["SMART WAREHOUSE INTELLIGENCE REPORT"])
    writer.writerow(["Generated at", dashboard.get("generated_at", "")])
    writer.writerow(["Warehouse", settings.get("warehouse_name", "")])
    writer.writerow(["Layout", analytics.get("layout_type", "")])
    writer.writerow(["Placement strategy", analytics.get("allocation_strategy", "")])
    writer.writerow([])

    writer.writerow(["EXECUTIVE SCORE"])
    writer.writerow(["Overall score", intelligence.get("score", 0)])
    writer.writerow(["Grade", intelligence.get("grade", "")])
    for key, value in intelligence.get("subscores", {}).items():
        writer.writerow([f"{key.title()} score", value])
    writer.writerow([])

    writer.writerow(["KEY METRICS"])
    writer.writerow(["Metric", "Value"])
    writer.writerow(["Space utilization", analytics.get("space", {}).get("utilization_pct", 0)])
    writer.writerow(["Used units", analytics.get("space", {}).get("used", 0)])
    writer.writerow(["Capacity units", analytics.get("space", {}).get("capacity", 0)])
    writer.writerow(["Placement compliance", intelligence.get("placement_compliance_pct", 0)])
    writer.writerow(["Relocation candidates", intelligence.get("relocation_candidate_count", 0)])
    writer.writerow(["Reorder products", analytics.get("reorder_product_count", 0)])
    writer.writerow(["30-day turnover estimate", analytics.get("turnover_30d_estimate", 0)])
    writer.writerow(["Average travel rank", analytics.get("average_travel_rank", 0)])
    writer.writerow(["Receiving units", intelligence.get("receiving_units", 0)])
    writer.writerow([])

    writer.writerow(["FINANCIAL SUMMARY"])
    writer.writerow(["Current stock purchase value", financials.get("stock_purchase_value", 0)])
    writer.writerow(["Current stock expected sales", financials.get("stock_selling_value", 0)])
    writer.writerow(["Current stock potential profit", financials.get("potential_stock_profit", 0)])
    writer.writerow(["Potential margin %", financials.get("potential_margin_percent", 0)])
    writer.writerow(["Recorded sales", financials.get("recorded_sales", 0)])
    writer.writerow(["Recorded cost", financials.get("recorded_cost", 0)])
    writer.writerow(["Recorded gross profit", financials.get("recorded_gross_profit", 0)])
    writer.writerow(["Recorded margin %", financials.get("recorded_margin_percent", 0)])
    writer.writerow([])

    writer.writerow(["RECOMMENDATIONS"])
    writer.writerow(
        [
            "Priority",
            "Category",
            "Recommendation",
            "Finding",
            "Required action",
            "Expected impact",
            "Affected",
        ]
    )
    for item in intelligence.get("recommendations", []):
        writer.writerow(
            [
                item.get("priority", ""),
                item.get("category", ""),
                item.get("title", ""),
                item.get("detail", ""),
                item.get("action", ""),
                item.get("impact", ""),
                item.get("affected", 0),
            ]
        )
    writer.writerow([])

    writer.writerow(["PROPOSED RELOCATION PLAN"])
    writer.writerow(["Box", "SKU", "Quantity", "From", "To", "Reason"])
    for item in intelligence.get("relocation_plan", []):
        writer.writerow(
            [
                item.get("unit_id", ""),
                item.get("sku", ""),
                item.get("quantity", 0),
                item.get("from_location", ""),
                item.get("to_location", ""),
                item.get("reason", ""),
            ]
        )
    writer.writerow([])

    writer.writerow(["LOCATION UTILIZATION"])
    writer.writerow(
        [
            "Location ID",
            "Current display address",
            "Zone",
            "Used",
            "Capacity",
            "Remaining",
            "Utilization %",
            "Distance rank",
            "ABC classes",
        ]
    )
    for item in analytics.get("locations", []):
        writer.writerow(
            [
                item.get("location_id", ""),
                item.get("display_name", ""),
                item.get("zone", ""),
                item.get("used", 0),
                item.get("capacity", 0),
                item.get("remaining", ""),
                item.get("utilization_pct", 0),
                item.get("travel_rank", 0),
                ", ".join(item.get("abc_classes", [])),
            ]
        )
    writer.writerow([])

    writer.writerow(["PRODUCT PLANNING"])
    writer.writerow(
        [
            "SKU",
            "Product",
            "Purchase price / box",
            "Selling price / box",
            "Profit / box",
            "Margin %",
            "ABC",
            "Available",
            "Shipped 30d",
            "Daily demand",
            "Safety stock",
            "Lead time days",
            "Reorder point",
            "Reorder now",
            "Fixed location",
        ]
    )
    for item in analytics.get("products", []):
        writer.writerow(
            [
                item.get("sku", ""),
                item.get("name", ""),
                item.get("purchase_price_per_box", 0),
                item.get("selling_price_per_box", 0),
                item.get("profit_per_box", 0),
                item.get("margin_percent", 0),
                item.get("abc_class", ""),
                item.get("available", 0),
                item.get("shipped_30d", 0),
                item.get("average_daily_demand", 0),
                item.get("safety_stock", 0),
                item.get("lead_time_days", 0),
                item.get("reorder_point", 0),
                "YES" if item.get("reorder_now") else "NO",
                item.get("fixed_location_id", ""),
            ]
        )
    return ("\ufeff" + output.getvalue()).encode("utf-8")


def build_warehouse_pdf(dashboard: dict) -> bytes:
    analytics = dashboard.get("analytics", {})
    intelligence = analytics.get("intelligence", {})
    settings = dashboard.get("settings", {})
    output = io.BytesIO()
    page_size = landscape(A4)
    document = SimpleDocTemplate(
        output,
        pagesize=page_size,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title="Smart Warehouse Intelligence Report",
        author="Smart Warehouse",
    )
    base = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=base["Title"],
        fontName=BOLD_FONT,
        fontSize=22,
        leading=26,
        textColor=colors.white,
        alignment=TA_LEFT,
        spaceAfter=0,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=base["Normal"],
        fontName=REGULAR_FONT,
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#DCE6FF"),
    )
    section_style = ParagraphStyle(
        "Section",
        parent=base["Heading2"],
        fontName=BOLD_FONT,
        fontSize=14,
        leading=18,
        textColor=NAVY,
        spaceBefore=5 * mm,
        spaceAfter=2.5 * mm,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=base["BodyText"],
        fontName=REGULAR_FONT,
        fontSize=8.2,
        leading=11,
        textColor=INK,
    )
    small_style = ParagraphStyle(
        "Small",
        parent=body_style,
        fontSize=7.2,
        leading=9.3,
    )
    muted_style = ParagraphStyle(
        "Muted",
        parent=body_style,
        textColor=MUTED,
    )
    center_style = ParagraphStyle(
        "Center",
        parent=body_style,
        alignment=TA_CENTER,
    )
    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=body_style,
        fontName=BOLD_FONT,
        textColor=colors.white,
        alignment=TA_LEFT,
    )
    table_header_center_style = ParagraphStyle(
        "TableHeaderCenter",
        parent=table_header_style,
        alignment=TA_CENTER,
    )
    score_style = ParagraphStyle(
        "Score",
        parent=base["Heading1"],
        fontName=BOLD_FONT,
        fontSize=28,
        leading=30,
        textColor=BLUE,
        alignment=TA_CENTER,
    )

    def footer(canvas, doc):
        canvas.saveState()
        width, _height = page_size
        canvas.setStrokeColor(LINE)
        canvas.line(14 * mm, 10 * mm, width - 14 * mm, 10 * mm)
        canvas.setFont(REGULAR_FONT, 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(14 * mm, 6.5 * mm, "Smart Warehouse Intelligence")
        canvas.drawRightString(
            width - 14 * mm,
            6.5 * mm,
            f"Page {doc.page}",
        )
        canvas.restoreState()

    story = []
    generated_at = dashboard.get("generated_at", "")
    try:
        generated_label = datetime.fromisoformat(
            generated_at.replace("Z", "+00:00")
        ).strftime("%d %b %Y - %H:%M UTC")
    except (TypeError, ValueError):
        generated_label = generated_at

    header_left = [
        _paragraph("SMART WAREHOUSE", subtitle_style),
        _paragraph("Warehouse Intelligence Report", title_style),
        _paragraph(
            f"{settings.get('warehouse_name', 'Warehouse')} | Generated {generated_label}",
            subtitle_style,
        ),
    ]
    header_right = _paragraph(
        (
            f"<b>{_text(intelligence.get('grade', ''))}</b><br/>"
            f"Optimization score: {_number(intelligence.get('score', 0))}/100"
        ),
        ParagraphStyle(
            "HeaderRight",
            parent=subtitle_style,
            fontSize=10,
            leading=15,
            alignment=TA_CENTER,
            textColor=colors.white,
        ),
    )
    header = Table(
        [[header_left, header_right]],
        colWidths=[210 * mm, 50 * mm],
        hAlign="LEFT",
    )
    header.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 7 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7 * mm),
                ("LINEBEFORE", (1, 0), (1, 0), 0.6, colors.HexColor("#4867A9")),
            ]
        )
    )
    story.extend([header, Spacer(1, 5 * mm)])

    score = Table(
        [
            [
                _paragraph(
                    f"<b>{_number(intelligence.get('score', 0))}</b><br/><font size='8'>OVERALL SCORE</font>",
                    score_style,
                ),
                _paragraph(
                    (
                        f"<b>{_text(intelligence.get('strategy_title', ''))}</b><br/>"
                        f"{_text(intelligence.get('strategy_description', ''))}<br/><br/>"
                        f"<font color='#68758A'>{_text(intelligence.get('settings_impact_message', ''))}</font>"
                    ),
                    body_style,
                ),
            ]
        ],
        colWidths=[38 * mm, 222 * mm],
    )
    score.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), PALE_BLUE),
                ("BACKGROUND", (1, 0), (1, 0), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.7, LINE),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, LINE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 4 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm),
            ]
        )
    )
    story.append(score)
    story.append(_paragraph("Executive KPIs", section_style))

    subscores = intelligence.get("subscores", {})
    kpi_cells = [
        (
            "SPACE UTILIZATION",
            f"{_number(analytics.get('space', {}).get('utilization_pct', 0))}%",
            f"{_number(analytics.get('space', {}).get('used', 0))} of {_number(analytics.get('space', {}).get('capacity', 0))} units",
        ),
        (
            "PLACEMENT COMPLIANCE",
            f"{_number(intelligence.get('placement_compliance_pct', 0))}%",
            f"{_number(intelligence.get('relocation_candidate_count', 0))} proposed moves",
        ),
        (
            "INVENTORY HEALTH",
            f"{_number(subscores.get('inventory', 0))}/100",
            f"{_number(analytics.get('reorder_product_count', 0))} reorder alerts",
        ),
        (
            "TRAVEL RANK",
            _number(analytics.get("average_travel_rank", 0)),
            "Lower means closer to the gate",
        ),
    ]
    kpi_table = Table(
        [
            [
                _paragraph(
                    f"<font color='#68758A' size='7'>{title}</font><br/>"
                    f"<font color='#14233A' size='16'><b>{value}</b></font><br/>"
                    f"<font color='#68758A' size='7'>{detail}</font>",
                    body_style,
                )
                for title, value, detail in kpi_cells
            ]
        ],
        colWidths=[65 * mm] * 4,
    )
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFD")),
                ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, LINE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5 * mm),
            ]
        )
    )
    story.append(kpi_table)

    story.append(_paragraph("Priority Recommendations", section_style))
    recommendation_rows = [
        [
            _paragraph("Priority", table_header_center_style),
            _paragraph("Recommendation", table_header_style),
            _paragraph("Required action", table_header_style),
            _paragraph("Expected impact", table_header_style),
        ]
    ]
    for item in intelligence.get("recommendations", [])[:8]:
        recommendation_rows.append(
            [
                _paragraph(item.get("priority", ""), center_style),
                _paragraph(
                    f"<b>{item.get('title', '')}</b><br/>{item.get('detail', '')}",
                    small_style,
                ),
                _paragraph(item.get("action", ""), small_style),
                _paragraph(item.get("impact", ""), small_style),
            ]
        )
    recommendations_table = Table(
        recommendation_rows,
        colWidths=[22 * mm, 78 * mm, 82 * mm, 78 * mm],
        repeatRows=1,
    )
    recommendations_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                ("INNERGRID", (0, 0), (-1, -1), 0.45, LINE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2.5 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2.5 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 2.2 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2 * mm),
            ]
        )
    )
    for row_index, item in enumerate(
        intelligence.get("recommendations", [])[:8],
        start=1,
    ):
        priority_color = {
            "HIGH": RED,
            "MEDIUM": AMBER,
            "LOW": GREEN,
        }.get(item.get("priority"), MUTED)
        recommendations_table.setStyle(
            TableStyle(
                [
                    ("TEXTCOLOR", (0, row_index), (0, row_index), priority_color),
                    ("FONTNAME", (0, row_index), (0, row_index), BOLD_FONT),
                    (
                        "BACKGROUND",
                        (0, row_index),
                        (-1, row_index),
                        colors.white if row_index % 2 else colors.HexColor("#F8FAFD"),
                    ),
                ]
            )
        )
    story.append(recommendations_table)
    story.append(PageBreak())

    story.append(_paragraph("Location Capacity and Placement", section_style))
    location_rows = [
        [
            _paragraph("Location", table_header_style),
            _paragraph("Used / Capacity", table_header_center_style),
            _paragraph("Utilization", table_header_center_style),
            _paragraph("Distance", table_header_center_style),
            _paragraph("ABC", table_header_center_style),
        ]
    ]
    for item in analytics.get("locations", [])[:30]:
        location_rows.append(
            [
                _paragraph(
                    f"<b>{item.get('display_name', '')}</b><br/><font color='#68758A'>{item.get('location_id', '')}</font>",
                    small_style,
                ),
                _paragraph(
                    f"{_number(item.get('used', 0))} / {_number(item.get('capacity', 0))}",
                    center_style,
                ),
                _paragraph(
                    f"{_number(item.get('utilization_pct', 0))}%",
                    center_style,
                ),
                _paragraph(f"#{_number(item.get('travel_rank', 0))}", center_style),
                _paragraph(", ".join(item.get("abc_classes", [])), center_style),
            ]
        )
    locations_table = Table(
        location_rows,
        colWidths=[100 * mm, 45 * mm, 40 * mm, 35 * mm, 40 * mm],
        repeatRows=1,
    )
    locations_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                ("INNERGRID", (0, 0), (-1, -1), 0.45, LINE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2.5 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2.5 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2 * mm),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE_BLUE]),
            ]
        )
    )
    story.append(locations_table)

    relocation_plan = intelligence.get("relocation_plan", [])
    if relocation_plan:
        story.append(_paragraph("Proposed Relocation Plan", section_style))
        move_rows = [
            [
                _paragraph("Box", table_header_style),
                _paragraph("Product", table_header_style),
                _paragraph("From", table_header_style),
                _paragraph("Recommended location", table_header_style),
                _paragraph("Reason", table_header_style),
            ]
        ]
        for item in relocation_plan[:30]:
            move_rows.append(
                [
                    _paragraph(item.get("unit_id", ""), small_style),
                    _paragraph(item.get("sku", ""), small_style),
                    _paragraph(item.get("from_location", ""), small_style),
                    _paragraph(item.get("to_location", "") or "Capacity/setup required", small_style),
                    _paragraph(item.get("reason", ""), small_style),
                ]
            )
        move_table = Table(
            move_rows,
            colWidths=[42 * mm, 35 * mm, 55 * mm, 60 * mm, 68 * mm],
            repeatRows=1,
        )
        move_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), BLUE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                    ("INNERGRID", (0, 0), (-1, -1), 0.45, LINE),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 2.2 * mm),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 2.2 * mm),
                    ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2 * mm),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE_BLUE]),
                ]
            )
        )
        story.append(move_table)

    story.append(PageBreak())
    story.append(_paragraph("Product Planning", section_style))
    product_rows = [
        [
            _paragraph("Product", table_header_style),
            _paragraph("ABC", table_header_center_style),
            _paragraph("Available", table_header_center_style),
            _paragraph("30d Out", table_header_center_style),
            _paragraph("Reorder Point", table_header_center_style),
            _paragraph("Lead Time", table_header_center_style),
            _paragraph("Action", table_header_center_style),
        ]
    ]
    for item in analytics.get("products", [])[:40]:
        product_rows.append(
            [
                _paragraph(
                    f"<b>{item.get('sku', '')}</b><br/>{item.get('name', '')}",
                    small_style,
                ),
                _paragraph(item.get("abc_class", "C"), center_style),
                _paragraph(_number(item.get("available", 0)), center_style),
                _paragraph(_number(item.get("shipped_30d", 0)), center_style),
                _paragraph(_number(item.get("reorder_point", 0)), center_style),
                _paragraph(f"{_number(item.get('lead_time_days', 0))} days", center_style),
                _paragraph("REORDER" if item.get("reorder_now") else "HEALTHY", center_style),
            ]
        )
    product_table = Table(
        product_rows,
        colWidths=[83 * mm, 24 * mm, 34 * mm, 34 * mm, 38 * mm, 30 * mm, 35 * mm],
        repeatRows=1,
    )
    product_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                ("INNERGRID", (0, 0), (-1, -1), 0.45, LINE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2.4 * mm),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2.4 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2 * mm),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE_GREEN]),
            ]
        )
    )
    story.append(product_table)
    story.append(Spacer(1, 4 * mm))
    story.append(
        _paragraph(
            (
                "Planning note: reorder points and turnover are operational estimates based on "
                f"the most recent {analytics.get('demand_window_days', 30)} day(s) of retained "
                "Box Out history. Confirm supplier constraints before placing purchase orders."
            ),
            muted_style,
        )
    )

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return output.getvalue()
