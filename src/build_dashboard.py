"""Собирает dashboard/fraud_dashboard.xlsx. Запускать после ноутбуков 01 и 03."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.data import DASHBOARD, PROCESSED

BLUE = "257DE0"
HEAD = PatternFill("solid", fgColor="0E3D7E")
CARD = PatternFill("solid", fgColor="EEF5FD")
PCT, USD, INT = "0.00%", "$#,##0", "#,##0"


def write_table(ws, df, row, col, formats):
    """Пишет таблицу с шапкой и возвращает номер последней строки."""
    for j, name in enumerate(df.columns):
        c = ws.cell(row, col + j, name)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for i, value in enumerate(df.iloc[:, j].tolist(), start=1):
            cell = ws.cell(row + i, col + j, value)
            if name in formats:
                cell.number_format = formats[name]
    return row + len(df)


def style_chart(ch, title, fmt, width, height):
    ch.title, ch.legend = title, None
    ch.title.overlay = False
    ch.width, ch.height = width, height
    ch.y_axis.number_format = fmt
    ch.y_axis.majorGridlines.spPr = GraphicalProperties(ln=LineProperties(solidFill="E7E7E7"))
    ch.x_axis.delete = ch.y_axis.delete = False


def chart(kind, ws, col, first, last, title, fmt, width=16, height=7.5, horizontal=False):
    """График по столбцу col листа с данными, подписи берутся из соседнего левого блока."""
    ch = kind()
    ch.add_data(Reference(ws, min_col=col[1], min_row=first, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=col[0], min_row=first + 1, max_row=last))
    style_chart(ch, title, fmt, width, height)
    s = ch.series[0]
    if kind is BarChart:
        ch.gapWidth = 50
        s.graphicalProperties.solidFill = BLUE
        if horizontal:
            ch.type = "bar"
            ch.x_axis.scaling.orientation = "maxMin"
            # Значения подписаны у столбцов, поэтому ось и сетка не нужны
            ch.y_axis.delete, ch.y_axis.majorGridlines = True, None
            s.dLbls = DataLabelList(showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False)
            s.dLbls.numFmt = "0.00%" if "%" in fmt else fmt
    else:
        s.graphicalProperties.line.solidFill = BLUE
        s.graphicalProperties.line.width = 28000
        s.smooth = False
    return ch


def summary(df, key, label):
    g = df.groupby(key, observed=True).agg(ops=("amt", "size"), fraud=("is_fraud", "sum"), loss=("loss", "sum")).reset_index()
    g.columns = [label, "Операций", "Мошеннических", "Потери"]
    return g


def add_share(ws, row_first, row_last, col):
    """Столбец «Доля» формулой, чтобы пересчитывался вместе с данными."""
    ws.cell(row_first - 1, col, "Доля мошенничества")
    ws.cell(row_first - 1, col).font, ws.cell(row_first - 1, col).fill = Font(bold=True, color="FFFFFF"), HEAD
    ws.cell(row_first - 1, col).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    n, f = get_column_letter(col - 3), get_column_letter(col - 2)
    for r in range(row_first, row_last + 1):
        ws.cell(r, col, f"={f}{r}/{n}{r}").number_format = PCT


def main():
    df = pd.read_parquet(PROCESSED / "transactions.parquet", columns=["ts", "category", "state", "hour", "weekday", "amt", "is_fraud"])
    scored = pd.read_parquet(PROCESSED / "scored_test.parquet")
    df["loss"] = df["amt"] * df["is_fraud"]
    df["month"] = df["ts"].dt.strftime("%Y-%m")

    wb = Workbook()
    over, risk, check, data = wb.active, wb.create_sheet("Риск"), wb.create_sheet("На проверку"), wb.create_sheet("Данные")
    over.title = "Обзор"
    for ws in (over, risk, check):
        ws.sheet_view.showGridLines = False

    # --- Данные: четыре таблицы рядом, по 5 столбцов и пустой промежуток
    formats = {"Операций": INT, "Мошеннических": INT, "Потери": USD}
    tables = [
        summary(df, "month", "Месяц"),
        summary(df, "category", "Категория").sort_values("Потери", ascending=False),
        summary(df, "hour", "Час"),
        summary(df, "state", "Штат").sort_values("Потери", ascending=False),
    ]
    pos = []
    for i, t in enumerate(tables):
        col = 1 + i * 6
        last = write_table(data, t, 1, col, formats)
        add_share(data, 2, last, col + 4)
        pos.append((col, last))
    turnover = df.groupby("month")["amt"].sum().reset_index()
    turnover.columns = ["Месяц", "Оборот"]
    t_last = write_table(data, turnover, 1, 25, {"Оборот": USD})
    for c in range(1, 27):
        data.column_dimensions[get_column_letter(c)].width = 15
    data.freeze_panes = "A2"
    (m, m_last), (c, c_last), (h, h_last), (s, s_last) = pos

    # --- Обзор
    over["A1"] = "Мошенничество с банковскими картами, 2019-2020"
    over["A1"].font = Font(size=18, bold=True)
    over["A2"] = "Синтетические данные Kaggle. Показатели считаются формулами по листу «Данные»."
    over["A2"].font = Font(color="666666")
    kpis = [
        ("Операций", f"=SUM(Данные!B2:B{m_last})", INT),
        ("Мошеннических", f"=SUM(Данные!C2:C{m_last})", INT),
        ("Доля мошенничества", "=C5/A5", PCT),
        ("Оборот", f"=SUM(Данные!Z2:Z{t_last})", USD),
        ("Потери", f"=SUM(Данные!D2:D{m_last})", USD),
        ("Потери от оборота", "=I5/G5", PCT),
    ]
    for i, (name, formula, fmt) in enumerate(kpis):
        col = 1 + i * 2
        for r, value, font in [(4, name, Font(color="666666")), (5, formula, Font(size=16, bold=True))]:
            over.merge_cells(start_row=r, start_column=col, end_row=r, end_column=col + 1)
            cell = over.cell(r, col, value)
            cell.font, cell.alignment = font, Alignment(horizontal="center", vertical="center")
            over.cell(r, col).fill = over.cell(r, col + 1).fill = CARD
        over.cell(5, col).number_format = fmt
    over.row_dimensions[5].height = 30
    for i in range(1, 13):
        over.column_dimensions[get_column_letter(i)].width = 12
    over.add_chart(chart(LineChart, data, (m, m + 3), 1, m_last, "Потери по месяцам", USD, 27.5, 7), "A7")
    over.add_chart(chart(BarChart, data, (c, c + 3), 1, c_last, "Потери по категориям", USD, 13.5, 9, True), "A22")
    over.add_chart(chart(BarChart, data, (h, h + 4), 1, h_last, "Доля мошенничества по часам", "0.0%", 13.5, 9), "G22")

    # --- Риск: тепловая карта и штаты
    risk["A1"] = "Где риск выше"
    risk["A1"].font = Font(size=18, bold=True)
    risk["A3"] = "Доля мошенничества: день недели и час"
    risk["A3"].font = Font(bold=True)
    heat = df.pivot_table(index="weekday", columns="hour", values="is_fraud", aggfunc="mean")
    heat.index = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    for j, hour in enumerate(heat.columns):
        risk.cell(4, 2 + j, int(hour)).alignment = Alignment(horizontal="center")
        risk.column_dimensions[get_column_letter(2 + j)].width = 6
    for i, (day, values) in enumerate(heat.iterrows()):
        risk.cell(5 + i, 1, day)
        for j, v in enumerate(values):
            risk.cell(5 + i, 2 + j, float(v)).number_format = "0.0%"
    risk.conditional_formatting.add("B5:Y11", ColorScaleRule(start_type="min", start_color="FFFFFF", end_type="max", end_color="519CED"))
    risk.add_chart(chart(BarChart, data, (c, c + 4), 1, c_last, "Доля мошенничества по категориям", "0.0%", 15, 9.5, True), "A14")
    risk.add_chart(chart(BarChart, data, (s, s + 3), 1, 16, "Потери по штатам, топ-15", USD, 15, 9.5, True), "N14")

    # --- На проверку: операции тестового периода с наибольшим риском
    top = scored.nlargest(200, "risk")
    top = pd.DataFrame({
        "Дата": top["ts"].dt.to_pydatetime(), "Карта (id)": top["card_id"], "Категория": top["category"].astype(str),
        "Магазин": top["merchant"].astype(str), "Штат": top["state"].astype(str), "Сумма": top["amt"],
        "Во сколько раз выше обычной": top["amt_ratio"], "Траты за 24 ч": top["amt_24h"], "Риск": top["risk"],
        "Факт": top["is_fraud"].map({1: "мошенничество", 0: "обычная"}),
    })
    check["A1"] = "200 самых подозрительных операций, июнь - декабрь 2020"
    check["A1"].font = Font(size=18, bold=True)
    check["A2"] = "«Риск» - оценка модели. «Факт» - разметка датасета, модель её не видела."
    check["A2"].font = Font(color="666666")
    last = write_table(check, top, 4, 1, {"Дата": "dd.mm.yyyy hh:mm", "Сумма": "$#,##0.00", "Во сколько раз выше обычной": "0.0", "Траты за 24 ч": USD, "Риск": "0.0%"})
    check.row_dimensions[4].height = 32
    check.conditional_formatting.add(f"F5:F{last}", DataBarRule(start_type="num", start_value=0, end_type="max", color="84B9F3"))
    check.auto_filter.ref = f"A4:J{last}"
    check.freeze_panes = "A5"
    for col, w in zip("ABCDEFGHIJ", [18, 11, 16, 34, 8, 13, 17, 13, 9, 16]):
        check.column_dimensions[col].width = w

    for ws in (over, risk, check):
        ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0 if ws is check else 1
        ws.sheet_properties.pageSetUpPr.fitToPage = True

    DASHBOARD.mkdir(exist_ok=True)
    wb.save(DASHBOARD / "fraud_dashboard.xlsx")
    print("Готово: dashboard/fraud_dashboard.xlsx")


if __name__ == "__main__":
    main()
