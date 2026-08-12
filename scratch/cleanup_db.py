import sys
import os
from sqlalchemy import text

sys.path.append(os.path.abspath(r"c:\Users\admin.lucas\Documents\consenso_demanda\apps\api"))

from app.database import get_db

db = next(get_db())

target_import_id = "6dbaebdb-3f5d-4d07-8ff3-f025b347904f"

print(f"--- Cleaning up duplicate imports, keeping only: {target_import_id} ---")

tables_with_import = [
    "fato_sellin", "fato_sellout", "fato_estoque", "fato_positivacao",
    "parametro_phase", "parametro_base_im"
]

for t in tables_with_import:
    try:
        deleted = db.execute(text(f"DELETE FROM {t} WHERE importacao_id IS NULL OR importacao_id != :imp_id"), {"imp_id": target_import_id}).rowcount
        print(f"- Deleted from {t}: {deleted} rows")
    except Exception as e:
        print(f"- Error deleting from {t}: {e}")

# Delete old records from importacao_erro and importacao_arquivo
try:
    deleted_err = db.execute(text("DELETE FROM importacao_erro WHERE importacao_id != :imp_id"), {"imp_id": target_import_id}).rowcount
    print(f"- Deleted from importacao_erro: {deleted_err} rows")
    deleted_imp = db.execute(text("DELETE FROM importacao_arquivo WHERE id != :imp_id"), {"imp_id": target_import_id}).rowcount
    print(f"- Deleted from importacao_arquivo: {deleted_imp} rows")
except Exception as e:
    print(f"- Error deleting from import logs: {e}")

db.commit()
db.close()
print("--- Cleanup complete ---")
