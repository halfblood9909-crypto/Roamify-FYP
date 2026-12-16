# Open Horizons — redesign revision

User feedback: the first design lacked a hero, felt boxy, and did not provide the presentation quality expected for the FYP. This revision replaces the earlier Field Notes visual direction; the backend contract and data-integrity rules still apply.

| Previous problem | Change | UX/design reason |
|---|---|---|
| Planner dominated the first impression | Cinematic landscape hero with a large headline and clear “Plan my trip” action | Establish travel intent and provide one obvious entry point |
| Rectangular containers repeated everywhere | Open sections, circular day markers, rounded CTAs, restrained use of a single grouped budget panel | Use similarity and proximity for hierarchy without putting every item inside a box |
| Dense form beside dense results | Overlapping planning bar below hero; destination discovery then itinerary | Separate exploration, input and evaluation into a readable sequence |
| All headings had similar editorial weight | System sans headings with a contrasting Georgia italic phrase in the hero | Create a deliberate type scale and an expressive focal point |
| Cost ledger felt administrative | Rounded summary panel with the total, remaining budget and expandable assumptions | Keep price transparency while reducing first-glance detail |
| Saved/receipt screens competed with landing content | Hero/how-it-works/closing sections hide during saved-trip and receipt tasks | Give each task its own focus |

## New visual system

- Light ground `#F6F8F5`, ink `#162B25`, forest action `#24533E`, lime hero CTA `#D3F58A`.
- Dark ground `#101B17`, ink `#F0F4EB`, sage action `#C9ED9C`.
- Major text: system sans, semibold, tight tracking. Hero emphasis: Georgia italic. Supporting labels retain clear contrast and visible keyboard focus.
- Desktop rhythm: generous hero → overlapping brief → open destination row → chronological itinerary + budget → three-step explanation → closing action.
- Responsive form: six columns at wide widths, three at medium, two on mobile; destination and submit span the mobile form. Native date controls remain labelled.
- Surface grouping is purposeful: planner inputs and cost summary have shared surfaces; destination choices and itinerary remain open.
- Motion stays modest and respects the system reduced-motion preference for CSS scrolling/transitions. The offline loading sequence remains explicitly simulated.

These are design decisions and expected UX benefits, not measured conversion or usability-study results.

## Hero asset

Built-in image-generation tool used. Saved project asset: `D:\roamify\Docs\design\roamify-hero-v2.png`. The image is also embedded as a data URI inside the standalone HTML, so the design remains offline and self-contained. It is labelled as a generated landscape concept, not an actual location photograph.

Prompt: “Create an original premium travel website hero photograph concept, landscape 16:9 wide. A cinematic aerial view across an immense turquoise alpine lake in northern Pakistan inspired by Attabad Lake, jagged Karakoram mountains, lush green foreground at lower right, realistic natural rock and lake textures, very fine atmospheric haze, fresh late-afternoon sunlight, restrained teal, forest green and warm cream highlights. Composition: huge mountain ridge and dramatic depth on RIGHT two thirds, quieter darker mountain slope and lake on LEFT for white headline overlay; wide open composition, no people, no buildings, no logos, no words, no typography, no graphic UI, no frames. High-end outdoor travel magazine photography, credible and inviting rather than fantasy, slight film grain. It is a generated illustrative landscape, not documentation of a specific exact real location.”

## Functional boundary

The existing local sample planner, date validation, stale-result handling, budget calculation, save/reopen, failure states and mock confirmation remain. No API, live weather, bookings or real payments were added by this visual revision. The Next.js production prototype is unchanged; this is the revised design artifact.

Verification is recorded in `verification.md`. Automated checks cover interaction logic and representative light/dark color pairs; full multi-browser/assistive-technology checks remain production release gates.
