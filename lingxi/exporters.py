from __future__ import annotations

import csv
from pathlib import Path


def export_text(path: str | Path, text: str) -> None:
    Path(path).write_text(text, encoding="utf-8-sig")


def export_table_csv(path: str | Path, rows: list[list[str]]) -> None:
    with Path(path).open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerows(rows)


def export_table_excel(path: str | Path, rows: list[list[str]], sheet_name: str = "识别结果") -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError as exc:
        raise RuntimeError("未安装 Excel 导出组件 openpyxl，请重新运行安装程序。") from exc
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_name[:31] or "识别结果"
    for row_index, row in enumerate(rows, 1):
        for column_index, value in enumerate(row, 1):
            cell = sheet.cell(row_index, column_index, str(value))
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if row_index == 1:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="177F6B")
    for column_cells in sheet.columns:
        values = [len(str(cell.value or "")) for cell in column_cells]
        width = min(max(max(values, default=10) + 2, 10), 48)
        sheet.column_dimensions[column_cells[0].column_letter].width = width
    sheet.freeze_panes = "A2"
    workbook.save(path)
