import sys
import os
from sqlalchemy import text

sys.path.append(os.path.abspath(r"c:\Users\admin.lucas\Documents\consenso_demanda\apps\api"))

from app.database import get_db

db = next(get_db())

print("--- Distinct indicators and measures in cenario_ajuste_divisional ---")
res = db.execute(text("""
    SELECT tipo_indicador, tipo_medida, COUNT(*) 
    FROM cenario_ajuste_divisional
    GROUP BY tipo_indicador, tipo_medida
""")).all()
for r in res:
    print(r)

db.close()
