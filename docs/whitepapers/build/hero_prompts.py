"""
Per-module gpt-image-1 prompts for the sovereign editorial hero rasters.

Each prompt is engineered for:
  - Sovereign/institutional aesthetic (deep navy + antique gold + ivory)
  - Coffee-table / award-winning print-quality look
  - Bespoke symbolic iconography unique to each module's mandate
  - No text, no lettering, no typography — pure symbolic composition
  - Square 1024x1024 at HD quality (upscaled at render-time if needed)
"""

from __future__ import annotations

PALETTE = (
    "Colour palette: deep midnight navy #0B1A2C, antique gold #C8A24C, "
    "ivory #EFE6D2, subtle bronze accents. Rich radial aurora glow. "
    "Editorial print-quality lighting. No text, no lettering, no captions."
)

STYLE = (
    "Sovereign institutional coffee-table book illustration, editorial "
    "print-quality, award-winning, symbolic heraldic composition, ornate "
    "but clean, deep shadows, gentle highlight rim-light, vignetted dark "
    "background, centered 1:1 composition. "
)

HERO_PROMPTS: dict[str, str] = {
    "korenet-api": (
        "A luminous antique-gold sovereign gateway arch rising from a deep "
        "navy floor; concentric golden transaction rails radiate outward "
        "through the arch, forming an orchestration plane. Small golden "
        "circuit nodes hover along the rails, connected by fine glowing "
        "filigree. A faint orbital ring passes behind the arch suggesting "
        "global scope. Ivory marble plinth at the base."
    ),
    "korechain": (
        "Two massive interlocked golden ledger chains suspended in mid-air "
        "against deep navy space — one chain glowing with cryptographic "
        "hash glyphs (abstract, no letters), the other chain translucent "
        "showing a database inner structure. A five-pointed gold star "
        "anchors them at the centre. Faint geometric validator mesh in "
        "the background forming a honeycomb of light."
    ),
    "koreid": (
        "A sovereign gold signet passport, open, emitting golden light and "
        "a soft holographic biometric iris above the crest; surrounded by "
        "an orbital ring of credential sigils (shields, keys, rosettes) "
        "drifting slowly on invisible tracks. Deep navy velvet backdrop "
        "with subtle guilloché pattern."
    ),
    "korevault": (
        "An immense sovereign vault door — circular, gold-rimmed, ornately "
        "inlaid — partially open to reveal an inner chamber of pure golden "
        "light and stacked ingots on terraced shelves. A quartet of sovereign "
        "keys float mid-air around the door on invisible axes. Deep navy "
        "marble chamber with soft spotlighting."
    ),
    "korepulse": (
        "A radiant golden heart-sigil at the centre emitting seven concentric "
        "pulse rings across deep navy space; each ring carries subtle "
        "telemetry sparks (ticks, curves, oscillations — no text). Small "
        "planetary nodes hover at the ring intersections suggesting a "
        "global signal bus."
    ),
    "sentinel": (
        "A sovereign all-seeing watchtower rendered in antique gold, "
        "floating above a sea of navy clouds; a laurel wreath encircles "
        "the tower's oculus, which glows with a vigilant eye. Faint "
        "golden enforcement lines radiate outward to distant corridors. "
        "Storm-lit dramatic sky behind."
    ),
    "gbcc": (
        "A majestic gold-latticed globe wrapped in golden correspondent "
        "banking corridors that arch between continents, each corridor "
        "studded with small rail-node beads. Translucent ISO envelope "
        "glyphs drift past in the foreground. Deep navy cosmic backdrop."
    ),
    "koreorchestrator": (
        "A sovereign conductor's dais at the centre of a golden orchestration "
        "spiral; fine golden baton traces arc outward to different persona "
        "figures (abstract gold silhouettes — issuer, beneficiary, custodian) "
        "on concentric rings. Soft spotlit stage, deep navy theatre."
    ),
    "lick": (
        "A sovereign signet crown ring inlaid with a central faceted gold "
        "gem; the ring floats above an open ceremonial key cradle with "
        "three protective laurel arcs. Streams of cryptographic filigree "
        "flow outward from the gem — no text. Deep navy chamber, warm "
        "ceremonial candle-glow."
    ),
    "koremesh": (
        "A stately gold satellite constellation orbiting a deep-navy Earth, "
        "each satellite connected by pale-gold quantum-resistant laser lines "
        "forming a tessellated mesh across the hemisphere. Subtle aurora "
        "belt arcs across the upper atmosphere. Cosmic deep-space backdrop."
    ),
    "korebridge": (
        "A grand double-arched sovereign bridge of antique gold spanning a "
        "deep navy chasm between two cliff-top vaults; the chasm below glows "
        "faintly with crypto-fiat liquidity currents. Atop the bridge, a "
        "single glowing atomic-swap medallion hovers, tethered by fine "
        "chains to both banks."
    ),
    "korecard": (
        "A single sovereign metal payment card tilted at a cinematic angle, "
        "milled from antique gold with a sunken navy chip; soft rim light "
        "catches the bevelled edge. A subtle holographic authentication "
        "glyph shimmers above the chip. Studio photography backdrop, deep "
        "navy velvet with single key-light."
    ),
    "kors-golive": (
        "A ceremonial sovereign ignition podium — nineteen concentric golden "
        "arming rings pulsing outward from a central activation column, each "
        "ring marked with faint heraldic sigils (no letters). Flames of "
        "pure golden light lift from the column into the navy sky above."
    ),
    "hummingbird": (
        "A precise gold-enamel hummingbird in mid-hover, wings blurred into "
        "sweeping golden arcs; a continuous stream of fine data-glyph "
        "filigree trails behind the bird and loops into an analytical aura "
        "around its body. Deep navy botanical backdrop with silhouetted "
        "leaves."
    ),
    "omniview": (
        "A grand sovereign five-lens oculus rendered in antique gold — "
        "concentric apertures stepping inward, each aperture revealing a "
        "different translucent ledger stratum of abstract financial "
        "imagery (balance scales, wire traces, chain links — no text). "
        "Deep navy observatory chamber."
    ),
    "quest": (
        "A sovereign command war-room: a round operational table of antique "
        "gold inlaid with a heraldic compass-rose, floating holographic "
        "campaign plates hovering above the table, each plate a faint "
        "golden tactical diagram. Deep navy fortress interior, warm "
        "lantern-glow."
    ),
    "koretreasury": (
        "A sovereign golden balance-scale crowning a stepped liquidity "
        "ladder; each rung of the ladder carries a different currency "
        "ingot (abstract bars of gold and navy enamel — no text). FX "
        "currents flow as golden ribbons around the scale. Deep navy "
        "chamber."
    ),
    "paylockx": (
        "An ultra-high-value sovereign multi-signature padlock of solid "
        "antique gold with four distinct heraldic keyholes arranged in a "
        "cross pattern; four ceremonial keys hover mid-approach, each on "
        "its own invisible axis. Surrounding aura of crypto-evidence "
        "filigree."
    ),
    "korenation": (
        "A grand sovereign heraldic map of a mythic nation rendered in "
        "antique gold on deep navy — continents stylised as ornate "
        "escutcheons, borders traced with filigree, jurisdictional "
        "corridors marked by golden rosettes. Crowned cartouche at top, "
        "laurel wreath at bottom."
    ),
    "koresettlement": (
        "A stately sovereign finality medallion at centre — thick antique "
        "gold disc inlaid with concentric SWIFT-wire motifs and an ISO "
        "envelope filigree; radiant golden settlement beams extend to four "
        "correspondent bank crests arrayed around the medallion. Deep "
        "navy tribunal chamber."
    ),
    "escrow": (
        "A sovereign covenant lock: a heavy antique-gold quadruple-keyed "
        "padlock suspended above an open ceremonial scroll of conditions; "
        "four condition sigils (time-glass, event-bell, oracle-orb, "
        "arbiter's gavel) orbit the lock on fine chains. Deep navy "
        "chancery chamber."
    ),
    "koreacademy": (
        "A sovereign academy chamber: a grand antique-gold laurel-wreath "
        "surrounding a five-tier stepped dais at the centre, each tier "
        "marked by a distinct heraldic sigil (shield, quill, compass, "
        "scales, crown) representing ascending levels of mastery. A "
        "ceremonial open book of golden filigree floats above the dais, "
        "emitting radiant beams to a ring of five ornate credential "
        "medallions orbiting on invisible axes. Deep navy vaulted library "
        "hall in the background with faint classical pillars."
    ),
    "korechain-certification": (
        "A ceremonial sovereign ledger tribunal: a massive antique-gold "
        "double-linked chain forms a laurel wreath around a central "
        "attestation seal inlaid with a five-pointed sovereign star; "
        "three smaller heraldic validator sigils orbit the seal, each "
        "suspended by fine gold tethers. A ceremonial scroll of proofs "
        "unfurls beneath the seal, carrying abstract Merkle-glyph "
        "filigree (no lettering). Deep navy council chamber backdrop "
        "with faint honeycomb validator mesh pattern."
    ),
    "korenet-certification-roles": (
        "A sovereign quadripartite council chamber: four grand "
        "antique-gold heraldic standards arrayed in a perfect cross "
        "formation around a central raised dais, each standard bearing "
        "a distinct ceremonial sigil — a hammer-and-anvil crossed over "
        "a gearwheel (Technical), a ceremonial quill crossed over a "
        "ledger scroll (Administrative), a sovereign sceptre crossed "
        "over a laurel-wreathed gavel (Governance), and a ship's wheel "
        "crossed over a corridor-arch (Operative). At the dais centre, "
        "four interlocking gold chains converge on a single five-pointed "
        "sovereign star medallion, with fine filigree cross-walks "
        "(no lettering) showing the composition of families. Four ornate "
        "corner cartouches. Deep midnight-navy vaulted council chamber "
        "with faint guilloch\u00e9 moir\u00e9 pattern behind."
    ),
    "agent-fleet-command-and-control": (
        "A ceremonial sovereign command bridge rendered in antique gold "
        "over deep midnight navy: a raised central dais bearing a circular "
        "heraldic medallion, flanked by six ornate golden persona standards "
        "arrayed in a crescent arc — each standard carrying a unique "
        "sigil (triage cross, tiger-claw shield, satellite constellation, "
        "field marshal's baton, guardian eye, sovereign compass). Fine "
        "gold filigree command-routing lines radiate from the dais to "
        "each standard; a single five-pointed sovereign star sits above "
        "the dais attesting authority. Orbital ring of gossamer gold "
        "lines suggesting inter-persona event-bus traffic. Deep navy "
        "vaulted war-room chamber with subtle guilloch\u00e9 pattern."
    ),
    "quest-training-harness": (
        "A sovereign training theatre rendered in antique gold and deep "
        "midnight navy: a semi-circular tiered coliseum of seven ornate "
        "golden rostra, each rostrum bearing a distinct campaign-phase "
        "sigil (plan scroll, quorum ring, rehearsal flame, arming key, "
        "observation eye, attestation seal, sovereign star). At the "
        "centre of the theatre a ceremonial dais holds a single "
        "attestation medallion glowing with pure gold light. Fine gold "
        "filigree arcs trace the path of a candidate operator from "
        "rostrum to rostrum, culminating in the central medallion. "
        "Deep navy marble coliseum floor; faint gold laurel wreath "
        "framing the composition."
    ),
}

# Atlas cover image prompt — separate composition, most ornate of all
ATLAS_COVER_PROMPT = (
    "The grand sovereign KoreNation heraldic atlas cover illustration: "
    "a magnificent antique-gold globe at the centre, encircled by three "
    "concentric orbital rings of interconnected module sigils (twenty-four "
    "distinct heraldic crests arrayed around the rings — vault doors, "
    "signet shields, scales, satellites, bridges, keys, etc., no text). "
    "Crowned at the apex by a five-pointed sovereign star. Flanked left "
    "and right by full laurel wreaths. Four ornate corner cartouches. "
    "Deep midnight navy velvet background with a subtle guilloché moire "
    "pattern. Award-winning coffee-table book cover, editorial print "
    "quality, museum-catalogue aesthetic. " + PALETTE
)

# Atlas interior spreads (each a distinct editorial plate)
ATLAS_INTERIOR_PROMPTS: dict[str, str] = {
    "atlas-constellation": (
        "A full-spread heraldic constellation map of the KoreNation "
        "ecosystem: twenty-four distinct gold sigils arrayed as stars in a "
        "night sky, connected by gossamer gold lines showing integration "
        "pathways; central bright sovereign sun-sigil anchors the map. "
        "Deep navy celestial backdrop with faint nebula dust."
    ),
    "atlas-jurisdictions": (
        "A ceremonial sovereign world map rendered in antique gold on deep "
        "navy: continents as ornate escutcheons, major financial capitals "
        "marked by heraldic rosettes with concentric radiation rings, "
        "correspondent banking corridors drawn as golden filigree arcs. "
        "Cartographic compass rose in lower-left; scale bar and latitude "
        "grid in faint gold."
    ),
    "atlas-governance": (
        "A sovereign governance tree rendered in antique gold — central "
        "trunk formed by a ceremonial sovereign crown at top, descending "
        "through a laurel-wreath council ring, splitting into multiple "
        "branches of authority (custody, signing, settlement, monitoring, "
        "activation), each branch terminating in a distinct ornate "
        "heraldic sigil. Deep navy court chamber background."
    ),
    "atlas-operational-flows": (
        "A grand sovereign operational-flow diagram: four concentric gold "
        "rings each representing a stage (ingest, authorise, orchestrate, "
        "settle) with golden arrows sweeping between them; a final "
        "evidence-anchor medallion at the outer edge. Deep navy engineering "
        "drafting-room aesthetic with faint blueprint grid."
    ),
}


def all_prompts() -> dict[str, str]:
    """Return a unified dict of slug -> prompt for all hero + atlas assets."""
    out = {slug: STYLE + p + " " + PALETTE for slug, p in HERO_PROMPTS.items()}
    out["atlas-cover"] = ATLAS_COVER_PROMPT
    for slug, p in ATLAS_INTERIOR_PROMPTS.items():
        out[slug] = STYLE + p + " " + PALETTE
    return out
