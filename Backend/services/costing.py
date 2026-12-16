"""Pure whole-PKR calculations. No network, credentials or model calls."""
from Backend.schemas.trip import TripRequest
from Backend.schemas.catalog import Stay, Transport, Activity
from Backend.schemas.costs import Costs, CostSummary


def calculate_costs(trip: TripRequest, hotel: Stay, transport: Transport,
                    activities: list[Activity]) -> CostSummary:
    nights = (trip.end_date - trip.start_date).days
    if not 1 <= nights <= 14 or len(activities) != nights + 1:
        raise ValueError('Cost calculation requires one activity per trip day.')
    rooms = (trip.people + hotel.room_capacity - 1) // hotel.room_capacity
    costs = Costs(
        accommodation=hotel.nightly_price * nights * rooms,
        transport=transport.return_price * trip.people,
        activities=sum(item.price for item in activities) * trip.people,
        meals=1500 * trip.people * (nights + 1),
    )
    total = sum(costs.model_dump().values())
    return CostSummary(rooms=rooms, costs=costs, total=total,
                       remaining=trip.budget - total, within_budget=total <= trip.budget)
