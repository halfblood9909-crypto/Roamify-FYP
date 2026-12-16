"""Versioned demo suitability policy, not road or operational safety advice."""
from datetime import timedelta
from Backend.schemas.catalog import Activity
from Agents.contracts import DayEligibility
from Agents.errors import PlanningOptionsError

# WMO codes, not condition-label substring matching. Ordinary drizzle is distinct
# from freezing drizzle. A >=60% precipitation chance also triggers preference.
ADVERSE_CODES = {56, 57, 65, 66, 67, 75, 82, 86, 95, 96, 97, 99}


def dated_options(trip, destination, forecast):
    records = [Activity.model_validate(r) for r in [*destination['activities'], *destination.get('activity_options', [])]]
    records = [r for r in records if r.provenance.availability != 'unavailable']
    weather = {day.date: day for day in forecast.days}
    decisions = []
    for offset in range((trip.end_date-trip.start_date).days+1):
        date = str(trip.start_date+timedelta(days=offset))
        day = weather.get(date)
        adverse = day is not None and (day.code in ADVERSE_CODES or
            (day.precipitation_probability is not None and day.precipitation_probability >= 60))
        allowed = [r for r in records if not adverse or (r.weather_suitability == 'indoor' and r.suitability_basis)]
        if not allowed:
            raise PlanningOptionsError('NO_ACTIVITY_OPTIONS', f'No suitable catalog activity is available on {date}. Try different dates; no attraction was invented.')
        if len(allowed) > 12:
            allowed = sorted(allowed, key=lambda r: (r.price, r.id))[:12]
        if day is None:
            reason = 'No forecast for this date; weather suitability is uncertain. No weather substitution claimed.'
        elif adverse:
            reason = f'Forecast code {day.code}; precipitation chance {day.precipitation_probability if day.precipitation_probability is not None else "unknown"}%. Indoor-labelled demo options preferred by policy.'
        else:
            reason = f'Forecast code {day.code}; no adverse-policy restriction. Opening/access conditions remain unverified.'
        decisions.append(DayEligibility(date=date, allowed_activity_ids=[r.id for r in allowed],
                                       restricted=bool(adverse), reason=reason))
    return records, decisions
