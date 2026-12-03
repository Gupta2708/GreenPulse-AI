"""Read-only API for the Part B air-quality results (see app/air.py)."""

from fastapi import APIRouter, HTTPException, Query

from . import air

router = APIRouter(prefix="/api/air", tags=["air quality"])


@router.get("/summary")
def air_summary() -> dict:
    """Headline figures, drivers (B1), warning skill (B2), trees (B3), fire trend (B4), limits and sources."""
    return air.summary()


@router.get("/season")
def air_season(station: str = Query("Patiala", min_length=2, max_length=80, description="Part of a monitor name, e.g. Patiala.")) -> dict:
    """Daily Oct-Nov 2026 series (unseen season): observed, model, model without fires, CAMS, upwind fires."""
    result = air.season(station)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No single monitor matches '{station}'. Available: {', '.join(air.stations())}.")
    return result


@router.get("/burn-seasons")
def air_burn_seasons() -> dict:
    """Oct-Nov of each year 2018-2026 at the four CPCB monitors, with trend statistics (B4)."""
    return air.burn_seasons()


@router.get("/warning")
def air_warning() -> dict:
    """Next-day unhealthy-air probability for the latest day in the dataset, per CPCB monitor, with skill (B2)."""
    return air.warning()
