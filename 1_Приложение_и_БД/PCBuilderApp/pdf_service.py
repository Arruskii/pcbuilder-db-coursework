"""
Сервис формирования PDF-документов на базе библиотеки ReportLab (ТЗ п. 5.6.3):
- Заказ-наряд / чек на сборку ПК для клиента и мастера;
- Аналитические отчёты администратора (продажи, популярные конфигурации, загрузка мастеров).
"""
from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func
from sqlalchemy.orm import Session

from models import (
    Category,
    Component,
    Employee,
    Order,
    OrderPosition,
    OrderStatus,
    Report,
    ReportType,
    RoleEmployee,
)

_FONTS_REGISTERED = False


def _ensure_cyrillic_fonts() -> None:
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    fonts_dir = Path("C:/Windows/Fonts")
    regular = fonts_dir / "arial.ttf"
    bold = fonts_dir / "arialbd.ttf"
    if not regular.exists():
        regular = fonts_dir / "times.ttf"
        bold = fonts_dir / "timesbd.ttf"
    pdfmetrics.registerFont(TTFont("CyrRegular", str(regular)))
    pdfmetrics.registerFont(TTFont("CyrBold", str(bold if bold.exists() else regular)))
    _FONTS_REGISTERED = True


def _styles():
    _ensure_cyrillic_fonts()
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "CyrTitle", parent=base["Normal"], fontName="CyrBold", fontSize=15, leading=20,
            textColor=colors.HexColor("#1B365D"), spaceAfter=6,
        ),
        "subtitle": ParagraphStyle(
            "CyrSub", parent=base["Normal"], fontName="CyrRegular", fontSize=10, leading=14,
            textColor=colors.HexColor("#4A5568"), spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "CyrH2", parent=base["Normal"], fontName="CyrBold", fontSize=12, leading=16,
            textColor=colors.HexColor("#1B365D"), spaceBefore=10, spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "CyrBody", parent=base["Normal"], fontName="CyrRegular", fontSize=10, leading=14,
            textColor=colors.HexColor("#1A202C"), spaceAfter=4,
        ),
        "cell": ParagraphStyle(
            "CyrCell", parent=base["Normal"], fontName="CyrRegular", fontSize=9, leading=11,
            textColor=colors.HexColor("#1A202C"),
        ),
        "cell_bold": ParagraphStyle(
            "CyrCellBold", parent=base["Normal"], fontName="CyrBold", fontSize=9, leading=11,
            textColor=colors.white,
        ),
    }


def _fmt_rub(val: int) -> str:
    return f"{val:,} ₽".replace(",", " ")


def generate_order_pdf(session: Session, order_id: int, output_path: str | Path) -> Path:
    """Формирует PDF заказ-наряда / чека на сборку ПК."""
    st = _styles()
    order: Optional[Order] = session.get(Order, order_id)
    if order is None:
        raise ValueError(f"Заказ ID={order_id} не найден.")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(out), pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
    )

    story = []
    story.append(Paragraph("ПРОГРАММНАЯ СИСТЕМА «СБОРКА КОМПЬЮТЕРОВ»", st["subtitle"]))
    story.append(Paragraph(f"ЗАКАЗ-НАРЯД (ЧЕК) № {order.order_number}", st["title"]))
    story.append(Paragraph(f"Дата формирования документа: {datetime.now().strftime('%d.%m.%Y %H:%M')}", st["subtitle"]))

    master_str = order.employee.full_name if order.employee else "Не назначен"
    started_str = order.started_at.strftime("%d.%m.%Y %H:%M") if order.started_at else "—"
    finished_str = order.finished_at.strftime("%d.%m.%Y %H:%M") if order.finished_at else "—"
    ready_str = order.ready_date.strftime("%d.%m.%Y") if order.ready_date else "—"

    meta_rows = [
        ["Заказчик (Клиент):", order.customer.full_name, "Дата оформления:", order.date.strftime("%d.%m.%Y")],
        ["Телефон / Email:", f"{order.customer.phone} / {order.customer.email}", "Статус заказа:", order.status.name],
        ["Мастер-сборщик:", master_str, "Дата готовности:", ready_str],
        ["Начало сборки:", started_str, "Окончание сборки:", finished_str],
    ]
    meta_table = Table(
        [[Paragraph(f"<b>{r[0]}</b>", st["cell"]), Paragraph(r[1], st["cell"]),
          Paragraph(f"<b>{r[2]}</b>", st["cell"]), Paragraph(r[3], st["cell"])] for r in meta_rows],
        colWidths=[34 * mm, 64 * mm, 34 * mm, 42 * mm],
    )
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F7FAFC")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 8 * mm))

    story.append(Paragraph("Спецификация комплектующих сборки ПК", st["h2"]))
    rows = [[
        Paragraph("№", st["cell_bold"]),
        Paragraph("Категория", st["cell_bold"]),
        Paragraph("Артикул", st["cell_bold"]),
        Paragraph("Наименование комплектующего", st["cell_bold"]),
        Paragraph("Кол-во", st["cell_bold"]),
        Paragraph("Цена", st["cell_bold"]),
        Paragraph("Сумма", st["cell_bold"]),
    ]]
    for idx, pos in enumerate(order.positions, start=1):
        comp = pos.component
        rows.append([
            Paragraph(str(idx), st["cell"]),
            Paragraph(comp.primary_category_name, st["cell"]),
            Paragraph(comp.article, st["cell"]),
            Paragraph(comp.name, st["cell"]),
            Paragraph(str(pos.quantity), st["cell"]),
            Paragraph(_fmt_rub(pos.price), st["cell"]),
            Paragraph(_fmt_rub(pos.price * pos.quantity), st["cell"]),
        ])
    rows.append([
        "", "", "", Paragraph("<b>ИТОГО К ОПЛАТЕ:</b>", st["cell"]), "", "",
        Paragraph(f"<b>{_fmt_rub(order.amount)}</b>", st["cell"]),
    ])

    spec_table = Table(rows, colWidths=[9 * mm, 28 * mm, 25 * mm, 58 * mm, 13 * mm, 20 * mm, 21 * mm])
    spec_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B365D")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F8FAFC")]),
        ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EDF2F7")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(spec_table)
    story.append(Spacer(1, 6 * mm))

    if order.master_comment:
        story.append(Paragraph("Примечание мастера-сборщика:", st["h2"]))
        story.append(Paragraph(order.master_comment, st["body"]))

    story.append(Spacer(1, 10 * mm))
    sign_table = Table([
        [Paragraph("Мастер-сборщик: ________________________", st["body"]),
         Paragraph("Заказчик: ________________________", st["body"])],
        [Paragraph(f"({master_str})", st["subtitle"]),
         Paragraph(f"({order.customer.full_name})", st["subtitle"])],
    ], colWidths=[87 * mm, 87 * mm])
    story.append(sign_table)

    doc.build(story)
    return out


def generate_report_pdf(
    session: Session,
    report_type_id: int,
    employee: Employee,
    output_path: str | Path,
) -> tuple[Path, Report]:
    """Формирует аналитический PDF-отчёт (ReportLab) и фиксирует запись в таблице report."""
    st = _styles()
    rtype: Optional[ReportType] = session.get(ReportType, report_type_id)
    if rtype is None:
        raise ValueError(f"Тип отчёта ID={report_type_id} не найден.")

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(out), pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
    )

    story = []
    story.append(Paragraph("ПРОГРАММНАЯ СИСТЕМА «СБОРКА КОМПЬЮТЕРОВ» (RU.TUSUR.2442009-01)", st["subtitle"]))
    story.append(Paragraph(rtype.name.upper(), st["title"]))
    story.append(Paragraph(
        f"Сформировал: {employee.full_name} ({employee.role.name}) | Дата: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
        st["subtitle"],
    ))

    if "продаж" in rtype.name.lower():
        orders = session.query(Order).all()
        total_sum = sum(o.amount for o in orders)
        avg_sum = int(total_sum / len(orders)) if orders else 0
        story.append(Paragraph(
            f"Всего заказов в базе: <b>{len(orders)}</b> | Общая выручка: <b>{_fmt_rub(total_sum)}</b> | "
            f"Средний чек сборки: <b>{_fmt_rub(avg_sum)}</b>",
            st["body"],
        ))
        story.append(Spacer(1, 4 * mm))
        rows = [[
            Paragraph("Статус заказа", st["cell_bold"]),
            Paragraph("Кол-во заказов", st["cell_bold"]),
            Paragraph("Сумма заказов", st["cell_bold"]),
            Paragraph("Средний чек", st["cell_bold"]),
        ]]
        for status in session.query(OrderStatus).order_by(OrderStatus.id_order_status).all():
            st_orders = [o for o in orders if o.order_status_id == status.id_order_status]
            s_sum = sum(o.amount for o in st_orders)
            s_avg = int(s_sum / len(st_orders)) if st_orders else 0
            rows.append([
                Paragraph(status.name, st["cell"]),
                Paragraph(str(len(st_orders)), st["cell"]),
                Paragraph(_fmt_rub(s_sum), st["cell"]),
                Paragraph(_fmt_rub(s_avg), st["cell"]),
            ])
        tbl = Table(rows, colWidths=[54 * mm, 35 * mm, 45 * mm, 40 * mm])

    elif "конфигурац" in rtype.name.lower():
        story.append(Paragraph("Рейтинг наиболее востребованных комплектующих в заказах на сборку ПК:", st["body"]))
        story.append(Spacer(1, 4 * mm))
        agg = (
            session.query(
                Component.article,
                Component.name,
                func.sum(OrderPosition.quantity).label("qty"),
                func.sum(OrderPosition.quantity * OrderPosition.price).label("sales"),
            )
            .join(OrderPosition, OrderPosition.component_id == Component.id_component)
            .group_by(Component.id_component, Component.article, Component.name)
            .order_by(func.sum(OrderPosition.quantity).desc(), func.sum(OrderPosition.quantity * OrderPosition.price).desc())
            .all()
        )
        rows = [[
            Paragraph("Артикул", st["cell_bold"]),
            Paragraph("Наименование комплектующего", st["cell_bold"]),
            Paragraph("Использовано (шт.)", st["cell_bold"]),
            Paragraph("Сумма продаж", st["cell_bold"]),
        ]]
        for art, name, qty, sales in agg:
            rows.append([
                Paragraph(str(art), st["cell"]),
                Paragraph(str(name), st["cell"]),
                Paragraph(str(int(qty)), st["cell"]),
                Paragraph(_fmt_rub(int(sales)), st["cell"]),
            ])
        tbl = Table(rows, colWidths=[32 * mm, 76 * mm, 32 * mm, 34 * mm])

    else:
        story.append(Paragraph("Распределение заказов на сборку по мастерам-сборщикам:", st["body"]))
        story.append(Spacer(1, 4 * mm))
        masters = (
            session.query(Employee)
            .join(RoleEmployee)
            .filter(RoleEmployee.name == "Мастер-сборщик")
            .all()
        )
        rows = [[
            Paragraph("Мастер-сборщик", st["cell_bold"]),
            Paragraph("Специализация", st["cell_bold"]),
            Paragraph("Всего", st["cell_bold"]),
            Paragraph("В работе", st["cell_bold"]),
            Paragraph("Готово", st["cell_bold"]),
            Paragraph("Сумма", st["cell_bold"]),
        ]]
        for m in masters:
            m_orders = session.query(Order).filter(Order.employee_id == m.id_employee).all()
            in_work = sum(1 for o in m_orders if o.status.name in ("В сборке", "Тестирование"))
            done = sum(1 for o in m_orders if o.status.name in ("Готов", "Выдан"))
            m_sum = sum(o.amount for o in m_orders)
            rows.append([
                Paragraph(m.full_name, st["cell"]),
                Paragraph(m.specialization or "—", st["cell"]),
                Paragraph(str(len(m_orders)), st["cell"]),
                Paragraph(str(in_work), st["cell"]),
                Paragraph(str(done), st["cell"]),
                Paragraph(_fmt_rub(m_sum), st["cell"]),
            ])
        tbl = Table(rows, colWidths=[40 * mm, 54 * mm, 16 * mm, 18 * mm, 18 * mm, 28 * mm])

    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B365D")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(tbl)
    doc.build(story)

    rep = Report(report_type_id=rtype.id_report_type, creation_date=date.today(), employee_id=employee.id_employee)
    session.add(rep)
    session.commit()
    return out, rep
