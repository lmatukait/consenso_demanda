import sys
import os
from sqlalchemy import text
from uuid import UUID

sys.path.append(os.path.abspath(os.path.dirname(__file__) + "/../apps/api"))

from app.database import get_db

db = next(get_db())

print("--- Total rows in cenario_ajuste_divisional ---")
count = db.execute(text("SELECT COUNT(*) FROM cenario_ajuste_divisional")).scalar()
print("Total rows:", count)

if count > 0:
    print("\n--- Distinct combinations ---")
    query = text("""
        SELECT tipo_indicador, tipo_medida, ano, COUNT(*) 
        FROM cenario_ajuste_divisional 
        GROUP BY tipo_indicador, tipo_medida, ano
    """)
    res = db.execute(query).all()
    for r in res:
        print(r)
else:
    print("Table is completely empty!")

db.close()
