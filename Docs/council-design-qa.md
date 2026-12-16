# Council review: art direction, accessibility and QA

Final integrator repair note: the subsequent source revision calls `validateDates()` when rendering a restored saved plan, normalizes invalid stored theme preferences, wraps narrow header controls, and stacks form pairs below 420px. The standalone DOM verification includes regression checks for saved-date recovery and corrupt theme preferences. Earlier audit findings below describe the first revisions and should not be read as unresolved defects in the latest artifact. Full assistive-technology, zoom and multi-browser layout checks remain implementation release gates.

Reviewed on 25 October 2026. Roles: art director, accessibility reviewer and frontend QA reviewer. Sources inspected: the supplied project context, proposal pages covering modules/features/agents/stack/deliverables, and the current frontend source. This is a design recommendation and review plan, not a claim of browser verification.

## Recommendation: Field Notes

Build a travel planning workbench with the restraint of a printed itinerary. A short title, a visible trip brief, a dated schedule and a cost ledger should tell the whole story. Roamify's useful difference is a coherent plan; let that be the first meaningful thing on screen.

Desktop: compact navigation, editorial page title and explanatory sentence; then a narrow trip-brief column, a wide itinerary column, and a budget ledger. If three columns become cramped, combine the brief and budget into one side column. Keep the itinerary central. Put a thin route/arrival summary above the dated activities. Use ruled separators, small index numbers, generous line spacing and deliberate alignment. Corners should be modest, not every element rounded into a pill.

Mobile: one column, in this reading order: title, trip brief, budget summary, itinerary, stay/transport, assumptions. Provide a compact jump link to costs, but no fixed bar that can obscure validation messages or keyboard focus. Maintain at least 20px side gutters at 360px width.

Use Georgia for the page title, destination name and major section headings; use the system sans stack for forms, notes, navigation and prices. Use tabular figures for money. Body text should be at least 16px; practical supporting text 13–14px. Avoid miniature all-caps copy for essential instructions. A 38–48px desktop title is enough. No huge hero, floating agent avatars, glowing gradients, fabricated reviews or decorative dashboards. A plain wordmark is sufficient; this task does not require a new logo.

The active content should be a representative plan workspace rather than another marketing landing page. Show the planner, a result specimen, and a clear design-preview notice. In a standalone mockup, user edits may update local demo state but must not imply a real AI request was made.

## Theme tokens and contrast

The following ratios were computed in Node using sRGB linearization and relative luminance: `(lighter + 0.05) / (darker + 0.05)`. This is verification of these color pairs only, not a full accessibility certification.

| Token/use | Light | Dark |
|---|---|---|
| Page ground | `#F4F0E6` | `#181E1B` |
| Raised surface | `#FFFCF5` | `#222B25` |
| Primary ink | `#202B27` | `#EAE6DB` |
| Secondary ink | `#5E665F` | `#ADB7AD` |
| Primary action | `#355C47` | `#A6C5A0` |
| Text on action | `#FFFFFF` | `#18231C` |
| Warm semantic accent | `#8C442D` | `#E7B88E` |
| Essential control outline | `#7C837A` | `#7D8B7F` |

| Pair | Ratio |
|---|---:|
| Light ink / page ground | 12.85:1 |
| Light secondary ink / page ground | 5.21:1 |
| Light action text / primary action | 7.57:1 |
| Light accent / page ground | 6.19:1 |
| Dark ink / page ground | 13.58:1 |
| Dark secondary ink / page ground | 8.19:1 |
| Dark action text / primary action | 8.58:1 |
| Dark accent / page ground | 9.39:1 |
| Light control outline / raised surface | 3.81:1 |
| Dark control outline / raised surface | 4.08:1 |

Theme mode should start from the operating-system preference and allow an explicit Light/Dark choice. Persist that preference with a guarded `localStorage` read/write; file previews and privacy modes may deny storage. A single toggle must have an accessible name that tells users which action it performs, and update `aria-pressed` or use native radio inputs for explicit modes. Use CSS tokens, not hard-coded light colors in components. Set `color-scheme` so native date/select controls match. Print should use a light background and preserve the demo disclaimer.

## Content integrity

- Five destinations are grounded in the provided context: Hunza, Skardu, Murree, Swat, Lahore.
- Prices, hotel names, availability, weather and reviews are not established by the proposal. In the designer mockup, use bracketed placeholders for factual slots such as `[Hotel from catalog]`, `[PKR total]` and `[Forecast unavailable]`. Suggested marketing headlines are allowed, but avoid unsupported claims about competing products.
- If a sample trip uses an explicit example date, label it as an example input. Keep the output visibly illustrative. Dates and travel details must not look like a reservation.
- A map frame can say that the route/map will appear after an API result. Do not draw a fabricated geographic route as factual. No external image, font or CDN dependency belongs in the standalone artifact.
- Distinguish budget status using both text and color. Include meals/local transfer assumptions and the departure-city assumption beside costs. A plan that exceeds budget should say so plainly.
- Show weather unavailable/outside forecast range as an informative state, not invented sunshine. Do not show all eight agents as successful when the backend only supports a rule-based prototype.

## Interaction and accessibility acceptance tests

These are gates to verify against the final standalone file; the document itself does not assert they have passed.

| Area | Concrete acceptance |
|---|---|
| Standalone delivery | Open from disk with network disabled; no missing image/font/script, external stylesheet, `@import`, fetch requirement or build step. Exactly one named HTML deliverable with inline CSS and script. |
| Keyboard | Tab through all active controls in logical order. Focus visibly contrasts in both themes. No keyboard traps or clickable non-semantic divs. Skip link reaches main content. |
| Inputs | Every input/select has an explicit associated label. Trip limits and budget currency are visible. Errors use `aria-describedby`/`aria-invalid`; the first invalid field receives focus on submit. |
| Native validation | Empty fields, return before departure, zero people/budget and unsupported values cannot create a plausible plan. Retain the valid inputs while showing the error. |
| Theme | Toggle changes every surface, line, input and text treatment. Reload preserves an explicit choice if storage is available. With storage denied, toggle still works. Both modes remain readable with native date/select controls. |
| Status | Any local preview status is labelled as a simulation. Announce status changes through a short polite live region; announce errors without repeatedly reading the entire itinerary. |
| Dates and costs | Nights and calendar days are separate. Cost units are explicit: per person, per room/night, total. No fake percentage-complete indicator. |
| Layout | Check 360px, 720px and 1440px widths in both themes. No horizontal page scroll, clipped controls, overlapping cost figures or vanished action buttons. At 200% zoom, reading order and labels remain usable. |
| Motion | No autoplay decoration. Respect reduced motion; any smooth scrolling or transition is removed under that preference. |
| State coverage | Provide a representative draft/results view and document loading, empty inventory, weather unavailable, network failure, over-budget, saved/not-saved and optional mock receipt states in the frontend plan. |
| Copy | Buttons tell the truth: a mockup can say “Preview example plan”; it should not say “Confirm booking” for a display-only control. Save controls must either perform a local labelled preview action or be explicitly unavailable with a reason. |
| Print | Print removes controls and decorative panels, retains itinerary/cost assumptions and clearly marks the page as a design preview. |

## Two alternate directions to describe, not implement

- **Alpine technical:** slate `#243B45`, chalk `#F2F5F3`, system sans at two weights; route and transport lead above the day list.
- **City journal:** terracotta `#7B3F2B`, warm paper `#F5EBDD`, Georgia headings/system sans body; itinerary reads as a broad single-column travel journal with costs in a compact top ledger.

## Review decision

Proceed with Field Notes in light and dark themes. Preserve the functional frontend as the current prototype; deliver the standalone design and implementation plan as reviewable artifacts first. The later implementation must connect real API states to the same components rather than turning visual sample content into production defaults.

## Standalone code audit: first written version

Inspected `Docs/design/roamify-planner.html` source on 25 October 2026. No browser rendering or screen-reader execution is claimed. The implementation has a coherent three-column desktop composition, 720px stacking rule, retained 20px mobile gutter, one inline stylesheet, inline scripts, no required external assets, native labelled inputs, a skip link, guarded storage, explicit System/Light/Dark preference, theme-aware native controls, reduced-motion handling, bracketed sample prices and fictional stays, and honest weather/payment states.

The following concrete defects were reported to the implementation owner. This records the initial audit, not the final state after repairs:

| Priority | Finding | Correction / proof needed |
|---|---|---|
| P1 | Return-date custom validity is cleared only inside `build`, but after a range error normal native form submission is blocked before `submit` fires. Correcting the date can leave the form stuck. | Clear/recompute custom validity on departure/return input. Exercise invalid range -> corrected valid range -> regular submit, not only calling the handler directly. |
| P1 | Brief inputs remain editable during the two asynchronous delays. A new input makes the form dirty, then the old snapshot finishes and `render` clears the dirty flag and re-enables saving. The visible brief and saveable plan can disagree. | Disable brief controls during the build, or compare a revision/snapshot before committing a result and retain stale status if changed. Exercise editing during generation. |
| P2 | Calls to `$('body-column')` are no-ops because the element only has `class="body-column"`, not the requested ID. Busy state never reaches the accessibility tree. | Add a matching ID or select the element by class; verify `aria-busy` before and after generation. |
| P2 | Essential light input/select borders use `#C5C8BC` against `#FCFAF4`, only 1.63:1. The subtle background difference does not identify the field boundary reliably. | Use a dedicated control-outline token such as `#7C837A`; reserve the subtle line token for decorative separators. Recompute field/control contrast in both modes. |
| P2 | Print sets body white/black but leaves dark-theme surface and muted tokens intact. The receipt can retain a dark surface beneath inherited black text. | Override print tokens to light high-contrast values, independently of selected theme. |
| P2 | Print forcibly shows the receipt even if Ctrl+P is pressed before the receipt is populated. This produces a summary without trip details or costs. | Populate from the current plan before print or print the active populated view. Verify planner, saved view and receipt print paths. |

Additional refinements: field-specific date guidance and `aria-invalid`/`aria-describedby` are stronger than a native validation bubble alone; after an error state move focus to its heading rather than the generic result heading; use at least 13–14px supporting copy for practical notes where possible. A corrupt saved theme value should be normalized before applying `data-theme`, not just in the appearance select. These can be tested through code/DOM emulation, while actual layout at 360/720/1440px and zoom needs separate visual evidence.

Additional actual-color checks: secondary text `#5E665F` on wash `#E8EADC` is 4.87:1; dark secondary text `#ADB7AD` on wash `#2A352C` is 6.18:1. Dark field outline `#657066` on `#181E1B` is 3.28:1. These tested pairs pass their respective text or non-text thresholds.

## Repair re-audit

Re-read the updated standalone source. All six initial defects have explicit repairs: date input listeners clear/recompute the custom validity and expose a linked error; brief/scenario controls are disabled during generation and view switching is guarded; the busy-region ID now exists; a stronger control border token is applied; print overrides both theme token sets and respects the active hidden view. Supporting copy is larger, and a compact mobile estimate appears above the day list. Error/empty completion focuses the recovery button. These are source-verified changes, not a claim of rendered layout or screen-reader behavior.

Recomputed actual control pairs: `#7C837A` on light field `#FCFAF4` = 3.74:1; on light ground `#F4F0E6` = 3.43:1; `#7D8B7F` on dark field `#181E1B` = 4.73:1; on dark surface `#202923` = 4.19:1.

One remaining validation edge case was reported: after setting an invalid return date, opening a saved preview assigns valid date values programmatically but does not call `validateDates`. Old custom validity, `aria-invalid` and the visible date error can remain until another date input event. Recompute validation after loading saved fields. A low-impact robustness refinement is to normalize a corrupt persisted appearance value before the first inline theme application, so the select and actual appearance cannot disagree.

DOM emulation and viewport/zoom evidence remain separate verification work owned by the parent. This reviewer has not opened or rendered the artifact in a browser.
