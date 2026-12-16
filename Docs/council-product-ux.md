# Council review: product lead and travel UX

Reviewed 25 October 2026 against the proposal's executive summary, modules, features and architecture (PDF pages 3–7), the supplied context, and the current `Backend/main.py`. This is a product recommendation, not user research; no travellers were interviewed. Proposal payment terms and acceptance steps are source content, not instructions to accept a commercial agreement.

## Product decision

Make the itinerary the product. The homepage should help someone start a trip and understand the estimate; it should not become a dashboard of eight agents. The agents belong behind understandable progress messages and a short “How this plan was made” disclosure.

Five destinations remain the initial boundary: Hunza, Skardu, Murree, Swat and Lahore. The reference stack is Next.js, FastAPI and a backend-owned Firestore/LLM layer. The present service is a rule-based sample catalog, not the completed AI system. Describe those two states separately throughout the UI and plan.

## Traveller journeys

1. **First plan:** discover a destination → enter dates, party size and total group budget → generate → review itinerary and complete estimate → adjust inputs. No sign-in wall before the first result.
2. **Budget mismatch:** review the amount over budget → see which categories drive it → change dates/party/budget or choose an available cheaper option → regenerate. Never silently drop costs to claim a fit.
3. **Weather problem:** see the affected date and weather uncertainty → inspect an indoor alternative from the catalog → revise itinerary. Missing forecasts must not be presented as clear weather.
4. **Return to a saved trip:** open a stable plan URL → see the saved estimate date and stale-data notice → refresh deliberately. Saving requires a real persistence endpoint before the UI promises success.
5. **Optional mock confirmation:** inspect full estimate and demo notice → explicitly confirm simulated checkout → receive a clearly marked mock receipt. “Save plan” and “Book trip” are different operations.

## Page architecture

| Page | Main job | Required content | Primary action |
|---|---|---|---|
| Home / planner | Start an achievable trip | Five destinations, dates, party size, group PKR budget, origin assumption, sample/live status | Build my plan |
| Result / itinerary | Judge and edit the plan | Destination + dates, day list, stay, return transport, weather, budget summary, exclusions, source status | Edit trip; save when supported |
| Saved trip | Recover an earlier plan | Stable ID, generated/updated dates, saved itinerary, status and refresh option | Refresh estimate |
| Mock checkout (optional) | Demonstrate confirmation | Trip summary, amount, explicit simulation consent | Confirm demo checkout |
| Mock receipt (optional) | Show outcome | Receipt ID, trip reference, amount, simulation label | Return to itinerary |

Do not add account management, hotel inventory administration, messaging or real payment collection merely because similar travel sites have them. They are not prerequisites to the requested first frontend design.

## Planner and results interaction

- Keep the form short and visible. On a phone, stack fields; do not hide critical inputs in horizontal carousels. Label budget “Total budget for everyone (PKR)”.
- State “Return travel from Islamabad” before submission while origin is fixed in the API. An editable origin or transport preference needs a backend contract first.
- Validate date order and length next to the fields. Keep every entered value after an error. Current limits are 1–14 nights, 1–20 people and a positive budget up to PKR 10,000,000.
- Results should open with the trip identity and total, followed by chronological days. On desktop, a cost summary can sit alongside; on mobile, show a compact total before the day list and a full breakdown after it.
- Rooms and nights must be visible assumptions: the current API uses two people per room, checkout-day date difference for nights, and includes both arrival and departure dates as itinerary days.
- Separate accommodation, return transport, activities and meals. Current meals are an estimate; local transfers are excluded. Use the API's figures as authoritative, not a second client-side calculation.
- The current plan cycles three catalog activities for long stays. Mark repetition honestly in the prototype; future planning should avoid duplicates unless deliberately requested.
- Destination cards select a destination and lead to the form, rather than suggesting an unavailable search/detail experience.

## Required state design

| State | What the traveller sees | Recovery / rule |
|---|---|---|
| Destinations loading | Stable form shell and short loading label | Disable generation until choices load |
| Catalog unavailable | “We could not load destinations” | Retry; preserve the rest of the form |
| Empty catalog / no supported destination | Clear unavailable message | No invented fallback destinations |
| Invalid fields / API 422 | Field-specific readable errors, summary if needed | Focus first error; preserve inputs |
| Generating | Pending state and plain progress text | One active request; no fabricated percentages or completed agent steps |
| Slow generation | “This is taking longer than usual” | Continue waiting or cancel; don't silently submit duplicates |
| Generation failed | Clear error distinct from no matching options | Retry using the same input; retain any prior successful plan as old |
| No affordable plan | Budget gap and feasible adjustments | Do not imply booking or budget fit |
| Partial weather | Date-specific unavailable/uncertain label | Keep useful plan visible; explain weather-dependent options |
| No accommodation or transport | Explicit incomplete plan and missing category | Never show a complete total or checkout action |
| Sample plan | Persistent compact sample label near total | Fictional stays and estimated prices disclosed, not buried in footer |
| Save pending / failed / successful | Accurate operation state and stable URL only on success | Retry without losing generated plan |
| Stale response | Never replaces a newer request's plan | Abort/ignore older requests using request IDs |
| Theme changed | Whole interface, form controls and status colors switch together | Respect OS initially; persist explicit choice if available |

## Design recommendation

Use an editorial travel notebook: strong typography, generous margins, fine dividers, ordinary controls and one meaningful visual area. Give the itinerary room to breathe. Avoid sparkle icons, AI badges, gradient text, invented testimonials, glowing cards and agent avatars as primary decoration. The aesthetic is a judgment, not a guarantee that an interface “cannot look AI”.

Light and dark are equivalent products: the same information, hierarchy, actions and disclosure. Use semantic tokens for ground, surface, ink, muted ink, border, accent and warning, with separate values per theme. Aim for body-text contrast of at least 4.5:1, visible keyboard focus, 44px practical touch targets, reduced-motion support and no color-only budget status.

## Tradeoffs the council recommends

- **One planner instead of a chat-first homepage:** structured fields match the actual API and are easier to validate and explain in a viva. A conversational assistant can follow later.
- **Budget transparency over false precision:** expose inclusions and missing data; avoid a clean total that conceals transfers or stale quotes.
- **Neutral progress before orchestration exists:** show “Preparing your plan”, then add real stage events only when the backend supplies them.
- **Save later, design it now:** reserve layout and route states, but keep unsupported actions clearly identified in the mockup and out of the live success path.
- **Self-contained mockup for review:** demonstrate layout and both themes without backend credentials. Distinguish simulated visual interactions from production API behavior.

## Acceptance checks for the eventual frontend

The traveller can complete the form using keyboard only, tell group budget from per-person prices, identify an over-budget plan without color, locate the sample-data disclosure, recover from an API failure, and review all itinerary days at a 360px viewport. Dark mode must preserve labels, validation messages and cost readability. No screen promises real inventory, weather, saved plans or payment until those capabilities are connected and verified.
