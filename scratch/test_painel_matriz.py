import sys
import os
from uuid import UUID

sys.path.append(os.path.abspath(os.path.dirname(__file__) + "/../apps/api"))

from app.database import get_db
from app.services.painel import montar_painel_matriz

db = next(get_db())

cenario_id = UUID('C00553C2-2125-4304-A257-3F5148D32A77')

res = montar_painel_matriz(
    db,
    cenario_id,
    divisional="REDES",
    medida="sellout",
    unidade="qtde",
    ano=2026
)

print("--- Absolute Value Rows ---")
for r in res['value_rows']:
    label = r['label']
    total_val = r['cells'].get('total', {}).get('formatted_value', 'N/A')
    ytd_val = r['cells'].get('ytd', {}).get('formatted_value', 'N/A')
    ytg_val = r['cells'].get('ytg', {}).get('formatted_value', 'N/A')
    print(f"- {label} | Total: {total_val} | YTD: {ytd_val} | YTG: {ytg_val}")
    print("  Cells:", {k: v.get('formatted_value') for k, v in r['cells'].items() if k in ['jan', 'abr', 'mai', 'jun']})

db.close()
