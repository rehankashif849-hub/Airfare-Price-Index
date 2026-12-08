"""Auditable data preprocessing, validation, and IQR/MAD outlier detection pipeline."""

from __future__ import annotations

import json
import math
from collections import Counter
from datetime import date
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.models.tables import DataCleaningRun, FareObservation, utc_now
from backend.schemas.cleaning import (
    CleaningRunRequest,
    CleaningRunResponse,
    DataQualitySummaryResponse,
    ExcludedObservationItem,
)


def apply_scope_filter(query, source_scope: str):
    """Apply strict source-scope isolation so synthetic data never leaks into real analytics."""
    if source_scope == "live_api":
        return query.filter(
            FareObservation.source_type == "api",
            FareObservation.is_synthetic.is_(False),
        )
    if source_scope == "csv":
        return query.filter(
            FareObservation.source_type == "csv",
            FareObservation.is_synthetic.is_(False),
        )
    if source_scope == "real_combined":
        return query.filter(
            FareObservation.source_type.in_(["api", "csv"]),
            FareObservation.is_synthetic.is_(False),
        )
    if source_scope == "synthetic":
        return query.filter(
            FareObservation.source_type == "synthetic",
            FareObservation.is_synthetic.is_(True),
        )
    return query


def compute_iqr_bounds(
    fares: np.ndarray, multiplier: float = 1.5
) -> Tuple[Optional[float], Optional[float]]:
    """Compute Tukey IQR lower and upper bounds."""
    if fares.size < 4:
        return None, None
    q1 = float(np.percentile(fares, 25))
    q3 = float(np.percentile(fares, 75))
    iqr = q3 - q1
    return round(q1 - multiplier * iqr, 2), round(q3 + multiplier * iqr, 2)


def compute_mad_bounds(
    fares: np.ndarray, z_threshold: float = 3.5
) -> Tuple[Optional[float], Optional[float], Optional[float], Optional[float]]:
    """Compute Median Absolute Deviation (MAD) statistics and modified Z-score bounds."""
    if fares.size < 4:
        return None, None, None, None
    median = float(np.median(fares))
    abs_dev = np.abs(fares - median)
    mad = float(np.median(abs_dev))
    if mad <= 0.0:
        return round(median, 2), 0.0, None, None
    # Consistency constant 1.4826 scales MAD to match normal-distribution standard deviation
    scaled_mad = 1.4826 * mad
    lower = median - z_threshold * scaled_mad
    upper = median + z_threshold * scaled_mad
    return round(median, 2), round(mad, 2), round(lower, 2), round(upper, 2)


def _validate_core_observation(
    obs: FareObservation, expected_currency: str
) -> Tuple[Optional[str], bool]:
    """Validate structural integrity of an observation. Returns (exclusion_reason, is_missing_val)."""
    missing_fields: List[str] = []
    if not obs.origin_airport or len(obs.origin_airport.strip()) != 3 or not obs.origin_airport.isalpha():
        missing_fields.append("origin_airport")
    if not obs.destination_airport or len(obs.destination_airport.strip()) != 3 or not obs.destination_airport.isalpha():
        missing_fields.append("destination_airport")
    if not obs.route_code or "-" not in obs.route_code:
        missing_fields.append("route_code")
    if obs.travel_date is None:
        missing_fields.append("travel_date")
    if obs.fare_amount is None:
        missing_fields.append("fare_amount")
    if not obs.currency or not obs.currency.strip():
        missing_fields.append("currency")
    if not obs.airline or not obs.airline.strip():
        missing_fields.append("airline")

    if missing_fields:
        return f"Missing required field(s): {', '.join(missing_fields)}", True

    if obs.origin_airport.upper() == obs.destination_airport.upper():
        return "Invalid route: origin and destination airports are identical", False

    expected_route_code = f"{obs.origin_airport.upper()}-{obs.destination_airport.upper()}"
    if obs.route_code.upper() != expected_route_code:
        return f"Route mismatch: route_code '{obs.route_code}' != '{expected_route_code}'", False

    if not math.isfinite(float(obs.fare_amount)) or float(obs.fare_amount) <= 0:
        return f"Invalid fare amount ({obs.fare_amount}): must be positive and finite", False

    if float(obs.fare_amount) > 500000:
        return f"Invalid fare amount ({obs.fare_amount}): exceeds domestic sanity ceiling", False

    if obs.currency.strip().upper() != expected_currency.upper():
        return (
            f"Currency validation failed: '{obs.currency}' != expected '{expected_currency.upper()}'",
            False,
        )

    if obs.travel_date < date(2000, 1, 1) or obs.travel_date > date(2035, 12, 31):
        return f"Date validation failed: '{obs.travel_date}' out of valid range", False

    return None, False


def _to_excluded_item(obs: FareObservation) -> ExcludedObservationItem:
    return ExcludedObservationItem(
        observation_id=obs.id,
        route_code=obs.route_code,
        airline=obs.airline,
        travel_date=obs.travel_date.isoformat() if obs.travel_date else "",
        fare_amount=float(obs.fare_amount),
        currency=obs.currency,
        source_type=obs.source_type,
        is_synthetic=bool(obs.is_synthetic),
        validity_status=obs.validity_status,
        exclusion_reason=obs.exclusion_reason or "Excluded during validation",
    )


def run_cleaning_pipeline(db: Session, request: CleaningRunRequest) -> CleaningRunResponse:
    """Execute full auditable cleaning pipeline without deleting any raw rows."""
    observations: List[FareObservation] = (
        apply_scope_filter(db.query(FareObservation), request.source_scope)
        .order_by(FareObservation.id.asc())
        .all()
    )

    total_checked = len(observations)
    missing_value_count = 0
    invalid_count = 0
    duplicate_count = 0
    reason_counter: Counter[str] = Counter()

    seen_fingerprints: set[Tuple[str, str]] = set()
    structurally_valid: List[FareObservation] = []

    for obs in observations:
        # 1. Core validation (missing values, fare, currency, date, route)
        err_reason, is_missing = _validate_core_observation(obs, request.expected_currency)
        if err_reason:
            obs.validity_status = "invalid"
            obs.cleaning_status = "excluded"
            obs.exclusion_reason = err_reason
            invalid_count += 1
            if is_missing:
                missing_value_count += 1
            reason_counter[err_reason.split(":")[0]] += 1
            continue

        # 2. Duplicate detection within same source_type
        fp_key = (obs.source_type, obs.fingerprint)
        if fp_key in seen_fingerprints:
            obs.validity_status = "duplicate"
            obs.cleaning_status = "excluded"
            obs.exclusion_reason = "Duplicate observation (matching fingerprint within source)"
            duplicate_count += 1
            reason_counter["Duplicate observation"] += 1
            continue

        seen_fingerprints.add(fp_key)
        structurally_valid.append(obs)

    # 3. Statistical outlier detection using Pandas & NumPy (IQR and MAD)
    iqr_lower: Optional[float] = None
    iqr_upper: Optional[float] = None
    mad_median: Optional[float] = None
    mad_val: Optional[float] = None
    mad_lower: Optional[float] = None
    mad_upper: Optional[float] = None
    outlier_iqr_count = 0
    outlier_mad_count = 0
    valid_count = 0

    if structurally_valid:
        fare_series = pd.Series([float(o.fare_amount) for o in structurally_valid], dtype="float64")
        fares_np = fare_series.to_numpy()
        iqr_lower, iqr_upper = compute_iqr_bounds(fares_np, multiplier=request.iqr_multiplier)
        mad_median, mad_val, mad_lower, mad_upper = compute_mad_bounds(
            fares_np, z_threshold=request.mad_z_threshold
        )

        for obs in structurally_valid:
            fare = float(obs.fare_amount)
            is_iqr_outlier = (
                iqr_lower is not None
                and iqr_upper is not None
                and (fare < iqr_lower or fare > iqr_upper)
            )
            is_mad_outlier = (
                mad_lower is not None
                and mad_upper is not None
                and (fare < mad_lower or fare > mad_upper)
            )

            if is_iqr_outlier:
                outlier_iqr_count += 1
            if is_mad_outlier:
                outlier_mad_count += 1

            if is_iqr_outlier and is_mad_outlier:
                obs.validity_status = "outlier_both"
                obs.cleaning_status = "cleaned"
                obs.exclusion_reason = (
                    f"Outlier under both IQR ([{iqr_lower}, {iqr_upper}]) "
                    f"and MAD ([{mad_lower}, {mad_upper}])"
                )
                reason_counter["Outlier (IQR & MAD)"] += 1
            elif is_iqr_outlier:
                obs.validity_status = "outlier_iqr"
                obs.cleaning_status = "cleaned"
                obs.exclusion_reason = f"Outlier under IQR bounds ([{iqr_lower}, {iqr_upper}])"
                reason_counter["Outlier (IQR only)"] += 1
            elif is_mad_outlier:
                obs.validity_status = "outlier_mad"
                obs.cleaning_status = "cleaned"
                obs.exclusion_reason = f"Outlier under MAD bounds ([{mad_lower}, {mad_upper}])"
                reason_counter["Outlier (MAD only)"] += 1
            else:
                obs.validity_status = "valid"
                obs.cleaning_status = "cleaned"
                obs.exclusion_reason = None
                valid_count += 1

    notes = (
        f"Audited {total_checked} raw observations in scope '{request.source_scope}'. "
        f"Preserved all original rows; excluded {invalid_count} invalid and {duplicate_count} duplicates."
    )
    if total_checked == 0:
        notes = f"No observations found in scope '{request.source_scope}'."
    elif len(structurally_valid) < 4:
        notes += " Fewer than 4 valid observations available; IQR/MAD bounds require >= 4 points."

    run_record = DataCleaningRun(
        source_scope=request.source_scope,
        total_checked=total_checked,
        valid_count=valid_count,
        invalid_count=invalid_count,
        missing_value_count=missing_value_count,
        duplicate_count=duplicate_count,
        outlier_iqr_count=outlier_iqr_count,
        outlier_mad_count=outlier_mad_count,
        iqr_lower_bound=iqr_lower,
        iqr_upper_bound=iqr_upper,
        mad_median=mad_median,
        mad_value=mad_val,
        mad_lower_bound=mad_lower,
        mad_upper_bound=mad_upper,
        exclusion_summary_json=json.dumps(dict(reason_counter)),
        run_notes=notes,
        executed_at=utc_now(),
    )
    db.add(run_record)
    db.commit()
    db.refresh(run_record)

    excluded_samples = [
        _to_excluded_item(o)
        for o in observations
        if o.validity_status != "valid"
    ][:50]

    return CleaningRunResponse(
        id=run_record.id,
        source_scope=run_record.source_scope,
        total_checked=run_record.total_checked,
        valid_count=run_record.valid_count,
        invalid_count=run_record.invalid_count,
        missing_value_count=run_record.missing_value_count,
        duplicate_count=run_record.duplicate_count,
        outlier_iqr_count=run_record.outlier_iqr_count,
        outlier_mad_count=run_record.outlier_mad_count,
        iqr_lower_bound=run_record.iqr_lower_bound,
        iqr_upper_bound=run_record.iqr_upper_bound,
        mad_median=run_record.mad_median,
        mad_value=run_record.mad_value,
        mad_lower_bound=run_record.mad_lower_bound,
        mad_upper_bound=run_record.mad_upper_bound,
        exclusion_breakdown=dict(reason_counter),
        excluded_samples=excluded_samples,
        run_notes=run_record.run_notes,
        executed_at=run_record.executed_at,
    )


def _cleaning_run_to_schema(run: DataCleaningRun) -> CleaningRunResponse:
    breakdown: Dict[str, int] = {}
    if run.exclusion_summary_json:
        try:
            breakdown = json.loads(run.exclusion_summary_json)
        except ValueError:
            breakdown = {}
    return CleaningRunResponse(
        id=run.id,
        source_scope=run.source_scope,
        total_checked=run.total_checked,
        valid_count=run.valid_count,
        invalid_count=run.invalid_count,
        missing_value_count=run.missing_value_count,
        duplicate_count=run.duplicate_count,
        outlier_iqr_count=run.outlier_iqr_count,
        outlier_mad_count=run.outlier_mad_count,
        iqr_lower_bound=run.iqr_lower_bound,
        iqr_upper_bound=run.iqr_upper_bound,
        mad_median=run.mad_median,
        mad_value=run.mad_value,
        mad_lower_bound=run.mad_lower_bound,
        mad_upper_bound=run.mad_upper_bound,
        exclusion_breakdown=breakdown,
        excluded_samples=[],
        run_notes=run.run_notes,
        executed_at=run.executed_at,
    )


def get_data_quality_summary(db: Session, source_scope: str = "real_combined") -> DataQualitySummaryResponse:
    """Summarize observation quality metrics, cleaning history, and excluded rows for a scope."""
    observations = (
        apply_scope_filter(db.query(FareObservation), source_scope)
        .order_by(FareObservation.id.desc())
        .all()
    )

    total = len(observations)
    valid_strict = sum(1 for o in observations if o.validity_status == "valid")
    invalid_obs = sum(1 for o in observations if o.validity_status == "invalid")
    missing_obs = sum(
        1
        for o in observations
        if o.exclusion_reason and o.exclusion_reason.startswith("Missing required field")
    )
    dup_obs = sum(1 for o in observations if o.validity_status == "duplicate")
    iqr_obs = sum(1 for o in observations if o.validity_status in ("outlier_iqr", "outlier_both"))
    mad_obs = sum(1 for o in observations if o.validity_status in ("outlier_mad", "outlier_both"))

    history_rows = (
        db.query(DataCleaningRun)
        .filter(DataCleaningRun.source_scope == source_scope)
        .order_by(DataCleaningRun.id.desc())
        .limit(15)
        .all()
    )
    history = [_cleaning_run_to_schema(r) for r in history_rows]
    latest_run = history[0] if history else None

    excluded = [
        _to_excluded_item(o)
        for o in observations
        if o.validity_status != "valid"
    ][:100]

    return DataQualitySummaryResponse(
        source_scope=source_scope,
        total_observations=total,
        valid_observations=valid_strict,
        invalid_observations=invalid_obs,
        missing_value_observations=missing_obs,
        duplicate_observations=dup_obs,
        outlier_iqr_observations=iqr_obs,
        outlier_mad_observations=mad_obs,
        latest_run=latest_run,
        cleaning_history=history,
        excluded_observations=excluded,
    )
