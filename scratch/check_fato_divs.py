import sys
import os
from sqlalchemy import text

sys.path.append(os.path.abspath(os.path.dirname(__file__) + "/../apps/api"))

from app.database import get_db

db = next(get_db())

print("--- Checking dim_divisional table ---")
res = db.execute(text("SELECT id, nome FROM dim_divisional")).all()
for r in res:
    print(r)

print("\n--- Checking distinct divisionals in facts mapped to their names ---")
print("\n- Sell-in divisionals:")
res = db.execute(text("""
    SELECT d.nome, COUNT(*) 
    FROM fato_sellin f
    LEFT JOIN dim_divisional d ON f.divisional_id = d.id
    GROUP BY d.nome
""")).all()
for r in res:
    print(r)

print("\n- Sell-out divisionals:")
res = db.execute(text("""
    SELECT d.nome, COUNT(*) 
    FROM fato_sellout f
    LEFT JOIN dim_divisional d ON f.divisional_id = d.id
    GROUP BY d.nome
""")).all()
for r in res:
    print(r)

print("\n- Estoque divisionals:")
res = db.execute(text("""
    SELECT d.nome, COUNT(*) 
    FROM fato_estoque f
    LEFT JOIN dim_divisional d ON f.divisional_id = d.id
    GROUP BY d.nome
""")).all()
for r in res:
    print(r)

db.close()
