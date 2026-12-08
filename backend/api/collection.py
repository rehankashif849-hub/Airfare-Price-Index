"""Data collection endpoints: Ignav API (primary), CSV import, and Synthetic benchmark."""

from __future__ import annotations

from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from backend.config import PROJECT_ROOT
from backend.database.session import get_db
from backend.models.tables import CollectionAttempt, FareObservation
from backend.schemas.collection import (
    CollectionAttemptResponse,
    CollectionSummaryResponse,
    IgnavCollectRequest,
    SyntheticGenerateRequest,
)
from backend.services.collection_service import collect_ignav_fares
from backend.services.csv_import_service import CSVImportError, import_csv_observations
from backend.services.ignav_client import IgnavAPIError, IgnavConfigError, IgnavResponseError
from backend.services.synthetic_service import generate_synthetic_benchmark

router = APIRouter(prefix="/collect", tags=["Data Collection"])


@router.post(
    "/ignav",
    response_model=CollectionSummaryResponse,
    summary="Collect live one-way flight prices via Ignav API (primary source)",
)
def trigger_ignav_collection(
    payload: IgnavCollectRequest,
    db: Session = Depends(get_db),
) -> CollectionSummaryResponse:
    try:
        return collect_ignav_fares(db, payload)
    except IgnavConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_code": "missing_api_key",
                "message": str(exc),
            },
        ) from exc
    except IgnavAPIError as exc:
        http_code = exc.http_status if exc.http_status in (400, 401, 402, 403, 404, 422, 424, 429) else 502
        raise HTTPException(
            status_code=http_code,
            detail={
                "error_code": exc.error_code or "ignav_api_error",
                "message": str(exc),
            },
        ) from exc
    except IgnavResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "error_code": "invalid_response_structure",
                "message": str(exc),
            },
        ) from exc


@router.post(
    "/csv",
    response_model=CollectionSummaryResponse,
    summary="Import historical or external airfare observations from CSV",
)
async def upload_csv_fares(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> CollectionSummaryResponse:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload a valid .csv file.",
        )
    raw_bytes = await file.read()
    try:
        csv_text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded.",
        ) from exc

    try:
        return import_csv_observations(db, csv_text, filename=file.filename)
    except CSVImportError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/csv/sample", summary="Get sample CSV template for airfare import")
def get_sample_csv() -> PlainTextResponse:
    sample_path: Path = PROJECT_ROOT / "data" / "sample" / "sample_indian_airfares.csv"
    if not sample_path.exists():
        raise HTTPException(status_code=404, detail="Sample CSV file not found.")
    return PlainTextResponse(
        content=sample_path.read_text(encoding="utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sample_indian_airfares.csv"},
    )


@router.post(
    "/synthetic",
    response_model=CollectionSummaryResponse,
    summary="Generate clearly labelled synthetic benchmark observations for testing",
)
def trigger_synthetic_generation(
    payload: SyntheticGenerateRequest,
    db: Session = Depends(get_db),
) -> CollectionSummaryResponse:
    return generate_synthetic_benchmark(db, payload, clear_existing_synthetic=True)


@router.delete(
    "/synthetic",
    summary="Clear all synthetic benchmark observations without affecting real data",
)
def clear_synthetic_data(db: Session = Depends(get_db)) -> dict:
    deleted = (
        db.query(FareObservation)
        .filter(FareObservation.is_synthetic.is_(True))
        .delete(synchronize_session=False)
    )
    db.commit()
    return {"deleted_synthetic_observations": deleted}


@router.get(
    "/attempts",
    response_model=List[CollectionAttemptResponse],
    summary="List recent data collection attempts",
)
def list_collection_attempts(
    limit: int = Query(default=30, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[CollectionAttemptResponse]:
    return (
        db.query(CollectionAttempt)
        .order_by(CollectionAttempt.id.desc())
        .limit(limit)
        .all()
    )
