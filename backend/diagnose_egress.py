import sys
from pathlib import Path
backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from app.database import engine
from sqlalchemy import text

with engine.connect() as conn:
    print("=== 1. POSTGRES TABLE & TOAST STORAGE SIZES ===")
    sql_tables = """
    SELECT 
        relname AS table_name,
        pg_size_pretty(pg_total_relation_size(relid)) AS total_size,
        pg_size_pretty(pg_relation_size(relid)) AS table_size,
        pg_size_pretty(pg_total_relation_size(relid) - pg_relation_size(relid)) AS toast_and_indexes
    FROM pg_catalog.pg_statio_user_tables
    ORDER BY pg_total_relation_size(relid) DESC
    LIMIT 15;
    """
    for row in conn.execute(text(sql_tables)).fetchall():
        print(f"Table: {row[0]:<25} | Total: {row[1]:<10} | Table Only: {row[2]:<10} | Toast & Indexes: {row[3]:<10}")

    print("\n=== 2. COLUMN DATA SIZE FOR IMAGE / FILE COLUMNS ===")
    queries = [
        ("employees", "profile_photo_url"),
        ("employees", "profile_photo_base64_backup"),
        ("employee_documents", "file_url"),
        ("employee_documents", "file_base64_backup"),
        ("expenses", "receipt_url"),
        ("expenses", "receipt_base64_backup"),
    ]
    for table, col in queries:
        try:
            res = conn.execute(text(f"""
                SELECT 
                    count(*),
                    coalesce(sum(octet_length({col})), 0) as total_bytes,
                    coalesce(max(octet_length({col})), 0) as max_bytes,
                    coalesce(avg(octet_length({col})), 0) as avg_bytes
                FROM {table}
                WHERE {col} IS NOT NULL
            """)).fetchone()
            total_mb = res[1] / (1024 * 1024)
            max_mb = res[2] / (1024 * 1024)
            avg_kb = res[3] / 1024
            print(f"{table}.{col:<28}: Count={res[0]:<3} | Total={total_mb:.2f} MB | Max={max_mb:.2f} MB | Avg={avg_kb:.1f} KB")
        except Exception as e:
            print(f"Error measuring {table}.{col}: {e}")

    print("\n=== 3. CHECK PG_STAT_STATEMENTS (TOP QUERIES BY CALLS OR EXECUTION) ===")
    try:
        sql_stats = """
        SELECT 
            calls,
            round(total_exec_time::numeric, 2) AS total_time_ms,
            rows,
            substring(query, 1, 100) AS short_query
        FROM pg_stat_statements
        ORDER BY calls DESC
        LIMIT 10;
        """
        stats = conn.execute(text(sql_stats)).fetchall()
        for s in stats:
            print(f"Calls: {s[0]:<6} | Rows: {s[2]:<8} | Time: {s[1]:<10} ms | Query: {s[3]}...")
    except Exception as e:
        print("pg_stat_statements note:", e)

