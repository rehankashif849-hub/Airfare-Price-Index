"""Airfare Price Index calculator (Arithmetic Mean Index & Jevons Index),
route analysis, outlier sensitivity comparison, and dashboard aggregation."""

from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.analytics.cleaning import (
    apply_scope_filter,
    compute_iqr_bounds,
    compute_mad_bounds,
)
from backend.models.tables import CollectionAttempt, FareObservation, IndexCalculation, Route, utc_now
from backend.schemas.analytics import (
    AirlineStat,
    DashboardOverviewResponse,
    IndexCalculateRequest,
    IndexCalculationResponse,
    MonthlyIndexPoint,
    OutlierSensitivityModeResult,
    OutlierSensitivityResponse,
    RouteAnalysisResponse,
    RouteIndexBreakdown,
    RouteSummaryStat,
    RouteTrendPoint,
)
from backend.config import get_settings


def _eligible_statuses_for_mode(outlier_filter_mode: str) -> List[str]:
    if outlier_filter_mode == "iqr":
        # Exclude IQR outliers (outlier_iqr & outlier_both)
        return ["valid", "outlier_mad"]
    if outlier_filter_mode == "mad":
        # Exclude MAD outliers (outlier_mad & outlier_both)
        return ["valid", "outlier_iqr"]
    # 'none': include all structurally valid non-duplicate observations
    return ["valid", "outlier_iqr", "outlier_mad", "outlier_both"]


def _load_eligible_dataframe(
    db: Session,
    *,
    source_scope: str,
    outlier_filter_mode: str = "none",
) -> pd.DataFrame:
    """Load structurally valid, non-duplicate observations for the strictly isolated scope."""
    allowed_statuses = _eligible_statuses_for_mode(outlier_filter_mode)
    query = apply_scope_filter(db.query(FareObservation), source_scope).filter(
        FareObservation.validity_status.in_(allowed_statuses),
        FareObservation.fare_amount > 0,
    )
    rows = query.order_by(FareObservation.travel_date.asc(), FareObservation.id.asc()).all()
    if not rows:
        return pd.DataFrame()

    records = [
        {
            "id": r.id,
            "route_code": r.route_code,
            "origin_city": r.origin_city,
            "destination_city": r.destination_city,
            "airline": r.airline or "Unspecified",
            "flight_number": r.flight_number,
            "travel_date": r.travel_date,
            "period": r.travel_date.strftime("%Y-%m"),
            "fare_amount": float(r.fare_amount),
            "currency": r.currency,
            "stops": r.stops,
            "cabin_class": r.cabin_class,
            "source_type": r.source_type,
            "source_name": r.source_name,
            "is_synthetic": bool(r.is_synthetic),
            "validity_status": r.validity_status,
            "retrieval_timestamp": r.retrieval_timestamp.isoformat(),
        }
        for r in rows
    ]
    return pd.DataFrame(records)


def _compute_pair_indices(
    df: pd.DataFrame,
    base_period: str,
    comparison_period: str,
) -> Dict[str, Any]:
    """Compute Arithmetic Mean Index and Jevons Index between two periods."""
    base_df = df[df["period"] == base_period]
    comp_df = df[df["period"] == comparison_period]

    base_obs_count = int(len(base_df))
    comp_obs_count = int(len(comp_df))

    if base_obs_count == 0 or comp_obs_count == 0:
        return {
            "arithmetic_mean_index": None,
            "jevons_index": None,
            "base_mean_fare": round(float(base_df["fare_amount"].mean()), 2) if base_obs_count else None,
            "comparison_mean_fare": round(float(comp_df["fare_amount"].mean()), 2) if comp_obs_count else None,
            "pct_change_mean": None,
            "pct_change_jevons": None,
            "matched_routes_count": 0,
            "unmatched_base_routes": sorted(base_df["route_code"].unique().tolist()) if base_obs_count else [],
            "unmatched_comp_routes": sorted(comp_df["route_code"].unique().tolist()) if comp_obs_count else [],
            "route_breakdown": [],
        }

    base_mean_fare = float(base_df["fare_amount"].mean())
    comp_mean_fare = float(comp_df["fare_amount"].mean())
    arithmetic_mean_index = round((comp_mean_fare / base_mean_fare) * 100.0, 2)
    pct_change_mean = round(arithmetic_mean_index - 100.0, 2)

    base_by_route = base_df.groupby("route_code").agg(
        count=("fare_amount", "count"),
        mean_fare=("fare_amount", "mean"),
        origin_city=("origin_city", "first"),
        destination_city=("destination_city", "first"),
    )
    comp_by_route = comp_df.groupby("route_code").agg(
        count=("fare_amount", "count"),
        mean_fare=("fare_amount", "mean"),
        origin_city=("origin_city", "first"),
        destination_city=("destination_city", "first"),
    )

    base_routes = set(base_by_route.index.tolist())
    comp_routes = set(comp_by_route.index.tolist())
    matched_routes = sorted(base_routes & comp_routes)
    unmatched_base = sorted(base_routes - comp_routes)
    unmatched_comp = sorted(comp_routes - base_routes)

    all_routes = sorted(base_routes | comp_routes)
    log_relatives: List[float] = []
    route_relatives: Dict[str, float] = {}

    for r in matched_routes:
        b_fare = float(base_by_route.loc[r, "mean_fare"])
        c_fare = float(comp_by_route.loc[r, "mean_fare"])
        if b_fare > 0 and c_fare > 0:
            rel = c_fare / b_fare
            route_relatives[r] = rel
            log_relatives.append(math.log(rel))

    jevons_index: Optional[float] = None
    pct_change_jevons: Optional[float] = None
    if log_relatives:
        jevons_index = round(100.0 * math.exp(sum(log_relatives) / len(log_relatives)), 2)
        pct_change_jevons = round(jevons_index - 100.0, 2)

    n_matched = len(route_relatives)
    sum_log = sum(log_relatives) if log_relatives else 0.0

    route_breakdown: List[RouteIndexBreakdown] = []
    for r in all_routes:
        in_base = r in base_routes
        in_comp = r in comp_routes
        b_cnt = int(base_by_route.loc[r, "count"]) if in_base else 0
        c_cnt = int(comp_by_route.loc[r, "count"]) if in_comp else 0
        b_fare = round(float(base_by_route.loc[r, "mean_fare"]), 2) if in_base else None
        c_fare = round(float(comp_by_route.loc[r, "mean_fare"]), 2) if in_comp else None
        origin_city = (
            str(base_by_route.loc[r, "origin_city"])
            if in_base
            else str(comp_by_route.loc[r, "origin_city"])
        )
        dest_city = (
            str(base_by_route.loc[r, "destination_city"])
            if in_base
            else str(comp_by_route.loc[r, "destination_city"])
        )

        rel = route_relatives.get(r)
        contribution: Optional[float] = None
        if rel is not None and n_matched >= 2 and jevons_index is not None:
            if abs(sum_log) > 1e-12:
                contribution = round(
                    (math.log(rel) / sum_log) * (jevons_index - 100.0), 2
                )
            else:
                contribution = 0.0

        route_breakdown.append(
            RouteIndexBreakdown(
                route_code=r,
                origin_city=origin_city,
                destination_city=dest_city,
                base_observations=b_cnt,
                comparison_observations=c_cnt,
                base_mean_fare=b_fare,
                comparison_mean_fare=c_fare,
                price_relative=round(rel, 4) if rel is not None else None,
                route_index=round(rel * 100.0, 2) if rel is not None else None,
                percentage_change=round((rel - 1.0) * 100.0, 2) if rel is not None else None,
                contribution_pct_points=contribution,
                matched=(r in route_relatives),
            )
        )

    return {
        "arithmetic_mean_index": arithmetic_mean_index,
        "jevons_index": jevons_index,
        "base_mean_fare": round(base_mean_fare, 2),
        "comparison_mean_fare": round(comp_mean_fare, 2),
        "pct_change_mean": pct_change_mean,
        "pct_change_jevons": pct_change_jevons,
        "matched_routes_count": len(route_relatives),
        "unmatched_base_routes": unmatched_base,
        "unmatched_comp_routes": unmatched_comp,
        "route_breakdown": route_breakdown,
    }


def _build_monthly_trend(df: pd.DataFrame, base_period: str) -> List[MonthlyIndexPoint]:
    if df.empty:
        return []
    periods = sorted(df["period"].unique().tolist())
    points: List[MonthlyIndexPoint] = []
    for period in periods:
        p_df = df[df["period"] == period]
        pair = _compute_pair_indices(df, base_period, period)
        points.append(
            MonthlyIndexPoint(
                period=period,
                observations_count=int(len(p_df)),
                routes_covered=int(p_df["route_code"].nunique()),
                mean_fare=round(float(p_df["fare_amount"].mean()), 2),
                arithmetic_mean_index=pair["arithmetic_mean_index"],
                jevons_index=pair["jevons_index"],
                matched_routes_count=pair["matched_routes_count"],
            )
        )
    return points


def calculate_price_index(db: Session, request: IndexCalculateRequest) -> IndexCalculationResponse:
    """Calculate Arithmetic Mean and Jevons Airfare Price Indices for the selected scope."""
    is_synth = request.source_scope == "synthetic"
    df = _load_eligible_dataframe(
        db,
        source_scope=request.source_scope,
        outlier_filter_mode=request.outlier_filter_mode,
    )

    limitations: List[str] = []
    if is_synth:
        limitations.append(
            "SYNTHETIC BENCHMARK MODE: Results reflect synthetic benchmark data only and are strictly separated from real airfare observations."
        )
    elif request.source_scope == "live_api":
        limitations.append(
            "Ignav API results may reflect up to 30-minute upstream caching (observed_at_utc) and cover only queried routes."
        )
    elif request.source_scope == "real_combined":
        limitations.append(
            "Combines real Ignav API and CSV import observations (excludes all synthetic benchmark data)."
        )

    if df.empty:
        limitations.append(
            f"No eligible fare observations found for source scope '{request.source_scope}' under filter '{request.outlier_filter_mode}'."
        )
        return IndexCalculationResponse(
            calculation_id=None,
            source_scope=request.source_scope,
            is_synthetic_benchmark=is_synth,
            available_periods=[],
            base_period=request.base_period,
            comparison_period=request.comparison_period,
            outlier_filter_mode=request.outlier_filter_mode,
            arithmetic_mean_index=None,
            jevons_index=None,
            base_mean_fare=None,
            comparison_mean_fare=None,
            percentage_change_mean=None,
            percentage_change_jevons=None,
            matched_routes_count=0,
            unmatched_base_routes=[],
            unmatched_comparison_routes=[],
            total_base_observations=0,
            total_comparison_observations=0,
            sufficient_data=False,
            limitations_notes=limitations,
            route_breakdown=[],
            monthly_trend=[],
            calculated_at=utc_now(),
        )

    available_periods = sorted(df["period"].unique().tolist())
    base_period = request.base_period if request.base_period in available_periods else available_periods[0]
    comparison_period = (
        request.comparison_period
        if request.comparison_period in available_periods
        else available_periods[-1]
    )

    if len(available_periods) < 2:
        limitations.append(
            f"Only one calendar month ({available_periods[0]}) is present in '{request.source_scope}'. "
            "At least two distinct months are required to measure inter-temporal price inflation."
        )

    pair = _compute_pair_indices(df, base_period, comparison_period)
    monthly_trend = _build_monthly_trend(df, base_period)

    if pair["matched_routes_count"] == 0:
        limitations.append(
            "No overlapping routes found between base and comparison periods; Jevons matched-route index cannot be computed."
        )
    if pair["unmatched_base_routes"]:
        limitations.append(
            f"Routes only in base period (excluded from Jevons): {', '.join(pair['unmatched_base_routes'])}"
        )
    if pair["unmatched_comp_routes"]:
        limitations.append(
            f"Routes only in comparison period (excluded from Jevons): {', '.join(pair['unmatched_comp_routes'])}"
        )

    base_cnt = int((df["period"] == base_period).sum())
    comp_cnt = int((df["period"] == comparison_period).sum())
    sufficient = (
        len(available_periods) >= 2
        and base_cnt > 0
        and comp_cnt > 0
        and pair["matched_routes_count"] > 0
    )

    calc_id: Optional[int] = None
    now = utc_now()
    if request.save_record:
        record = IndexCalculation(
            source_scope=request.source_scope,
            base_period=base_period,
            comparison_period=comparison_period,
            arithmetic_mean_index=pair["arithmetic_mean_index"],
            jevons_index=pair["jevons_index"],
            base_mean_fare=pair["base_mean_fare"],
            comparison_mean_fare=pair["comparison_mean_fare"],
            percentage_change_mean=pair["pct_change_mean"],
            percentage_change_jevons=pair["pct_change_jevons"],
            matched_routes_count=pair["matched_routes_count"],
            total_base_observations=base_cnt,
            total_comparison_observations=comp_cnt,
            outlier_filter_mode=request.outlier_filter_mode,
            route_breakdown_json=json.dumps([b.model_dump() for b in pair["route_breakdown"]]),
            monthly_trend_json=json.dumps([m.model_dump() for m in monthly_trend]),
            limitations_notes=" | ".join(limitations),
            calculated_at=now,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        calc_id = record.id

    return IndexCalculationResponse(
        calculation_id=calc_id,
        source_scope=request.source_scope,
        is_synthetic_benchmark=is_synth,
        available_periods=available_periods,
        base_period=base_period,
        comparison_period=comparison_period,
        outlier_filter_mode=request.outlier_filter_mode,
        arithmetic_mean_index=pair["arithmetic_mean_index"],
        jevons_index=pair["jevons_index"],
        base_mean_fare=pair["base_mean_fare"],
        comparison_mean_fare=pair["comparison_mean_fare"],
        percentage_change_mean=pair["pct_change_mean"],
        percentage_change_jevons=pair["pct_change_jevons"],
        matched_routes_count=pair["matched_routes_count"],
        unmatched_base_routes=pair["unmatched_base_routes"],
        unmatched_comparison_routes=pair["unmatched_comp_routes"],
        total_base_observations=base_cnt,
        total_comparison_observations=comp_cnt,
        sufficient_data=sufficient,
        limitations_notes=limitations,
        route_breakdown=pair["route_breakdown"],
        monthly_trend=monthly_trend,
        calculated_at=now,
    )


def get_outlier_sensitivity_analysis(
    db: Session,
    *,
    source_scope: str = "real_combined",
    base_period: Optional[str] = None,
    comparison_period: Optional[str] = None,
) -> OutlierSensitivityResponse:
    """Compare Arithmetic Mean and Jevons indices across Raw, IQR-filtered, and MAD-filtered sets."""
    is_synth = source_scope == "synthetic"
    df_all = _load_eligible_dataframe(db, source_scope=source_scope, outlier_filter_mode="none")
    notes: List[str] = []

    if df_all.empty:
        notes.append(f"No valid observations available in scope '{source_scope}'.")
        return OutlierSensitivityResponse(
            source_scope=source_scope,
            is_synthetic_benchmark=is_synth,
            base_period=base_period,
            comparison_period=comparison_period,
            iqr_lower_bound=None,
            iqr_upper_bound=None,
            mad_median=None,
            mad_value=None,
            mad_lower_bound=None,
            mad_upper_bound=None,
            iqr_outliers_count=0,
            mad_outliers_count=0,
            comparisons=[],
            excluded_iqr_samples=[],
            excluded_mad_samples=[],
            notes=notes,
        )

    fares_np = df_all["fare_amount"].to_numpy(dtype=float)
    iqr_low, iqr_high = compute_iqr_bounds(fares_np)
    mad_med, mad_val, mad_low, mad_high = compute_mad_bounds(fares_np)

    if iqr_low is not None and iqr_high is not None:
        iqr_mask = (df_all["fare_amount"] < iqr_low) | (df_all["fare_amount"] > iqr_high)
    else:
        iqr_mask = pd.Series([False] * len(df_all), index=df_all.index)

    if mad_low is not None and mad_high is not None:
        mad_mask = (df_all["fare_amount"] < mad_low) | (df_all["fare_amount"] > mad_high)
    else:
        mad_mask = pd.Series([False] * len(df_all), index=df_all.index)

    df_iqr = df_all[~iqr_mask]
    df_mad = df_all[~mad_mask]

    periods = sorted(df_all["period"].unique().tolist())
    b_period = base_period if base_period in periods else periods[0]
    c_period = comparison_period if comparison_period in periods else periods[-1]

    if len(periods) < 2:
        notes.append("Single month available; index values compare the period against itself (100.0).")

    mode_datasets = [
        ("none", "Unfiltered Valid Observations", df_all, 0),
        ("iqr", "IQR-Cleaned (Tukey 1.5x IQR)", df_iqr, int(iqr_mask.sum())),
        ("mad", "MAD-Cleaned (Modified Z-Score 3.5)", df_mad, int(mad_mask.sum())),
    ]

    comparisons: List[OutlierSensitivityModeResult] = []
    for mode_key, label, sub_df, excluded_cnt in mode_datasets:
        pair = _compute_pair_indices(sub_df, b_period, c_period)
        comparisons.append(
            OutlierSensitivityModeResult(
                mode=mode_key,
                label=label,
                observations_used=int(len(sub_df)),
                excluded_outliers_count=excluded_cnt,
                arithmetic_mean_index=pair["arithmetic_mean_index"],
                jevons_index=pair["jevons_index"],
                base_mean_fare=pair["base_mean_fare"],
                comparison_mean_fare=pair["comparison_mean_fare"],
            )
        )

    excluded_iqr_samples = (
        df_all[iqr_mask][
            ["id", "route_code", "airline", "travel_date", "fare_amount", "currency", "source_type"]
        ]
        .head(30)
        .assign(travel_date=lambda d: d["travel_date"].astype(str))
        .to_dict(orient="records")
    )
    excluded_mad_samples = (
        df_all[mad_mask][
            ["id", "route_code", "airline", "travel_date", "fare_amount", "currency", "source_type"]
        ]
        .head(30)
        .assign(travel_date=lambda d: d["travel_date"].astype(str))
        .to_dict(orient="records")
    )

    if len(fares_np) < 4:
        notes.append("At least 4 observations are required to compute IQR and MAD thresholds.")
    else:
        notes.append(
            "Jevons Index (geometric mean of price relatives) is naturally less sensitive to extreme fare spikes than the Arithmetic Mean Index."
        )

    return OutlierSensitivityResponse(
        source_scope=source_scope,
        is_synthetic_benchmark=is_synth,
        base_period=b_period,
        comparison_period=c_period,
        iqr_lower_bound=iqr_low,
        iqr_upper_bound=iqr_high,
        mad_median=mad_med,
        mad_value=mad_val,
        mad_lower_bound=mad_low,
        mad_upper_bound=mad_high,
        iqr_outliers_count=int(iqr_mask.sum()),
        mad_outliers_count=int(mad_mask.sum()),
        comparisons=comparisons,
        excluded_iqr_samples=excluded_iqr_samples,
        excluded_mad_samples=excluded_mad_samples,
        notes=notes,
    )


def get_route_analysis(
    db: Session,
    *,
    source_scope: str = "real_combined",
    route_code: Optional[str] = None,
) -> RouteAnalysisResponse:
    """Return route-wise fare statistics, airline comparison, and price trends."""
    is_synth = source_scope == "synthetic"
    df = _load_eligible_dataframe(db, source_scope=source_scope, outlier_filter_mode="none")
    if df.empty:
        return RouteAnalysisResponse(
            source_scope=source_scope,
            is_synthetic_benchmark=is_synth,
            selected_route=route_code,
            available_routes=[],
            route_summaries=[],
            airline_comparison=[],
            route_trend=[],
            observations_count=0,
            recent_observations=[],
        )

    available_routes = sorted(df["route_code"].unique().tolist())
    selected = route_code.upper() if route_code and route_code.upper() in available_routes else available_routes[0]

    route_grp = (
        df.groupby("route_code")
        .agg(
            origin_city=("origin_city", "first"),
            destination_city=("destination_city", "first"),
            observations_count=("fare_amount", "count"),
            average_fare=("fare_amount", "mean"),
            min_fare=("fare_amount", "min"),
            max_fare=("fare_amount", "max"),
        )
        .reset_index()
        .sort_values("route_code")
    )
    route_summaries = [
        RouteSummaryStat(
            route_code=row["route_code"],
            origin_city=row["origin_city"],
            destination_city=row["destination_city"],
            observations_count=int(row["observations_count"]),
            average_fare=round(float(row["average_fare"]), 2),
            min_fare=round(float(row["min_fare"]), 2),
            max_fare=round(float(row["max_fare"]), 2),
        )
        for _, row in route_grp.iterrows()
    ]

    sub = df[df["route_code"] == selected]
    airline_grp = (
        sub.groupby("airline")
        .agg(
            observations_count=("fare_amount", "count"),
            average_fare=("fare_amount", "mean"),
            min_fare=("fare_amount", "min"),
            max_fare=("fare_amount", "max"),
        )
        .reset_index()
        .sort_values("average_fare")
    )
    airline_comparison = [
        AirlineStat(
            airline=str(row["airline"]),
            observations_count=int(row["observations_count"]),
            average_fare=round(float(row["average_fare"]), 2),
            min_fare=round(float(row["min_fare"]), 2),
            max_fare=round(float(row["max_fare"]), 2),
        )
        for _, row in airline_grp.iterrows()
    ]

    trend_grp = (
        sub.groupby("period")
        .agg(
            observations_count=("fare_amount", "count"),
            average_fare=("fare_amount", "mean"),
            min_fare=("fare_amount", "min"),
            max_fare=("fare_amount", "max"),
        )
        .reset_index()
        .sort_values("period")
    )
    route_trend = [
        RouteTrendPoint(
            period=str(row["period"]),
            observations_count=int(row["observations_count"]),
            average_fare=round(float(row["average_fare"]), 2),
            min_fare=round(float(row["min_fare"]), 2),
            max_fare=round(float(row["max_fare"]), 2),
        )
        for _, row in trend_grp.iterrows()
    ]

    recent_obs = (
        sub.sort_values(["travel_date", "id"], ascending=[False, False])
        .head(40)
        .assign(travel_date=lambda d: d["travel_date"].astype(str))
        .to_dict(orient="records")
    )

    return RouteAnalysisResponse(
        source_scope=source_scope,
        is_synthetic_benchmark=is_synth,
        selected_route=selected,
        available_routes=available_routes,
        route_summaries=route_summaries,
        airline_comparison=airline_comparison,
        route_trend=route_trend,
        observations_count=int(len(sub)),
        recent_observations=recent_obs,
    )


def get_dashboard_overview(
    db: Session,
    *,
    source_scope: str = "real_combined",
) -> DashboardOverviewResponse:
    """Aggregate real-time database statistics for the Overview Dashboard."""
    settings = get_settings()
    is_synth = source_scope == "synthetic"

    total_obs = db.query(FareObservation).count()
    ignav_cnt = (
        db.query(FareObservation)
        .filter(FareObservation.source_type == "api", FareObservation.is_synthetic.is_(False))
        .count()
    )
    csv_cnt = (
        db.query(FareObservation)
        .filter(FareObservation.source_type == "csv", FareObservation.is_synthetic.is_(False))
        .count()
    )
    synth_cnt = db.query(FareObservation).filter(FareObservation.is_synthetic.is_(True)).count()
    real_cnt = ignav_cnt + csv_cnt
    active_routes_count = db.query(Route).filter(Route.is_active.is_(True)).count()

    attempts = (
        db.query(CollectionAttempt)
        .order_by(CollectionAttempt.id.desc())
        .limit(10)
        .all()
    )
    status_summary = {
        "success": db.query(CollectionAttempt).filter(CollectionAttempt.status == "success").count(),
        "empty": db.query(CollectionAttempt).filter(CollectionAttempt.status == "empty").count(),
        "error": db.query(CollectionAttempt).filter(CollectionAttempt.status == "error").count(),
    }

    recent_activity = [
        {
            "id": a.id,
            "route": f"{a.origin_airport}-{a.destination_airport}" if a.origin_airport and a.destination_airport else "BATCH",
            "travel_date": a.travel_date.isoformat() if a.travel_date else None,
            "status": a.status,
            "offers_found": a.offers_found,
            "observations_saved": a.observations_saved,
            "error_code": a.error_code,
            "completed_at": a.completed_at.isoformat(),
        }
        for a in attempts
    ]

    index_res = calculate_price_index(
        db,
        IndexCalculateRequest(source_scope=source_scope, save_record=False),
    )

    df = _load_eligible_dataframe(db, source_scope=source_scope, outlier_filter_mode="none")
    avg_fare = round(float(df["fare_amount"].mean()), 2) if not df.empty else None
    routes_covered = int(df["route_code"].nunique()) if not df.empty else 0

    status_notes: List[str] = list(index_res.limitations_notes)
    if not settings.is_ignav_key_configured():
        status_notes.insert(
            0,
            "IGNAV_API_KEY is not configured in .env (still placeholder). Configure it to collect live Ignav fares.",
        )

    return DashboardOverviewResponse(
        source_scope=source_scope,
        is_synthetic_benchmark=is_synth,
        ignav_api_configured=settings.is_ignav_key_configured(),
        ignav_market=settings.ignav_default_market,
        overall_arithmetic_index=index_res.arithmetic_mean_index,
        overall_jevons_index=index_res.jevons_index,
        base_period=index_res.base_period,
        comparison_period=index_res.comparison_period,
        average_airfare=avg_fare,
        total_observations=total_obs,
        real_observations_count=real_cnt,
        ignav_observations_count=ignav_cnt,
        csv_observations_count=csv_cnt,
        synthetic_observations_count=synth_cnt,
        routes_covered=routes_covered,
        active_routes_count=active_routes_count,
        collection_status_summary=status_summary,
        monthly_trends=index_res.monthly_trend,
        recent_activity=recent_activity,
        status_notes=status_notes,
    )
