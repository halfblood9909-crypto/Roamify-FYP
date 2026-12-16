# Image-led frontend refresh

11 November 2026

Added original generated travel artwork through the built-in image generation tool. All final assets live in the project; no external image hosts or image API keys are required. Next.js serves responsive optimized images. Generated scenes are labelled as concepts, not real supplier/property photographs.

The homepage now has an asymmetrical five-destination image gallery and a scenic journey feature. All eight modules have image-led headings; accommodation, route, activity and checkout views use relevant artwork. Hover motion respects reduced-motion preferences, and print removes decorative images.

## Saved artwork and exact prompts

### forest

Saved: `Frontend/public/images/pine-retreat-v1.png`

Create one premium editorial travel photograph-style artwork, landscape aspect ratio 3:2. An inviting timber alpine lodge with warm amber windows tucked among tall pine trees on lush green slopes of northern Pakistan, a stone terrace and a little morning mist, cozy sophisticated adventure mood, crisp realistic natural details, muted emerald forest and warm cream palette, subtle golden early morning light. Wide composition with lodge right of center, atmospheric landscape on left; no people close-up, no text, signage, borders, collage, watermarks or UI. This is fictional travel inspiration, not a depiction of a named hotel. Produce a beautiful full-bleed asset for a high-end Pakistan travel website.

### road

Saved: `Frontend/public/images/mountain-road-v1.png`

Create one cinematic premium travel photograph-style artwork, landscape aspect ratio 3:2. A winding paved mountain road curves through dramatic rugged mountains and an aquamarine river valley in northern Pakistan, tiny distant tasteful cream-colored minibus on the road, expansive aerial viewpoint, dramatic but serene late-afternoon sun, natural earthy rock, turquoise river, dark forest-green shadows, fine realistic texture, depth and atmospheric perspective. Photographic realism, high-end travel magazine art direction. No text, logos, signage, UI, borders, collage or watermarks. Composition suitable for a wide transportation website banner; a safe inviting travel atmosphere, no dangerous driving. A generated visual travel concept.

### city

Saved: `Frontend/public/images/lahore-courtyard-v1.png`

Create one beautiful premium editorial travel photograph-style artwork, landscape aspect ratio 3:2. Lahore-inspired historic Mughal red-sandstone architecture with elegant arches, a distant mosque dome and minaret, a lush courtyard and a quiet warm street in the foreground, honey-colored afternoon light, rich terracotta, cream and deep forest-green accents. Romantic cultural travel photography, realistic architectural textures, expansive balanced framing with room for a heading overlay on the left. No readable lettering, text, logos, posters, UI, borders, collage or watermarks. This is an illustrative architectural travel concept, not an exact documentary photograph of a named attraction. Beautiful polished full-bleed image for a Pakistan travel website.

## Verification

16 frontend behavioural tests passed, including connected modules and weather isolation. Production build passed. Eight HTTP routes and the standalone live forecast passed. Browser visual review covered desktop at 1440px and mobile at 360px; the mobile homepage had no horizontal document overflow. Existing Gemini/weather clients and cost logic were not changed. Snapshot: `Docs/design/image-led-home-gallery.png`.

No new payment/receipt capability is implied by this visual refresh; those pages retain the documented backend-readiness states.

Final asset delivery check: 640px WebP responses were 69,012 bytes (retreat), 60,528 bytes (road) and 66,732 bytes (courtyard). Final live planner smoke returned HTTP 200 with available weather, verified server arithmetic and the existing truthful Gemini fallback state. No provider configuration or generation logic was changed in this visual task. Optional model availability remains independent of the image refresh.

