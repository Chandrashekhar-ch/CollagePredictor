from csab_database import get_async_csab_db_connection
from typing import List, Optional

def calculate_chance(user_rank: int, closing_rank: int) -> str:
    """Calculates the probability of getting admission based on rank difference."""
    if closing_rank >= user_rank + 1500:
        return "High"
    elif closing_rank >= user_rank:
        return "Medium (Borderline)"
    else:
        return "Low (Tough)"

async def predict_csab_colleges(
    rank: int,
    years: List[int] = None,
    rounds: List[int] = None,
    seat_types: List[str] = None,
    genders: List[str] = None,
    institute_types: List[str] = None,
    institute_names: List[str] = None,
    academic_programs: List[str] = None,
    quotas: List[str] = None,
    page: int = 1,
    limit: int = 100,
    sort_by: str = "closing_rank",
    sort_order: str = "asc"
):
    """
    Asynchronously predicts eligible colleges from the CSAB database
    based on the user's rank and multiple optional filters.
    Includes pagination and dynamic sorting.
    """
    conn = await get_async_csab_db_connection()
    cursor = await conn.cursor()
    
    # We will fetch slightly tougher colleges too (margin of 500 ranks)
    margin_rank = max(1, rank - 500)
    
    base_query = """
        FROM cutoffs c
        JOIN institutes i ON c.institute_id = i.id
        JOIN programs p ON c.program_id = p.id
        JOIN quotas q ON c.quota_id = q.id
        JOIN seat_types st ON c.seat_type_id = st.id
        JOIN genders g ON c.gender_id = g.id
        WHERE c.closing_rank >= ?
    """
    params = [margin_rank]
    
    # Dynamic IN clauses for lists
    def add_in_clause(column, values):
        if values and len(values) > 0 and values[0] != "ALL":
            placeholders = ",".join(["?"] * len(values))
            params.extend(values)
            return f" AND {column} IN ({placeholders})"
        return ""

    base_query += add_in_clause("c.year", years)
    base_query += add_in_clause("c.round_no", rounds)
    base_query += add_in_clause("st.name", seat_types)
    base_query += add_in_clause("g.name", genders)
    base_query += add_in_clause("i.type", institute_types)
    base_query += add_in_clause("i.name", institute_names)
    base_query += add_in_clause("p.name", academic_programs)
    base_query += add_in_clause("q.name", quotas)
    
    # 1. Get Total Count for Pagination
    count_query = "SELECT COUNT(*) " + base_query
    await cursor.execute(count_query, params)
    total_count = (await cursor.fetchone())[0]
    
    # 2. Get Paginated Data
    data_query = """
        SELECT 
            c.id,
            c.year,
            c.round_no,
            i.name as institute_name, 
            i.type as institute_type,
            p.name as academic_program, 
            q.name as quota, 
            st.name as seat_type, 
            g.name as gender, 
            c.opening_rank, 
            c.closing_rank
    """ + base_query
    
    # Safely handle sorting
    allowed_sorts = {"closing_rank": "c.closing_rank", "opening_rank": "c.opening_rank", "institute_name": "i.name"}
    sort_column = allowed_sorts.get(sort_by, "c.closing_rank")
    order_dir = "DESC" if sort_order.lower() == "desc" else "ASC"
    data_query += f" ORDER BY {sort_column} {order_dir}"
    
    # Pagination
    offset = (page - 1) * limit
    data_query += " LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    
    await cursor.execute(data_query, params)
    rows = await cursor.fetchall()
    await conn.close()
    
    results = []
    for row in rows:
        d = dict(row)
        d['chance'] = calculate_chance(rank, d['closing_rank'])
        results.append(d)
        
    return {
        "total_results": total_count,
        "page": page,
        "limit": limit,
        "total_pages": (total_count + limit - 1) // limit,
        "results": results
    }

async def get_async_csab_filter_options():
    """
    Asynchronously fetches distinct values for UI dropdown filters
    from the CSAB dimension tables.
    """
    conn = await get_async_csab_db_connection()
    cursor = await conn.cursor()
    
    options = {}
    
    async def fetch_col(table, col='name'):
        await cursor.execute(f"SELECT DISTINCT {col} FROM {table} ORDER BY {col}")
        rows = await cursor.fetchall()
        return [row[0] for row in rows]
        
    options['years'] = await fetch_col('cutoffs', 'year')
    options['rounds'] = await fetch_col('cutoffs', 'round_no')
    options['institute_types'] = await fetch_col('institutes', 'type')
    options['institute_names'] = await fetch_col('institutes', 'name')
    options['academic_programs'] = await fetch_col('programs', 'name')
    options['quotas'] = await fetch_col('quotas', 'name')
    options['seat_types'] = await fetch_col('seat_types', 'name')
    options['genders'] = await fetch_col('genders', 'name')
    
    await conn.close()
    return options
