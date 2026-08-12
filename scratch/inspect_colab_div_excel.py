import sys
import os
from openpyxl import load_workbook
from collections import Counter

xlsx_path = r"c:\Users\admin.lucas\Documents\consenso_demanda\Prévia Orçamento 2026 - Mai.26 (Final).xlsx"

print("Loading workbook...")
wb = load_workbook(xlsx_path, read_only=True, data_only=True)
ws = wb["Colaborativa Divisionais"]

print("Analyzing types and measures:")
types = Counter()
measures = Counter()
divisionals = Counter()

for row_idx, row in enumerate(ws.iter_rows(min_row=3, values_only=True), start=3):
    tipo = row[1]
    medida = row[2]
    divisional = row[6]
    types[tipo] += 1
    measures[medida] += 1
    divisionals[divisional] += 1
    if row_idx < 15:
        print(f"Row {row_idx}: Tipo={tipo}, Medida={medida}, Div={divisional}, SKU={row[8]}")

print("\nTypes:")
for k, v in types.items():
    print(f"- {k}: {v}")

print("\nMeasures:")
for k, v in measures.items():
    print(f"- {k}: {v}")

print("\nDivisionals:")
for k, v in divisionals.items():
    print(f"- {k}: {v}")

wb.close()
