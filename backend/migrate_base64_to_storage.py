import os
import sys
import re
import json
import base64
import hashlib
from pathlib import Path
import requests

backend_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(backend_dir))

from app.database import engine
from sqlalchemy import text

# Load environment or use defaults
SUPABASE_URL = os.getenv("SUPABASE_URL", "https://yfejfdczfmhgmlykkmct.supabase.co").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.getenv("SUPABASE_KEY")

MIME_TO_EXT = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/gif": "gif",
    "image/webp": "webp",
    "image/svg+xml": "svg",
    "application/pdf": "pdf",
    "text/plain": "txt",
}


def parse_data_uri(data_uri: str):
    """
    Parses a data URI like 'data:image/jpeg;base64,...' or raw base64.
    Returns (raw_bytes, mime_type, file_extension).
    """
    if not data_uri:
        return None, None, None

    data_uri = data_uri.strip()
    match = re.match(r"^data:([^;]+);base64,(.+)$", data_uri, re.DOTALL)
    if match:
        mime_type = match.group(1).lower()
        b64_str = match.group(2).strip()
    else:
        # Fallback for plain base64 without prefix
        mime_type = "image/jpeg"
        b64_str = data_uri

    try:
        file_bytes = base64.b64decode(b64_str)
    except Exception as e:
        print(f"Error decoding base64: {e}")
        return None, None, None

    ext = MIME_TO_EXT.get(mime_type, "bin")
    return file_bytes, mime_type, ext


def upload_to_supabase_storage(bucket: str, file_path: str, file_bytes: bytes, content_type: str) -> str:
    """
    Uploads raw bytes to Supabase Storage via REST API.
    Returns the public URL of the uploaded file.
    """
    if not SUPABASE_KEY:
        raise ValueError("SUPABASE_SERVICE_ROLE_KEY is required to upload files to storage.")

    url = f"{SUPABASE_URL}/storage/v1/object/{bucket}/{file_path}"
    headers = {
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "apikey": SUPABASE_KEY,
        "Content-Type": content_type,
        "x-upsert": "true",  # Safely allow idempotency without failing if already uploaded
    }

    resp = requests.post(url, headers=headers, data=file_bytes, timeout=30)
    if resp.status_code not in (200, 201):
        raise RuntimeError(f"Storage upload failed ({resp.status_code}): {resp.text}")

    # Construct public URL
    public_url = f"{SUPABASE_URL}/storage/v1/object/public/{bucket}/{file_path}"
    return public_url


def sanitize_filename(name: str) -> str:
    """Replaces spaces and invalid characters in filenames."""
    if not name:
        return "file"
    clean = re.sub(r"[^\w\-.]", "_", name)
    return clean[:50]


def migrate_all():
    if not SUPABASE_KEY:
        print("\n[ERROR] SUPABASE_SERVICE_ROLE_KEY is not set.")
        print("Please provide the key as an environment variable or argument.")
        return

    print("=" * 60)
    print("STARTING SAFE BASE64 -> SUPABASE STORAGE MIGRATION")
    print(f"Target Supabase URL: {SUPABASE_URL}")
    print("=" * 60)

    migration_log = []

    with engine.begin() as conn:
        # 1. EMPLOYEES: profile_photo_url
        print("\n--- [1/3] Migrating employees (profile_photo_url) ---")
        employees = conn.execute(
            text("SELECT id, email, profile_photo_url FROM employees WHERE profile_photo_url LIKE 'data:%'")
        ).fetchall()
        print(f"Found {len(employees)} employee profile photos to migrate.")

        for emp in employees:
            emp_id, email, photo_b64 = emp[0], emp[1], emp[2]
            try:
                file_bytes, mime, ext = parse_data_uri(photo_b64)
                if not file_bytes:
                    continue
                file_name = f"profile_{emp_id[:8]}.{ext}"
                public_url = upload_to_supabase_storage("profile-photos", file_name, file_bytes, mime)
                
                # Update main column (backup column profile_photo_base64_backup is preserved!)
                conn.execute(
                    text("UPDATE employees SET profile_photo_url = :url WHERE id = :id"),
                    {"url": public_url, "id": emp_id},
                )
                print(f"  [OK] Employee {email} -> {public_url}")
                migration_log.append({"table": "employees", "id": emp_id, "url": public_url, "status": "SUCCESS"})
            except Exception as e:
                print(f"  [FAIL] Employee {emp_id}: {e}")
                migration_log.append({"table": "employees", "id": emp_id, "error": str(e), "status": "FAILED"})

        # 2. EMPLOYEE DOCUMENTS: file_url
        print("\n--- [2/3] Migrating employee_documents (file_url) ---")
        docs = conn.execute(
            text("SELECT id, employee_id, doc_type, file_name, file_url FROM employee_documents WHERE file_url LIKE 'data:%'")
        ).fetchall()
        print(f"Found {len(docs)} employee documents to migrate.")

        for doc in docs:
            doc_id, emp_id, doc_type, fname, doc_b64 = doc[0], doc[1], doc[2], doc[3], doc[4]
            try:
                file_bytes, mime, ext = parse_data_uri(doc_b64)
                if not file_bytes:
                    continue
                safe_title = sanitize_filename(fname or doc_type or "doc")
                if not safe_title.endswith(f".{ext}"):
                    safe_title = f"{safe_title}.{ext}"
                file_name = f"emp_{emp_id[:8]}_{doc_id[:8]}_{safe_title}"
                public_url = upload_to_supabase_storage("employee-documents", file_name, file_bytes, mime)

                conn.execute(
                    text("UPDATE employee_documents SET file_url = :url WHERE id = :id"),
                    {"url": public_url, "id": doc_id},
                )
                print(f"  [OK] Document {doc_type} ({fname}) -> {public_url}")
                migration_log.append({"table": "employee_documents", "id": doc_id, "url": public_url, "status": "SUCCESS"})
            except Exception as e:
                print(f"  [FAIL] Document {doc_id}: {e}")
                migration_log.append({"table": "employee_documents", "id": doc_id, "error": str(e), "status": "FAILED"})

        # 3. EXPENSES: receipt_url
        print("\n--- [3/3] Migrating expenses (receipt_url) ---")
        expenses = conn.execute(
            text("SELECT id, category, receipt_url FROM expenses WHERE receipt_url LIKE 'data:%'")
        ).fetchall()
        print(f"Found {len(expenses)} expense receipts to migrate.")

        for exp in expenses:
            exp_id, category, receipt_b64 = exp[0], exp[1], exp[2]
            try:
                file_bytes, mime, ext = parse_data_uri(receipt_b64)
                if not file_bytes:
                    continue
                file_name = f"receipt_{exp_id[:8]}.{ext}"
                public_url = upload_to_supabase_storage("expense-receipts", file_name, file_bytes, mime)

                conn.execute(
                    text("UPDATE expenses SET receipt_url = :url WHERE id = :id"),
                    {"url": public_url, "id": exp_id},
                )
                print(f"  [OK] Expense {exp_id[:8]} ({category}) -> {public_url}")
                migration_log.append({"table": "expenses", "id": exp_id, "url": public_url, "status": "SUCCESS"})
            except Exception as e:
                print(f"  [FAIL] Expense {exp_id}: {e}")
                migration_log.append({"table": "expenses", "id": exp_id, "error": str(e), "status": "FAILED"})

    # Write log file
    log_path = backend_dir / "migration_report.json"
    with open(log_path, "w", encoding="utf-8") as f:
        json.dump(migration_log, f, indent=2)

    print("\n" + "=" * 60)
    print(f"MIGRATION COMPLETE! Total records processed: {len(migration_log)}")
    print(f"Audit log saved to: {log_path}")
    print("=" * 60)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        os.environ["SUPABASE_SERVICE_ROLE_KEY"] = sys.argv[1]
        SUPABASE_KEY = sys.argv[1]
    migrate_all()

