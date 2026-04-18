from app import app, db
import sqlite3
import os

def fix_db():
    print("Migrating Database Schema...")
    with app.app_context():
        db_path = 'instance/lchain_v2.db'
        if not os.path.exists(db_path):
            db_path = 'lchain_v2.db'
            
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Comprehensive list of columns for property_request
        columns = [
            ('survey_number', 'VARCHAR(50) DEFAULT ""'),
            ('rtc_status', 'VARCHAR(50) DEFAULT "Unverified"'),
            ('ec_status', 'VARCHAR(50) DEFAULT "Unverified"'),
            ('legal_status', 'VARCHAR(50) DEFAULT "Clear"'),
            ('risk_score', 'INTEGER DEFAULT 0'),
            ('is_legacy', 'BOOLEAN DEFAULT 0'),
            ('doc_hash', 'VARCHAR(256)'),
            ('deed_hash', 'VARCHAR(256)'),
            ('admin_notes', 'TEXT'),
            ('hold_reason', 'TEXT'),
            ('rejection_reason', 'TEXT'),
            ('requested_docs', 'VARCHAR(300)'),
            ('deadline', 'VARCHAR(50)'),
            ('is_frozen', 'BOOLEAN DEFAULT 0'),
            ('encumbrance_status', 'VARCHAR(50) DEFAULT "Clear"'),
            ('document_filename', 'VARCHAR(255)')
        ]
        
        print(f"Checking columns in table 'property_request' at {db_path}...")
        for col_name, col_info in columns:
            try:
                cursor.execute(f"ALTER TABLE property_request ADD COLUMN {col_name} {col_info}")
                print(f" [+] Added column: {col_name}")
            except sqlite3.OperationalError as e:
                if "duplicate column name" in str(e).lower():
                    # print(f" [.] Column {col_name} already exists.")
                    pass
                else:
                    print(f" [!] Error adding {col_name}: {e}")
        
        # Check if new tables exist (AuditLog, etc)
        print("Ensuring all new tables (AuditLog, etc.) exist...")
        db.create_all()
        
        conn.commit()
        conn.close()
    print("Migration Complete.")

if __name__ == "__main__":
    fix_db()
