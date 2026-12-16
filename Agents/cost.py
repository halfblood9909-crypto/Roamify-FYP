"""One authoritative arithmetic implementation; no LLM or provider access."""
from Backend.services.costing import calculate_costs


def cost_selection(trip, hotel, transport, activities):
    return calculate_costs(trip, hotel, transport, activities)
