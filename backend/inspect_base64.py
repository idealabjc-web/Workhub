import sys
from pathlib import Path
backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from app.database import engine
from sqlalchemy import text

candidates = [
    ("employees", "profile_photo_url"),
    ("employee_documents", "file_url"),
    ("expenses", "receipt_url"),
    ("moments", "image_url"),
    ("hr_documents", "file_url"),
]

with engine.connect() as conn:
    print("=== BASE64 INSPECTION REPORT ===")
    for table, col in candidates:
        try:
            total = conn.execute(text(f"SELECT count(*) FROM {table}")).scalar()
            not_null = conn.execute(text(f"SELECT count(*) FROM {table} WHERE {col} IS NOT NULL")).scalar()
            base64_count = conn.execute(text(f"""
                SELECT count(*) FROM {table} 
                WHERE {col} IS NOT NULL 
                AND ({col} LIKE 'data:%' OR LENGTH({col}) > 300)
            """)).scalar()
            print(f"\nTable: {table} -> Column: {col}")
            print(f"  Total records: {total}")
            print(f"  Non-null records: {not_null}")
            print(f"  Likely base64 records: {base64_count}")
            
            sample = conn.execute(text(f"""
                SELECT id, {col} FROM {table} 
                WHERE {col} IS NOT NULL 
                AND ({col} LIKE 'data:%' OR LENGTH({col}) > 300)
                LIMIT 1
            """)).fetchone()
            if sample:
                val = str(sample[1])
                print(f"  Sample [id={sample[0]}]: {val[:80]}... (total length: {len(val)})")
        except Exception as e:
            print(f"Error checking {table}.{col}: {e}")

