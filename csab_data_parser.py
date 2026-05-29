import os
import pandas as pd
from csab_database import get_csab_db_connection

# --- CSAB HTML files and their round mapping ---
# The files are in the Company folder. We map each file to its round number.
CSAB_DATA_DIR = r'c:\Users\chand\Downloads\Company'

CSAB_FILES = {
    '2025CSAB_R1.html': {'year': 2025, 'round': 1},
    '2025CSAB_R2.html': {'year': 2025, 'round': 2},
    'Sheet13.html':     {'year': 2025, 'round': 3},  # Sheet13 = CSAB Round 3
}

def clean_rank(rank_str):
    if pd.isna(rank_str):
        return None
    rank_str = str(rank_str).strip()
    if not rank_str or rank_str.upper() == 'NA':
        return None
    # Remove 'P' suffix for preparatory ranks
    rank_str = rank_str.replace('P', '').replace('p', '')
    try:
        return int(float(rank_str))
    except ValueError:
        return None

def determine_institute_type(name):
    name_lower = name.lower()
    if 'indian institute of technology' in name_lower:
        return 'IIT'
    elif 'national institute of technology' in name_lower:
        return 'NIT'
    elif 'indian institute of information technology' in name_lower or 'iiit' in name_lower:
        return 'IIIT'
    else:
        return 'GFTI'

class DimensionCache:
    def __init__(self, conn):
        self.conn = conn
        self.cursor = conn.cursor()
        self.institutes = self._load_dict('institutes', 'name', 'id')
        self.programs = self._load_dict('programs', 'name', 'id')
        self.quotas = self._load_dict('quotas', 'name', 'id')
        self.seat_types = self._load_dict('seat_types', 'name', 'id')
        self.genders = self._load_dict('genders', 'name', 'id')

    def _load_dict(self, table, key_col, val_col):
        self.cursor.execute(f"SELECT {key_col}, {val_col} FROM {table}")
        return {row[0]: row[1] for row in self.cursor.fetchall()}

    def get_or_create_institute(self, name, inst_type):
        if name not in self.institutes:
            self.cursor.execute("INSERT INTO institutes (name, type) VALUES (?, ?)", (name, inst_type))
            self.institutes[name] = self.cursor.lastrowid
        return self.institutes[name]

    def get_or_create_program(self, name):
        if name not in self.programs:
            self.cursor.execute("INSERT INTO programs (name) VALUES (?)", (name,))
            self.programs[name] = self.cursor.lastrowid
        return self.programs[name]

    def get_or_create_quota(self, name):
        if name not in self.quotas:
            self.cursor.execute("INSERT INTO quotas (name) VALUES (?)", (name,))
            self.quotas[name] = self.cursor.lastrowid
        return self.quotas[name]

    def get_or_create_seat_type(self, name):
        if name not in self.seat_types:
            self.cursor.execute("INSERT INTO seat_types (name) VALUES (?)", (name,))
            self.seat_types[name] = self.cursor.lastrowid
        return self.seat_types[name]

    def get_or_create_gender(self, name):
        if name not in self.genders:
            self.cursor.execute("INSERT INTO genders (name) VALUES (?)", (name,))
            self.genders[name] = self.cursor.lastrowid
        return self.genders[name]

def parse_and_ingest_csab():
    conn = get_csab_db_connection()
    cursor = conn.cursor()
    
    # Clear existing data in cutoffs to avoid duplicates if re-running
    cursor.execute("DELETE FROM cutoffs")
    conn.commit()
    
    cache = DimensionCache(conn)
    total_inserted = 0

    for filename, meta in CSAB_FILES.items():
        file_path = os.path.join(CSAB_DATA_DIR, filename)
        if not os.path.exists(file_path):
            print(f"  [WARN] File not found: {file_path} - Skipping.")
            continue

        year = meta['year']
        round_no = meta['round']
        print(f"Processing {filename} (Year: {year}, CSAB Round: {round_no})...")
        
        try:
            dfs = pd.read_html(file_path)
            df = None
            for d in dfs:
                if 'Institute' in d.columns or len(d.columns) >= 7:
                    df = d
                    break
            
            if df is None:
                print(f"  [WARN] No valid table found in {filename}")
                continue
                
            cols = df.columns
            if len(cols) >= 7:
                # Take the last 7 columns (same structure as JoSAA)
                df = df.iloc[:, -7:]
                df.columns = ['Institute', 'Academic Program Name', 'Quota', 'Seat Type', 'Gender', 'Opening Rank', 'Closing Rank']
                # Remove header rows that got included as data
                df = df[df['Institute'] != 'Institute']
                
                records = []
                skipped = 0
                for _, row in df.iterrows():
                    institute = str(row['Institute']).strip()
                    if pd.isna(row['Institute']) or not institute or institute == 'nan':
                        skipped += 1
                        continue
                        
                    inst_type = determine_institute_type(institute)
                    program = str(row['Academic Program Name']).strip()
                    quota = str(row['Quota']).strip()
                    seat_type = str(row['Seat Type']).strip()
                    gender = str(row['Gender']).strip()
                    orank = clean_rank(row['Opening Rank'])
                    crank = clean_rank(row['Closing Rank'])
                    
                    # Get foreign keys
                    inst_id = cache.get_or_create_institute(institute, inst_type)
                    prog_id = cache.get_or_create_program(program)
                    quota_id = cache.get_or_create_quota(quota)
                    st_id = cache.get_or_create_seat_type(seat_type)
                    gen_id = cache.get_or_create_gender(gender)
                    
                    records.append((year, round_no, inst_id, prog_id, quota_id, st_id, gen_id, orank, crank))
                
                # Bulk insert facts
                cursor.executemany('''
                    INSERT INTO cutoffs (year, round_no, institute_id, program_id, quota_id, seat_type_id, gender_id, opening_rank, closing_rank)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', records)
                
                conn.commit()
                print(f"  [OK] Inserted {len(records)} cutoff records from {filename} (skipped {skipped})")
                total_inserted += len(records)
                
        except Exception as e:
            print(f"  [ERROR] Error processing {filename}: {e}")
            import traceback
            traceback.print_exc()

    conn.close()
    
    # Print summary
    print(f"\n{'='*60}")
    print(f"  CSAB Data Ingestion Complete!")
    print(f"  Total cutoff records inserted: {total_inserted:,}")
    print(f"{'='*60}")

if __name__ == '__main__':
    parse_and_ingest_csab()
