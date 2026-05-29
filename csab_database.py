import sqlite3
import aiosqlite
import os

CSAB_DB_PATH = os.path.join(os.path.dirname(__file__), 'csab_data.db')

def get_csab_db_connection():
    conn = sqlite3.connect(CSAB_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

async def get_async_csab_db_connection():
    conn = await aiosqlite.connect(CSAB_DB_PATH)
    conn.row_factory = aiosqlite.Row
    return conn

def init_csab_db():
    conn = get_csab_db_connection()
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute('PRAGMA foreign_keys = ON;')
    
    # 1. Dimension Table: Institutes
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS institutes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            type TEXT NOT NULL
        )
    ''')
    
    # 2. Dimension Table: Programs
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')
    
    # 3. Dimension Table: Quotas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS quotas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')
    
    # 4. Dimension Table: Seat Types
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS seat_types (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')
    
    # 5. Dimension Table: Genders
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS genders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')
    
    # 6. Fact Table: Cutoffs
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cutoffs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            year INTEGER NOT NULL,
            round_no INTEGER NOT NULL,
            institute_id INTEGER NOT NULL,
            program_id INTEGER NOT NULL,
            quota_id INTEGER NOT NULL,
            seat_type_id INTEGER NOT NULL,
            gender_id INTEGER NOT NULL,
            opening_rank INTEGER,
            closing_rank INTEGER,
            FOREIGN KEY(institute_id) REFERENCES institutes(id),
            FOREIGN KEY(program_id) REFERENCES programs(id),
            FOREIGN KEY(quota_id) REFERENCES quotas(id),
            FOREIGN KEY(seat_type_id) REFERENCES seat_types(id),
            FOREIGN KEY(gender_id) REFERENCES genders(id)
        )
    ''')
    
    # Create indexes for fast querying on the fact table
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_csab_closing_rank ON cutoffs (closing_rank)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_csab_round_no ON cutoffs (round_no)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_csab_year ON cutoffs (year)')
    
    # Indexes on foreign keys
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_csab_fk_institute ON cutoffs (institute_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_csab_fk_program ON cutoffs (program_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_csab_fk_seat_type ON cutoffs (seat_type_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_csab_fk_gender ON cutoffs (gender_id)')
    
    conn.commit()
    conn.close()

if __name__ == '__main__':
    # Delete the old database file if we are re-initializing
    if os.path.exists(CSAB_DB_PATH):
        os.remove(CSAB_DB_PATH)
        print(f"Deleted old CSAB database at {CSAB_DB_PATH}")
        
    init_csab_db()
    print(f"CSAB Database initialized with normalized schema at {CSAB_DB_PATH}")
