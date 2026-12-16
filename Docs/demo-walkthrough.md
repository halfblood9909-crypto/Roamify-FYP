> Historical local test milestone. Current default is real-only; see [current availability](real-only-conversion.md). Simulated workflows described below are not active in real mode.

# Roamify group demo — current local version

14 November 2026. Supplier API approval is not needed for this demo. Real payments and supplier reservations are not performed.

## Demo ka asaan tareeqa

1. `Start-Roamify.cmd` double-click karein. Website `http://localhost:3001/` par kholein. Demo ke baad `Stop-Roamify.cmd` se normal shutdown karein taake local accounts/trips ka export ho.
2. Trip Planner kholein. Destination, future dates, travellers aur **poore group** ka budget enter karein. Ya assistant mein Roman Urdu brief likh kar extracted details review karein. Suggested demo: Hunza, 2 nights, 3 people, PKR 100,000. Dates future honi chahiye.
3. Trip generate karein. Economy, Standard aur Premium cards compare karke **Choose** button se ek option select karein; baqi pages usi selection ko use karenge. Gemini successful ho to AI-assisted status dikhayein. Fallback aaye to usay clearly basic planning result batayein. Progress/cancel aur pending-trip resume available hain; recovery ko explain karne ke liye recorded test evidence use karein.
4. Accommodation, Transportation aur Activities pages par options/ranking dekhein. Demo priced options aur reviewed real supplier references ka farq batayein. Unknown supplier price ko confirmed ya free na kahein.
5. Weather page aur itinerary ke dated forecast dekhein. Outside-range ya unavailable weather ko uncertain hi explain karein. Weather road safety ki guarantee nahi.
6. Cost page par group breakdown aur demo-estimate label dikhayein. Real-price checker mein complete quote na hone ki reason dekhein. API keys na hone se real costing disabled hai; fake final prices generate nahi hotin.
7. Local test account create/sign in karein, trip save karein. Saved Trips se original trip dobara kholein. Kisi aur account ka trip accessible nahi hona chahiye.
8. Planner result par **Download itinerary PDF** dabayein. Original costs, dated activities aur forecast PDF mein aate hain. Print itinerary bhi available hai.
9. Payments page par demo acknowledgement tick karein aur Confirm demo trip dabayein. Saved, complete, within-budget, future trip chahiye. Koi card ya paisay charge nahi hote.
10. Invoicing mein stored demo receipt aur **Download receipt PDF** dikhayein. Receipt par no payment/no supplier booking clearly likha hai.

## Group members ko kya kehna hai

Roamify ka frontend/backend, 8 module pages, AI assistant, live weather, local login, saved trips, weather-aware/ranked planning, progress/recovery, demo confirmation aur direct PDF exports working hain. Economy/Standard/Premium comparison aur selected-plan save/PDF bhi implemented hain. Planner ki costing abhi labelled demo inventory se hoti hai. Real supplier browsing/reference evidence maujood hai, lekin complete live hotel/return-transport quotes ke liye approved supplier access abhi pending hai. Public online deployment bhi abhi verified nahi.

## Remaining work ko alag samjhein

- **Supplier access needed:** final hotel mandatory charges, group room quotes, both-leg complete bus fares and final quote validation. Setup is in `supplier-api-setup.md`.
- **Deployment access/configuration needed:** real Firebase project, HTTPS domain/hosting, server/worker supervision and live backup/security checks. Local emulator setup is not production deployment.
- **Optional enhancement:** explicit unscheduled free-time representation remains a documented follow-up; it is not silently treated as a zero-price real activity. Current planner either provides dated approved demo activities or reports no eligible options.
- Actual payment gateway/booking, maps and fully shaped native Urdu PDFs are not delivered in this release. Their inclusion requires an explicit scope decision and relevant provider/environment access.

Proof and detailed checks: `pdf-export.md`, `m6-release.md`, `m5-implementation.md`, `real-pricing-integration.md` and `supplier-api-setup.md`. Older plans describe historical milestones; use the current verified release record when presenting progress.
