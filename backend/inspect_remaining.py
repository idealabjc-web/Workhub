import sys
from pathlib import Path
backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from app.database import engine
from sqlalchemy import text

with engine.connect() as conn:
    rows = conn.execute(text("SELECT id, receipt_url FROM expenses WHERE receipt_url LIKE 'data:%'")).fetchall()
    print(f"Remaining base64 expenses: {len(rows)}")
    for r in rows:
        val = r[1]
        print(f"ID: {r[0]} | Len: {len(val)} | Prefix: {val[:40]} | Suffix: {val[-20:]}")

