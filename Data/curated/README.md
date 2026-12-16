# Reviewed catalog gate

The first public-source review batch is in `reviewed-options.json`, also included in the active catalog. It contains ten hotel/room and ten transport references across five destinations. They remain quote-only and availability-unverified; they are excluded from authoritative trip costing. See `Docs/m2-reviewed-options.md` for sources, observed price bases and limitations. Priced planning options remain explicitly fictional samples, including when imported into Firestore.

Prepare a candidate import separately from the working seed. Retain all five destination records for v1 compatibility. Each stay requires an observed whole-PKR room-night basis and capacity; each route requires a return fare from Islamabad; each activity requires an observed per-person visit basis. Keep source reference, observation date and explicit unverified availability. Unknown required prices must remain unpublished rather than guessed as zero.

Next data work: expand the first batch and obtain complete supplier quotes, including return fare/fees and occupancy, before making real listings eligible for costing. Multiple planning options and review metadata are implemented. Activity suitability fields exist but remain unreviewed; M3 ranking/substitution must wait for appropriate evidence. A structurally valid import is not proof of supplier accuracy.
