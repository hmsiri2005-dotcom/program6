import sqlite3
import os

db_path = 'instance/lchain_v2.db'
if not os.path.exists(db_path):
    db_path = 'lchain_v2.db'

print(f"Using DB: {db_path}")
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

try:
    cursor.execute('ALTER TABLE property_request ADD COLUMN survey_number VARCHAR(50) NOT NULL DEFAULT ""')
    conn.commit()
    print("Added survey_number")
except Exception as e:
    print(f"Error for survey_number: {e}")

try:
    cursor.execute('ALTER TABLE property_request ADD COLUMN area VARCHAR(50) NOT NULL DEFAULT ""')
    conn.commit()
    print("Added area")
except Exception as e:
    print(f"Error for area: {e}")

try:
    cursor.execute('ALTER TABLE property_request ADD COLUMN type VARCHAR(50) NOT NULL DEFAULT ""')
    conn.commit()
    print("Added type")
except Exception as e:
    print(f"Error for type: {e}")

# Check final state
cursor.execute('PRAGMA table_info(property_request)')
print("Final Columns:", [c[1] for c in cursor.fetchall()])
conn.close()
