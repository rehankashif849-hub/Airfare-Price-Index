"""Tests for data cleaning, IQR/MAD outlier bounds, Arithmetic Mean Index, and Jevons Index."""

from __future__ import annotations

import math
from datetime import date

import numpy as np

from backend.analytics.cleaning import (
    compute_iqr_bounds,
    compute_mad_bounds,
    run_cleaning_pipeline,
)
from backend.analytics.index_calculator import calculate_price_index, get_outlier_sensitivity_analysis
from backend.models.tables import DataSource, FareObservation
from backend.schemas.analytics import IndexCalculateRequest
from backend.schemas.cleaning import CleaningRunRequest


def _seed_csv_obs(db_session, rows: list[dict]) -> None:
    src = db_session.query(DataSource).filter(DataSource.code == "csv_import").first()
    for idx, r in enumerate(rows):
        db_session.add(
            FareObservation(
                data_source_id=src.id,
                airline=r.get("airline"),
                flight_number=r.get("flight_number", f"6E-{100+idx}"),
                origin_airport=r["origin"],
                destination_airport=r["dest"],
                route_code=f"{r['origin']}-{r['dest']}",
                origin_city=r["origin"],
                destination_city=r["dest"],
                travel_date=r["date"],
                fare_amount=r["fare"],
                currency=r.get("currency", "INR"),
                stops=0,
                cabin_class="economy",
                passengers=1,
                source_name=src.name,
                source_type="csv",
                raw_api_response="{}",
                is_synthetic=False,
                validity_status="valid",
                cleaning_status="raw",
                fingerprint=r.get("fp", f"fp-{idx}"),
            )
        )
    db_session.commit()


def test_iqr_and_mad_statistical_bounds():
    data = np.array([4000.0, 4200.0, 4100.0, 4300.0, 4150.0, 4250.0, 25000.0])
    iqr_low, iqr_high = compute_iqr_bounds(data)
    mad_med, mad_val, mad_low, mad_high = compute_mad_bounds(data)

    assert iqr_low is not None and iqr_high is not None
    assert 25000.0 > iqr_high
    assert mad_med == 4200.0
    assert mad_val is not None and mad_upper_ok(mad_high, 25000.0)


def mad_upper_ok(upper: float | None, extreme: float) -> bool:
    return upper is not None and extreme > upper


def test_cleaning_pipeline_preserves_raw_rows_and_flags_issues(db_session):
    _seed_csv_obs(
        db_session,
        [
            {"airline": "IndiGo", "origin": "DEL", "dest": "BOM", "date": date(2026, 9, 10), "fare": 5000.0, "fp": "dup"},
            {"airline": "IndiGo", "origin": "DEL", "dest": "BOM", "date": date(2026, 9, 10), "fare": 5000.0, "fp": "dup"},
            {"airline": "IndiGo", "origin": "BOM", "dest": "BLR", "date": date(2026, 9, 10), "fare": 4200.0, "fp": "f2"},
            {"airline": "Air India", "origin": "DEL", "dest": "BLR", "date": date(2026, 9, 10), "fare": 5200.0, "fp": "f3"},
            {"airline": "Akasa Air", "origin": "BLR", "dest": "HYD", "date": date(2026, 9, 10), "fare": 4800.0, "fp": "f4"},
            {"airline": "IndiGo", "origin": "DEL", "dest": "HYD", "date": date(2026, 9, 10), "fare": 28000.0, "fp": "outlier"},
            {"airline": None, "origin": "DEL", "dest": "BOM", "date": date(2026, 9, 10), "fare": 4500.0, "fp": "missing_airline"},
            {"airline": "SpiceJet", "origin": "DEL", "dest": "BOM", "date": date(2026, 9, 10), "fare": -100.0, "fp": "neg_fare"},
            {"airline": "SpiceJet", "origin": "DEL", "dest": "BOM", "date": date(2026, 9, 10), "fare": 4900.0, "currency": "USD", "fp": "bad_curr"},
        ],
    )

    run = run_cleaning_pipeline(db_session, CleaningRunRequest(source_scope="csv"))
    # All 9 original rows preserved in database
    assert db_session.query(FareObservation).count() == 9
    assert run.total_checked == 9
    assert run.invalid_count == 3  # missing airline, negative fare, USD currency
    assert run.missing_value_count == 1
    assert run.duplicate_count == 1
    assert run.outlier_iqr_count == 1
    assert run.outlier_mad_count == 1
    assert run.valid_count == 4


def test_arithmetic_mean_and_jevons_index_formulas(db_session):
    # Base month 2026-09: DEL-BOM = 5000, BOM-BLR = 4000 -> Mean = 4500
    # Comp month 2026-10: DEL-BOM = 5500 (1.10x), BOM-BLR = 4800 (1.20x) -> Mean = 5150
    # Arithmetic Mean Index = (5150 / 4500) * 100 = 114.44
    # Jevons Index = 100 * sqrt(1.10 * 1.20) = 100 * sqrt(1.32) = 114.89
    _seed_csv_obs(
        db_session,
        [
            {"airline": "IndiGo", "origin": "DEL", "dest": "BOM", "date": date(2026, 9, 5), "fare": 5000.0, "fp": "a"},
            {"airline": "IndiGo", "origin": "BOM", "dest": "BLR", "date": date(2026, 9, 5), "fare": 4000.0, "fp": "b"},
            {"airline": "IndiGo", "origin": "DEL", "dest": "BOM", "date": date(2026, 10, 5), "fare": 5500.0, "fp": "c"},
            {"airline": "IndiGo", "origin": "BOM", "dest": "BLR", "date": date(2026, 10, 5), "fare": 4800.0, "fp": "d"},
        ],
    )

    res = calculate_price_index(
        db_session,
        IndexCalculateRequest(
            source_scope="csv",
            base_period="2026-09",
            comparison_period="2026-10",
            outlier_filter_mode="none",
        ),
    )

    expected_mean_idx = round((5150.0 / 4500.0) * 100.0, 2)
    expected_jevons_idx = round(100.0 * math.sqrt(1.10 * 1.20), 2)

    assert res.arithmetic_mean_index == expected_mean_idx
    assert res.jevons_index == expected_jevons_idx
    assert res.matched_routes_count == 2
    assert res.sufficient_data is True

    # Ensure synthetic scope stays empty & isolated
    synth_res = calculate_price_index(
        db_session,
        IndexCalculateRequest(source_scope="synthetic", save_record=False),
    )
    assert synth_res.arithmetic_mean_index is None
    assert synth_res.jevons_index is None

    sens = get_outlier_sensitivity_analysis(db_session, source_scope="csv")
    assert len(sens.comparisons) == 3
