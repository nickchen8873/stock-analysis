from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas import ScreenerRequest, ScreenerResult
from app.screener import run_screener

router = APIRouter(prefix="/api/screener", tags=["screener"])


@router.post("/run", response_model=ScreenerResult)
def run(req: ScreenerRequest, db: Session = Depends(get_db)) -> ScreenerResult:
    return run_screener(db, req.config, req.as_of)
