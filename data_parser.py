import os
import glob
import pandas as pd
from database import get_db_connection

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

def parse_and_ingest():
    data_dir = os.path.join(os.path.dirname(__file__), 'Untitled spreadsheet')
    html_files = glob.glob(os.path.join(data_dir, '*.html'))
    
    if not html_files:
        print(f"No HTML files found in {data_dir}")
        return

    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Clear existing data in cutoffs to avoid duplicates if re-running without deleting DB
    cursor.execute("DELETE FROM cutoffs")
    conn.commit()
    
    cache = DimensionCache(conn)
    total_inserted = 0

    for file_path in html_files:
        filename = os.path.basename(file_path)
        year = 2024
        round_no = 1
        try:
            if 'R' in filename:
                parts = filename.split('R')
                year = int(parts[0])
                round_no = int(parts[1].split('.')[0])
        except Exception:
            pass

        print(f"Processing {filename} (Year: {year}, Round: {round_no})...")
        
        try:
            dfs = pd.read_html(file_path)
            df = None
            for d in dfs:
                if 'Institute' in d.columns or len(d.columns) >= 7:
                    df = d
                    break
            
            if df is None:
                continue
                
            cols = df.columns
            if len(cols) >= 7:
                df = df.iloc[:, -7:]
                df.columns = ['Institute', 'Academic Program Name', 'Quota', 'Seat Type', 'Gender', 'Opening Rank', 'Closing Rank']
                df = df[df['Institute'] != 'Institute']
                
                records = []
                for _, row in df.iterrows():
                    institute = str(row['Institute']).strip()
                    if pd.isna(row['Institute']) or not institute:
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
                print(f"Inserted {len(records)} cutoff records from {filename}")
                total_inserted += len(records)
                
        except Exception as e:
            print(f"Error processing {filename}: {e}")

    conn.close()
    print(f"Data ingestion complete. Total cutoff records inserted: {total_inserted}")

if __name__ == '__main__':
    parse_and_ingest()