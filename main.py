from fastapi import FastAPI, Query, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import functools
from predictor import predict_colleges, get_async_filter_options
from csab_predictor import predict_csab_colleges, get_async_csab_filter_options

app = FastAPI(
    title="College Predictor API",
    description="A fully dynamic and fast predictor for JoSAA and CSAB counseling platforms.",
    version="3.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Pydantic Models for Response Validation ---

class CollegeResult(BaseModel):
    id: int
    year: int
    round_no: int
    institute_name: str
    institute_type: str
    academic_program: str
    quota: str
    seat_type: str
    gender: str
    opening_rank: Optional[int]
    closing_rank: int
    chance: str

class PredictionResponse(BaseModel):
    total_results: int
    page: int
    limit: int
    total_pages: int
    results: List[CollegeResult]

class FiltersResponse(BaseModel):
    years: List[int]
    rounds: List[int]
    institute_types: List[str]
    institute_names: List[str]
    academic_programs: List[str]
    quotas: List[str]
    seat_types: List[str]
    genders: List[str]

class DbStatsResponse(BaseModel):
    josaa_records: int
    csab_records: int
    josaa_institutes: int
    csab_institutes: int
    josaa_programs: int
    csab_programs: int

# --- Cache ---
# We store the filters in memory so we don't query the DB on every page load
_josaa_filter_cache = None
_csab_filter_cache = None

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def read_root():
    return FileResponse("static/index.html")

# ═══════════════════════════════════════════════════════════════════
#   JoSAA Endpoints (existing)
# ═══════════════════════════════════════════════════════════════════

@app.get("/api/filters", response_model=FiltersResponse)
async def get_filters():
    """
    Returns unique values for all dropdown filters (JoSAA).
    Results are cached in memory for extreme speed.
    """
    global _josaa_filter_cache
    if _josaa_filter_cache is None:
        _josaa_filter_cache = await get_async_filter_options()
    return _josaa_filter_cache

@app.get("/api/predict", response_model=PredictionResponse)
async def predict(
    rank: int = Query(..., description="User's rank (CRL or Category Rank)"),
    years: List[int] = Query([2024, 2025], description="Filter by Years"),
    rounds: List[int] = Query(None, description="Filter by Rounds"),
    seat_types: List[str] = Query(["OPEN"], description="Filter by Seat Types / Categories"),
    genders: List[str] = Query(["Gender-Neutral"], description="Filter by Genders"),
    institute_types: List[str] = Query(None, description="Filter by IIT, NIT, etc."),
    institute_names: List[str] = Query(None, description="Specific Institute Names"),
    academic_programs: List[str] = Query(None, description="Specific Branches"),
    quotas: List[str] = Query(None, description="Filter by Quotas"),
    page: int = Query(1, ge=1, description="Page number for pagination"),
    limit: int = Query(100, ge=1, le=500, description="Results per page"),
    sort_by: str = Query("closing_rank", description="Sort by 'closing_rank', 'opening_rank', or 'institute_name'"),
    sort_order: str = Query("asc", description="Sort order 'asc' or 'desc'")
):
    """
    Predict colleges where the user can get admission based on their rank and dynamically calculated chances (JoSAA).
    """
    results = await predict_colleges(
        rank=rank,
        years=years,
        rounds=rounds,
        seat_types=seat_types,
        genders=genders,
        institute_types=institute_types,
        institute_names=institute_names,
        academic_programs=academic_programs,
        quotas=quotas,
        page=page,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order
    )
    return results

# ═══════════════════════════════════════════════════════════════════
#   CSAB Endpoints (new)
# ═══════════════════════════════════════════════════════════════════

@app.get("/api/csab/filters", response_model=FiltersResponse)
async def get_csab_filters():
    """
    Returns unique values for all dropdown filters (CSAB).
    Results are cached in memory for extreme speed.
    """
    global _csab_filter_cache
    if _csab_filter_cache is None:
        _csab_filter_cache = await get_async_csab_filter_options()
    return _csab_filter_cache

@app.get("/api/csab/predict", response_model=PredictionResponse)
async def csab_predict(
    rank: int = Query(..., description="User's rank (CRL or Category Rank)"),
    years: List[int] = Query([2025], description="Filter by Years"),
    rounds: List[int] = Query(None, description="Filter by CSAB Rounds"),
    seat_types: List[str] = Query(["OPEN"], description="Filter by Seat Types / Categories"),
    genders: List[str] = Query(["Gender-Neutral"], description="Filter by Genders"),
    institute_types: List[str] = Query(None, description="Filter by NIT, IIIT, GFTI, etc."),
    institute_names: List[str] = Query(None, description="Specific Institute Names"),
    academic_programs: List[str] = Query(None, description="Specific Branches"),
    quotas: List[str] = Query(None, description="Filter by Quotas"),
    page: int = Query(1, ge=1, description="Page number for pagination"),
    limit: int = Query(100, ge=1, le=500, description="Results per page"),
    sort_by: str = Query("closing_rank", description="Sort by 'closing_rank', 'opening_rank', or 'institute_name'"),
    sort_order: str = Query("asc", description="Sort order 'asc' or 'desc'")
):
    """
    Predict colleges where the user can get admission based on their rank and dynamically calculated chances (CSAB).
    """
    results = await predict_csab_colleges(
        rank=rank,
        years=years,
        rounds=rounds,
        seat_types=seat_types,
        genders=genders,
        institute_types=institute_types,
        institute_names=institute_names,
        academic_programs=academic_programs,
        quotas=quotas,
        page=page,
        limit=limit,
        sort_by=sort_by,
        sort_order=sort_order
    )
    return results

# ═══════════════════════════════════════════════════════════════════
#   Stats Endpoint (database summary)
# ═══════════════════════════════════════════════════════════════════

@app.get("/api/stats", response_model=DbStatsResponse)
async def get_db_stats():
    """Returns record counts for both JoSAA and CSAB databases."""
    from database import get_async_db_connection
    from csab_database import get_async_csab_db_connection

    stats = {}

    # JoSAA stats
    conn = await get_async_db_connection()
    cursor = await conn.cursor()
    await cursor.execute("SELECT COUNT(*) FROM cutoffs")
    stats['josaa_records'] = (await cursor.fetchone())[0]
    await cursor.execute("SELECT COUNT(*) FROM institutes")
    stats['josaa_institutes'] = (await cursor.fetchone())[0]
    await cursor.execute("SELECT COUNT(*) FROM programs")
    stats['josaa_programs'] = (await cursor.fetchone())[0]
    await conn.close()

    # CSAB stats
    conn2 = await get_async_csab_db_connection()
    cursor2 = await conn2.cursor()
    await cursor2.execute("SELECT COUNT(*) FROM cutoffs")
    stats['csab_records'] = (await cursor2.fetchone())[0]
    await cursor2.execute("SELECT COUNT(*) FROM institutes")
    stats['csab_institutes'] = (await cursor2.fetchone())[0]
    await cursor2.execute("SELECT COUNT(*) FROM programs")
    stats['csab_programs'] = (await cursor2.fetchone())[0]
    await conn2.close()

    return stats

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
