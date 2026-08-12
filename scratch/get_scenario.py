import sys
import os
from sqlalchemy import text

sys.path.append(os.path.abspath(os.path.dirname(__file__) + "/../apps/api"))

from app.database import get_db

db = next(get_db())

res = db.execute(text("SELECT id, nome, status FROM cenario")).all()
for r in res:
    print(r)

db.close()
