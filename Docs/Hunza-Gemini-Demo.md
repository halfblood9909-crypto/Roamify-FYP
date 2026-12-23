# Hunza presentation guide

Start Roamify with Start-Roamify.cmd and open the [Hunza demo](http://localhost:3001/demo). Keep the backend running and connect to the internet for Gemini and Open-Meteo.

1. Choose **Family**, set the group budget to PKR 235,000 and select Photography. Use today's departure and three nights for a four-day example.
2. Check the forecast dates and retrieval time. Click **Generate with Gemini** and allow 2–4 minutes. The local calculation remains available while the agents work.
3. Open **Inspect agent tool calls** after all seven agents finish. Compare Economy, Standard and Premium, then select a plan to show the activities and cost breakdown.
4. Change the travellers or budget. Try Solo, Couple, Family or Group, or enter 1–20 travellers and PKR 1–10,000,000. **Quick comparison** recalculates locally. Changing inputs clears the previous AI result. Run Gemini again for fresh agent selections.
5. The [main planner](http://localhost:3001/planner#trip-details) also supports Hunza for 1–3 nights. Choose **Generate 3 plans with Gemini**. **Check real quote readiness** is a separate supplier check.

## Weather and activities

The backend looks up Open-Meteo for Hunza by travel date and may reuse a forecast for 15 minutes. Clear through overcast days allow outdoor activities. Snow, rain, fog and other adverse conditions lead to indoor options. Missing dates are marked unavailable and use indoor alternatives without inventing conditions. Check opening hours, road access and travel times separately.

For three nights, days 2 and 3 are sightseeing days. For one night, both activities depend on transfer times. For two nights, the second visit is optional before departure.

## What the agents do

The supervisor checks requirements. Accommodation and Transport rank the available options by group cost. Weather reads the forecast. Activities chooses from eligible options using the selected interest. Itinerary assembles three validated bundles. Budget uses the server calculator and recommends the highest affordable tier, or none. A lower budget changes affordability. It does not discount the rates.

Hotel, transport, meal and activity prices are illustrative. This demo does not confirm availability, save a booking or charge anyone. The regular planner and its records remain separate.

If the internet fails, open [Roamify-Hunza-Offline.html](./Roamify-Hunza-Offline.html). It calculates three plans locally with indoor alternatives and no forecast or Gemini calls.
