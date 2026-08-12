import sys
import os
from sqlalchemy import text

# Add current path to import app modules
sys.path.append(os.path.abspath(os.path.dirname(__file__) + "/apps/api"))

from app.database import get_db

db = next(get_db())

print("--- Total Records in cenario_ajuste_rede ---")
res = db.execute(text("SELECT COUNT(*) FROM cenario_ajuste_rede")).scalar()
print("Total rows:", res)

print("\n--- Distinct Redes and Row Counts ---")
query = text("SELECT rede, COUNT(*) as count FROM cenario_ajuste_rede GROUP BY rede ORDER BY count DESC")
rows = db.execute(query).all()
for r in rows:
    print(f"- {r.rede}: {r.count} rows")

print("\n--- Distinct Redes for month = 5 (Mai) ---")
query_may = text("SELECT rede, COUNT(*) as count FROM cenario_ajuste_rede WHERE mes = 5 GROUP BY rede ORDER BY count DESC")
rows_may = db.execute(query_may).all()
for r in rows_may:
    print(f"- {r.rede}: {r.count} rows")

db.close()
