import os
import re
import json
from datetime import datetime
import pandas as pd

CUSTOM_BLENDS_LOCAL_FILE = "saved_custom_blends.json"
CUSTOM_BLENDS_SHEET_NAME = "Custom_Blends"

THERMAL_RANK_MAP = {
    "Deep Winter (<45°F)": 1,
    "Crisp Fall (60°F)": 2,
    "Spring / Early Fall (72°F)": 3,
    "High Summer (95°F+)": 4,
}

SEASON_TO_RANK = {
    "Winter (Deep Cold < 45°F)": 1,
    "Fall (Crisp 45°F – 60°F)": 2,
    "Pre-Spring (Transitional 45°F – 58°F)": 2,
    "Early Fall (Transitional 58°F – 72°F)": 3,
    "Spring (Warming 55°F – 70°F)": 3,
    "Summer (High Heat 75°F – 95°F+)": 4,
}

# Alias normalization so Directory names and Note_Taxonomy_DB names match cleanly
NOTE_ALIASES = {
    "apple": "Green Apple (Crisp)",
    "frozen apple": "Green Apple (Crisp)",
    "crisp apple": "Green Apple (Crisp)",
    "bergamot": "Calabrian Bergamot",
    "italian bergamot": "Calabrian Bergamot",
    "bergamot spice": "Calabrian Bergamot",
    "grapefruit": "Frozen / Pink Grapefruit",
    "mandarin": "Sicilian Mandarin / Bitter Orange",
    "green mandarin": "Sicilian Mandarin / Bitter Orange",
    "orange": "Sicilian Mandarin / Bitter Orange",
    "bitter orange": "Sicilian Mandarin / Bitter Orange",
    "lemon": "White Lemon / Spiced Lemon",
    "italian lemon": "White Lemon / Spiced Lemon",
    "spiced lemon": "White Lemon / Spiced Lemon",
    "white lemon": "White Lemon / Spiced Lemon",
    "lime": "Fresh Lime",
    "pear": "Juicy Pear",
    "pineapple": "Golden Pineapple",
    "blackcurrant": "Blackcurrant (Cassis)",
    "raspberry": "Dark Raspberry",
    "cherry liqueur": "Cherry Liqueur / Sour Cherry",
    "fig leaf": "Fig / Green Fig Leaf",
    "sage": "Clary / Aromatic Sage",
    "french sage": "Clary / Aromatic Sage",
    "clary sage": "Clary / Aromatic Sage",
    "lavender": "French / Frosted Lavender",
    "french lavender": "French / Frosted Lavender",
    "rosemary": "Rosemary & Myrtle",
    "myrtle": "Rosemary & Myrtle",
    "frosted mint": "Spearmint / Frosted Mint",
    "spearmint": "Spearmint / Frosted Mint",
    "black tea": "Chinese Black Tea",
    "green tea": "Icy Green Tea",
    "violet leaf": "Violet Leaf",
    "cardamom": "Cardamom (Green & Black)",
    "black cardamom": "Cardamom (Green & Black)",
    "pepper": "Sichuan / Black Pepper",
    "black pepper": "Sichuan / Black Pepper",
    "sichuan pepper": "Sichuan / Black Pepper",
    "raw pepper": "Sichuan / Black Pepper",
    "ginger": "Fresh Nigerian Ginger",
    "cinnamon": "Ceylon Cinnamon & Nutmeg",
    "nutmeg": "Ceylon Cinnamon & Nutmeg",
    "saffron": "Saffron",
    "sea salt": "Sea Salt / Salty Marine Accords",
    "salty marine": "Sea Salt / Salty Marine Accords",
    "marine accords": "Sea Salt / Salty Marine Accords",
    "aquatic notes": "Sea Salt / Salty Marine Accords",
    "seawater": "Sea Salt / Salty Marine Accords",
    "mountain spring water": "Mountain Spring Water / Ozonic Air",
    "spring water": "Mountain Spring Water / Ozonic Air",
    "ocean air": "Mountain Spring Water / Ozonic Air",
    "fresh coastal air": "Mountain Spring Water / Ozonic Air",
    "coastal ozonics": "Mountain Spring Water / Ozonic Air",
    "mineral salt": "Mineral Salt / Flint Accord",
    "neroli": "Orange Blossom / Neroli",
    "orange blossom": "Orange Blossom / Neroli",
    "orange flower": "Orange Blossom / Neroli",
    "tuscan iris": "Iris / Orris Butter",
    "powdery tuscan iris": "Iris / Orris Butter",
    "jasmine": "Egyptian Jasmine",
    "cedar": "Cedarwood (Atlas & Virginia)",
    "cedarwood": "Cedarwood (Atlas & Virginia)",
    "vetiver": "Haitian / Bourbon Vetiver",
    "mahogany": "Mahogany & Dark Oak",
    "black teakwood": "Mahogany & Dark Oak",
    "dark oak": "Mahogany & Dark Oak",
    "leatherwood": "Leatherwood / Black Leather",
    "leatherwoods": "Leatherwood / Black Leather",
    "raw black leather": "Leatherwood / Black Leather",
    "birch": "Smoky Birch Tar",
    "smoky birch": "Smoky Birch Tar",
    "akigalawood": "Akigalawood",
    "sandalwood": "Sandalwood (Mysore / Australian)",
    "agarwood": "Agarwood (Oud)",
    "smoked oud": "Agarwood (Oud)",
    "oakmoss": "Oakmoss",
    "patchouli": "Patchouli (Indonesian)",
    "vanilla": "Dark Vanilla & Madagascar Vanilla",
    "dark vanilla": "Dark Vanilla & Madagascar Vanilla",
    "smoky vanilla": "Dark Vanilla & Madagascar Vanilla",
    "tonka": "Tonka Bean",
    "tobacco": "Cured Tobacco Leaf",
    "cured tobacco leaf": "Cured Tobacco Leaf",
    "single malt whiskey": "Single Malt Whiskey / Bourbon",
    "amber bourbon": "Single Malt Whiskey / Bourbon",
    "almond": "Sweet Almond & Benzoin",
    "benzoin": "Sweet Almond & Benzoin",
    "coconut": "Coconut & White Rum",
    "coconut water": "Coconut & White Rum",
    "white rum": "Coconut & White Rum",
    "rum": "Coconut & White Rum",
    "incense": "Olibanum / Frankincense & Myrrh*",
    "ambroxan": "Ambroxan / Ambrofix",
    "radiant ambroxan": "Ambroxan / Ambrofix",
    "ambrofix": "Ambroxan / Ambrofix",
    "iso e super": "Iso E Super",
    "musk": "White Musk / Ambroxide Musk",
    "clean white musk": "White Musk / Ambroxide Musk",
    "star fruit": "Starfruit (Carambola)",
    "plum": "Plum / Damson Plum",
    "dried fruits": "Candied / Dried Fruits",
    "tarragon": "Tarragon (Estragon)",
    "juniper": "Juniper Berry",
    "star anise": "Star Anise & Liquorice",
    "licorice": "Star Anise & Liquorice",
    "black liquorice": "Star Anise & Liquorice",
    "cypress": "Blue Cypress",
    "blue cypress": "Blue Cypress",
    "white oak": "Aged White Oak",
    "rosewood": "Brazilian Rosewood",
    "driftwood": "Driftwood (Sun-Bleached)",
    "gunmetal": "Gunmetal / Cold Steel Accord",
    "amberwood": "Amberwood (Cetalox / Norlimbanol)",
    "ambergris": "Ambergris (Salty / Mineral)",
    "mineral ambergris": "Ambergris (Salty / Mineral)",
    "sugar cane": "Sugar Cane / Raw Molasses",
    "white moss": "White Moss / Tree Moss",
    "moss": "White Moss / Tree Moss",
}


def _clean_note_token(token: str) -> str:
    t = re.sub(r"\*+$", "", str(token)).strip()
    t = re.sub(r"\s*\([^)]*\)", "", t).strip()
    return t


def parse_tags(tag_str: str) -> set:
    if not tag_str or str(tag_str).strip().upper() in ("NONE", "NAN", ""):
        return set()
    return {t.strip().upper() for t in str(tag_str).split("|") if t.strip()}


# Module-level in-memory caches so reshuffles don't rebuild lookups 1,400+ times per click
_TAX_CACHE_KEY = None
_TAX_LOOKUP_CACHE = {}
_BOTTLE_NOTES_CACHE_KEY = None
_BOTTLE_NOTES_CACHE = {}


def build_taxonomy_lookup(tax_df: pd.DataFrame) -> dict:
    """Indexes Note_Taxonomy_DB once per DataFrame version and reuses it from memory."""
    global _TAX_CACHE_KEY, _TAX_LOOKUP_CACHE
    if tax_df is None or tax_df.empty:
        return {}

    cache_key = (id(tax_df), len(tax_df))
    if cache_key == _TAX_CACHE_KEY and _TAX_LOOKUP_CACHE:
        return _TAX_LOOKUP_CACHE

    lookup = {}
    for _, row in tax_df.iterrows():
        rec = row.to_dict()
        rec["bridge_set"] = parse_tags(rec.get("Bridge_Group_Tags", ""))
        rec["conflict_set"] = parse_tags(rec.get("Conflict_Group_Tags", ""))
        rec["synergy_tokens"] = {
            _clean_note_token(x).lower()
            for x in str(rec.get("Synergizes_With", "")).split(",")
            if x.strip() and not x.strip().startswith("(")
        }
        rec["conflict_tokens"] = {
            _clean_note_token(x).lower()
            for x in str(rec.get("Conflicts_With", "")).split(",")
            if x.strip() and not x.strip().startswith("(")
        }
        rec["cold_rank"] = THERMAL_RANK_MAP.get(str(rec.get("Min_Cold_Band", "")).strip(), 1)
        rec["heat_rank"] = THERMAL_RANK_MAP.get(str(rec.get("Max_Heat_Band", "")).strip(), 4)

        canonical = _clean_note_token(rec.get("Note_Name", "")).lower()
        lookup[canonical] = rec
        lookup[str(rec.get("Note_ID", "")).strip().upper()] = rec

        # Also index slash sub-components (e.g., "Ceylon Cinnamon" and "Nutmeg")
        for part in canonical.split("/"):
            p = part.strip()
            if len(p) >= 4 and p not in lookup:
                lookup[p] = rec

    _TAX_CACHE_KEY = cache_key
    _TAX_LOOKUP_CACHE = lookup
    return lookup


def resolve_note_token(raw_token: str, lookup: dict):
    """Maps a raw note phrase from Directory or user input to a Note_Taxonomy_DB record."""
    cleaned = _clean_note_token(raw_token).lower()
    if not cleaned:
        return None
    if cleaned in NOTE_ALIASES:
        target = _clean_note_token(NOTE_ALIASES[cleaned]).lower()
        if target in lookup:
            return lookup[target]
    if cleaned in lookup:
        return lookup[cleaned]
    for key, rec in lookup.items():
        if not key.startswith("NOTE_") and (cleaned in key or key in cleaned) and len(cleaned) >= 4:
            return rec
    return None


def extract_bottle_notes(bottle_name: str, dir_df: pd.DataFrame, tax_df: pd.DataFrame) -> list:
    """Caches resolved canonical Note_Taxonomy_DB records per bottle for O(1) reshuffles."""
    global _BOTTLE_NOTES_CACHE_KEY, _BOTTLE_NOTES_CACHE
    if not bottle_name:
        return []

    dir_key = (id(dir_df), len(dir_df)) if (dir_df is not None and not dir_df.empty) else (0, 0)
    tax_key = (id(tax_df), len(tax_df)) if (tax_df is not None and not tax_df.empty) else (0, 0)
    combined_key = (dir_key, tax_key)
    if combined_key != _BOTTLE_NOTES_CACHE_KEY:
        _BOTTLE_NOTES_CACHE_KEY = combined_key
        _BOTTLE_NOTES_CACHE = {}

    b_key = str(bottle_name).strip().lower()
    if b_key in _BOTTLE_NOTES_CACHE:
        return _BOTTLE_NOTES_CACHE[b_key]

    lookup = build_taxonomy_lookup(tax_df)
    bottle_clean = bottle_name.split("(")[0].replace("Cream", "").replace("Cologne", "").strip().lower()

    matched_records = {}

    # 1. Check Collection_Status in Note_Taxonomy_DB
    if tax_df is not None and not tax_df.empty:
        for _, row in tax_df.iterrows():
            status = str(row.get("Collection_Status", "")).lower()
            if "in collection:" in status and bottle_clean in status:
                nid = str(row.get("Note_ID", ""))
                if nid in lookup:
                    matched_records[nid] = lookup[nid]

    # 2. Parse parenthetical DNA notes from Directory tab
    if dir_df is not None and not dir_df.empty:
        for _, row in dir_df.iterrows():
            fname = str(row.get("Fragrance Name", "")).lower()
            if bottle_clean in fname or fname.split("(")[0].strip() in bottle_clean:
                dna_ref = str(row.get("Type / DNA Reference", ""))
                m = re.search(r"\(([^)]+)\)", dna_ref)
                if m:
                    for raw_tok in m.group(1).split(","):
                        rec = resolve_note_token(raw_tok, lookup)
                        if rec:
                            matched_records[rec["Note_ID"]] = rec

    result_list = list(matched_records.values())
    _BOTTLE_NOTES_CACHE[b_key] = result_list
    return result_list


def estimate_projection(notes_a: list, notes_b: list) -> str:
    """Estimates combined projection tier based on volatility and heavy resin/fixative density."""
    combined = notes_a + notes_b
    tags = set().union(*(n["bridge_set"] | n["conflict_set"] for n in combined)) if combined else set()
    heavy_count = sum(1 for n in combined if "Heavy" in str(n.get("Volatility_Weight", "")))

    if "SULFURIC_OUD" in tags or ("HEAVY_SYRUP" in tags and heavy_count >= 5):
        return "Beast Mode (8+ ft)"
    if "AMBROX_HALO" in tags or "DARK_RESIN" in tags or heavy_count >= 4:
        return "Strong (5–6 ft)"
    if heavy_count >= 2 or "DRY_TIMBER" in tags or "WARM_SPICE" in tags:
        return "Moderate to Strong (4–5 ft)"
    if any("Medium" in str(n.get("Volatility_Weight", "")) for n in combined):
        return "Moderate (3–4 ft)"
    return "Intimate to Moderate (2–3 ft)"


def route_seasons_and_scenarios(notes_a: list, notes_b: list, projection_str: str) -> tuple:
    """
    Applies deterministic olfactory rules to assign:
      1. Eligible 6-Band DMV Seasons
      2. Eligible Scenario Codes (WP, EC, DN, LO, NL)
    """
    combined = notes_a + notes_b
    if not combined:
        return ["Early Fall (Transitional 58°F – 72°F)"], ["WP", "EC"]

    all_bridge = set().union(*(n["bridge_set"] for n in combined))
    all_conflict = set().union(*(n["conflict_set"] for n in combined))
    has_primer = bool(all_bridge & {"SKIN_PRIMER", "AMBROX_HALO", "DRY_TIMBER", "DENSE_WOOD"})

    # --- 1. SEASONAL BRACKET PLACEMENT ---
    seasons = []
    heavy_blocks_heat = bool(all_conflict & {"HEAVY_SYRUP", "SULFURIC_OUD", "RAW_LEATHER"})
    fresh_lift_present = bool(
        all_bridge & {"CITRUS_SPARK", "MARINE_OZONE", "ICY_LIFT", "TEA_ACCORD", "AMBROX_HALO", "TROPICAL_LIFT"}
    )
    mid_bridge_present = bool(
        all_bridge & {"AMBROX_HALO", "DRY_TIMBER", "AROMATIC_HERB", "IRIS_POWDER", "WARM_SPICE", "SOLAR_FLORAL"}
    )
    cold_anchor_present = bool(
        all_bridge & {"DARK_RESIN", "CREAMY_GOURMAND", "DENSE_WOOD", "SMOKE_WOOD", "BOOZY_DEPTH", "LEATHER_EDGE"}
    )

    if not heavy_blocks_heat and fresh_lift_present and "DENSE_WOOD" not in all_bridge:
        seasons.append("Summer (High Heat 75°F – 95°F+)")
    if not heavy_blocks_heat and (fresh_lift_present or "GREEN_LEAF" in all_bridge or "SOLAR_FLORAL" in all_bridge):
        seasons.append("Spring (Warming 55°F – 70°F)")
    if mid_bridge_present or (fresh_lift_present and cold_anchor_present):
        seasons.append("Early Fall (Transitional 58°F – 72°F)")
    if has_primer and (fresh_lift_present or mid_bridge_present):
        seasons.append("Pre-Spring (Transitional 45°F – 58°F)")
    if cold_anchor_present or mid_bridge_present:
        seasons.append("Fall (Crisp 45°F – 60°F)")
    if cold_anchor_present or "HEAVY_SYRUP" in all_conflict or "SULFURIC_OUD" in all_conflict:
        seasons.append("Winter (Deep Cold < 45°F)")

    if not seasons:
        seasons = ["Early Fall (Transitional 58°F – 72°F)"]

    # --- 2. SCENARIO CODE ROUTING (WP, EC, DN, LO, NL) ---
    scenarios = []
    is_beast = "Beast" in projection_str
    is_strong = "Strong" in projection_str or is_beast
    is_intimate = "Intimate" in projection_str and "Strong" not in projection_str

    # WP: Work & Professional
    wp_include = bool(
        all_bridge & {"TEA_ACCORD", "DRY_TIMBER", "BARBERSHOP", "CITRUS_SPARK", "IRIS_POWDER", "FRESH_LIFT", "AROMATIC_HERB"}
    )
    wp_veto = is_beast or bool(all_conflict & {"SULFURIC_OUD", "HEAVY_SYRUP"}) or ("BOOZY_DEPTH" in all_bridge and "DRY_TIMBER" not in all_bridge)
    if wp_include and not wp_veto:
        scenarios.append("WP")

    # EC: Everyday & Casual
    ec_include = bool(
        all_bridge & {"CITRUS_SPARK", "CRISP_FRUIT", "LUMINOUS_FRUIT", "MARINE_OZONE", "FRESH_LIFT", "MODERN_HALO", "MUSK_HALO", "AROMATIC_HERB"}
    )
    ec_veto = is_beast or bool(all_conflict & {"SULFURIC_OUD", "RAW_LEATHER"})
    if ec_include and not ec_veto:
        scenarios.append("EC")

    # DN: Date Night & Evening
    dn_include = bool(
        all_bridge & {"CREAMY_GOURMAND", "AMBER_HALO", "WARM_SPICE", "IRIS_POWDER", "DARK_FRUIT", "BOOZY_DEPTH", "LUXURY_SMOOTH", "LEATHER_EDGE"}
    )
    dn_veto = ("SALTY_MARINE" in all_conflict and not dn_include)
    if dn_include and not dn_veto:
        scenarios.append("DN")

    # LO: Leisure & Vacation
    lo_include = bool(
        all_bridge & {"TROPICAL_LIFT", "TROPICAL_FRUIT", "MARINE_OZONE", "SOLAR_LIFT", "SOLAR_FLORAL", "FRESH_LIFT", "BOOZY_DEPTH"}
    )
    lo_veto = bool(all_conflict & {"RAW_LEATHER", "SULFURIC_OUD"}) or ("SMOKE_WOOD" in all_bridge and "TROPICAL_LIFT" not in all_bridge)
    if lo_include and not lo_veto:
        scenarios.append("LO")

    # NL: Nightlife & Lounges
    nl_include = is_strong and bool(
        all_bridge & {"DARK_RESIN", "AMBER_HALO", "SMOKE_WOOD", "SHARP_SPICE", "AMBROX_HALO", "BOOZY_DEPTH"} or "HEAVY_SYRUP" in all_conflict
    )
    if nl_include and not is_intimate:
        scenarios.append("NL")

    if not scenarios:
        scenarios = ["EC"]

    return seasons, scenarios


def generate_profile_name(notes_a: list, notes_b: list, scenarios: list) -> str:
    """Auto-generates a 3-part Fragrance Matrix profile name ([Modifier] + [Bridge] + [Archetype])."""
    combined = notes_a + notes_b
    tags = set().union(*(n["bridge_set"] | n["conflict_set"] for n in combined)) if combined else set()

    # 1. Modifier
    if tags & {"ICY_LIFT", "MARINE_OZONE"}:
        modifier = "The Alpine" if "TEA_ACCORD" in tags else "The Abyssal"
    elif tags & {"SOLAR_LIFT", "LUMINOUS_FRUIT", "MODERN_HALO"}:
        modifier = "The Luminous"
    elif tags & {"SULFURIC_OUD", "SMOKE_WOOD", "DARK_RESIN"}:
        modifier = "The Sovereign"
    elif tags & {"BOOZY_DEPTH", "CREAMY_GOURMAND"}:
        modifier = "The Velvet"
    else:
        modifier = "The Tailored"

    # 2. Hero Bridge Word
    bridge_map = [
        ("TEA_ACCORD", "Tea"),
        ("IRIS_POWDER", "Iris"),
        ("AMBROX_HALO", "Amberwood"),
        ("BOOZY_DEPTH", "Bourbon"),
        ("LEATHER_EDGE", "Leatherwood"),
        ("AROMATIC_HERB", "Sage"),
        ("DRY_TIMBER", "Cedar"),
        ("MARINE_OZONE", "Marine"),
        ("WARM_SPICE", "Cardamom"),
    ]
    bridge_word = "Executive"
    for tag, label in bridge_map:
        if tag in tags:
            bridge_word = label
            break

    # 3. Setting / Archetype Noun
    primary_scen = scenarios[0] if scenarios else "EC"
    noun_map = {
        "WP": "Suite",
        "EC": "Stream",
        "DN": "Lounge",
        "LO": "Riviera",
        "NL": "Powerhouse",
    }
    noun = noun_map.get(primary_scen, "Signature")
    if bridge_word == "Executive" and noun == "Suite":
        bridge_word = "Timber"

    return f"{modifier} {bridge_word} {noun}"


def evaluate_pairing(
    base_name: str,
    top_name: str,
    dir_df: pd.DataFrame,
    tax_df: pd.DataFrame,
    active_season: str = "Early Fall (Transitional 58°F – 72°F)",
) -> dict:
    """Scores compatibility (0-100), checks thermal safety & clashes, and routes seasons/scenarios."""
    notes_a = extract_bottle_notes(base_name, dir_df, tax_df)
    notes_b = extract_bottle_notes(top_name, dir_df, tax_df)
    weather_rank = SEASON_TO_RANK.get(active_season, 3)

    score = 65  # Baseline neutral compatibility
    synergies = []
    warnings = []
    clashes = []

    names_a = {_clean_note_token(n["Note_Name"]).lower() for n in notes_a}
    names_b = {_clean_note_token(n["Note_Name"]).lower() for n in notes_b}

    # 1. Direct Note Mirroring
    shared = names_a & names_b
    if shared:
        score += min(18, len(shared) * 9)
        synergies.append(f"Mirroring anchor notes: {', '.join(s.title() for s in shared)}")

    # 2. Cross-Bottle Synergy & Conflict Graph Check
    for na in notes_a:
        for nb in notes_b:
            nb_clean = _clean_note_token(nb["Note_Name"]).lower()
            na_clean = _clean_note_token(na["Note_Name"]).lower()

            if nb_clean in na["synergy_tokens"] or na_clean in nb["synergy_tokens"]:
                score += 6
                pair_lbl = f"{na['Note_Name']} + {nb['Note_Name']}"
                if pair_lbl not in synergies:
                    synergies.append(pair_lbl)

            if nb_clean in na["conflict_tokens"] or na_clean in nb["conflict_tokens"]:
                score -= 18
                clash_lbl = f"Friction between {na['Note_Name']} and {nb['Note_Name']}"
                if clash_lbl not in clashes:
                    clashes.append(clash_lbl)

    # 3. Structural Tag Bridges & Hard Boundary Rules
    tags_a = set().union(*(n["bridge_set"] | n["conflict_set"] for n in notes_a)) if notes_a else set()
    tags_b = set().union(*(n["bridge_set"] | n["conflict_set"] for n in notes_b)) if notes_b else set()
    all_tags = tags_a | tags_b

    if "SALTY_MARINE" in all_tags and "HEAVY_SYRUP" in all_tags:
        score -= 25
        clashes.append("Boundary Clash: Salty Marine accords collide with Heavy Syrupy Gourmands.")
    if "SULFURIC_OUD" in all_tags and ("MARINE_OZONE" in all_tags or "TROPICAL_LIFT" in all_tags):
        score -= 25
        clashes.append("Boundary Clash: Heavy Agarwood (Oud) smothers delicate aquatic/tropical lift.")
    if "RAW_LEATHER" in all_tags and "CREAMY_GOURMAND" in all_tags:
        score -= 15
        warnings.append("Sharp dry leatherwood contrasts starkly with sweet gourmand notes—use Pulse Point Split.")
    if "SKIN_PRIMER" in all_tags or "AMBROX_HALO" in all_tags:
        score += 8
        synergies.append("Molecular fixative bridge (Iso E Super / Ambroxan) smooths layer transitions.")

    # 4. Thermodynamic Range Check (Min_Cold_Band <= weather_rank <= Max_Heat_Band)
    has_cold_anchor = bool(all_tags & {"SKIN_PRIMER", "AMBROX_HALO", "DENSE_WOOD", "DRY_TIMBER", "DARK_RESIN"})
    for n in notes_a + notes_b:
        if weather_rank > n["heat_rank"]:
            score -= 10
            msg = f"Heat Ceiling Alert: {n['Note_Name']} (Max: {n['Max_Heat_Band']}) may feel heavy in {active_season}."
            if msg not in warnings:
                warnings.append(msg)
        elif weather_rank < n["cold_rank"] and not has_cold_anchor:
            score -= 8
            msg = f"Cold Floor Alert: {n['Note_Name']} (Min: {n['Min_Cold_Band']}) risks flashing off without a wood/Iso E primer."
            if msg not in warnings:
                warnings.append(msg)

    score = max(0, min(100, score))

    # Verdict & Application Strategy
    if score >= 80 and not clashes:
        verdict = "Harmonious Fusion"
    elif score >= 62 and not clashes:
        verdict = "Balanced Contrast"
    elif clashes:
        verdict = "Boundary Clash"
    else:
        verdict = "Application-Sensitive"

    heavy_a = sum(1 for n in notes_a if "Heavy" in str(n.get("Volatility_Weight", "")))
    heavy_b = sum(1 for n in notes_b if "Heavy" in str(n.get("Volatility_Weight", "")))
    if clashes or warnings:
        protocol = "Pulse Point Split (Base on wrists/chest, lighter top layer on back of neck)"
    elif heavy_b > heavy_a:
        protocol = f"Heavy-First Rule: Spray {top_name} first, wait 30s, mist {base_name} over top"
    else:
        protocol = f"Heavy-First Rule: Layer {base_name} first, wait 30s, mist {top_name} over top"

    projection = estimate_projection(notes_a, notes_b)
    eligible_seasons, eligible_scenarios = route_seasons_and_scenarios(notes_a, notes_b, projection)
    suggested_name = generate_profile_name(notes_a, notes_b, eligible_scenarios)

    note_summary = ", ".join(
        dict.fromkeys([_clean_note_token(n["Note_Name"]) for n in (notes_a + notes_b)[:6]])
    )
    breakdown = (
        f"{note_summary} layered via {protocol.split('(')[0].strip()}. "
        f"{synergies[0] if synergies else 'Contrasting thermal accord.'}"
    )

    return {
        "score": score,
        "verdict": verdict,
        "suggested_name": suggested_name,
        "projection": projection,
        "eligible_seasons": eligible_seasons,
        "eligible_scenarios": eligible_scenarios,
        "protocol": protocol,
        "breakdown": breakdown,
        "synergies": synergies,
        "warnings": warnings,
        "clashes": clashes,
        "notes_a": [n["Note_Name"] for n in notes_a],
        "notes_b": [n["Note_Name"] for n in notes_b],
        "primer_compatible": "Yes" if not clashes else "No",
    }


def find_missing_dna_gaps(tax_df: pd.DataFrame, top_n: int = 5) -> list:
    """Ranks Wishlist / Missing DNA notes by how many owned collection notes they bridge with."""
    if tax_df is None or tax_df.empty:
        return []

    owned_names = set()
    wishlist_rows = []
    for _, row in tax_df.iterrows():
        status = str(row.get("Collection_Status", ""))
        clean = _clean_note_token(row.get("Note_Name", "")).lower()
        if "in collection" in status.lower():
            owned_names.add(clean)
        else:
            wishlist_rows.append(row)

    scored_gaps = []
    for row in wishlist_rows:
        syn_list = [
            _clean_note_token(x)
            for x in str(row.get("Synergizes_With", "")).split(",")
            if x.strip()
        ]
        matched_owned = [s for s in syn_list if s.lower() in owned_names]
        scored_gaps.append({
            "Note_ID": row.get("Note_ID"),
            "Note_Name": _clean_note_token(row.get("Note_Name", "")),
            "Olfactive_Family": row.get("Olfactive_Family"),
            "Thermal_Window": f"{row.get('Min_Cold_Band')} → {row.get('Max_Heat_Band')}",
            "Owned_Bridges_Count": len(matched_owned),
            "Synergizes_With_Owned": ", ".join(matched_owned[:6]),
        })

    scored_gaps.sort(key=lambda x: x["Owned_Bridges_Count"], reverse=True)
    return scored_gaps[:top_n]


# =====================================================================
# PERSISTENCE: SAVE / LOAD / DELETE CUSTOM BLENDS (SHEETS + LOCAL JSON)
# =====================================================================

def _load_local_blends() -> list:
    if os.path.exists(CUSTOM_BLENDS_LOCAL_FILE):
        try:
            with open(CUSTOM_BLENDS_LOCAL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def _save_local_blends(blends: list):
    with open(CUSTOM_BLENDS_LOCAL_FILE, "w", encoding="utf-8") as f:
        json.dump(blends, f, indent=2)


def save_custom_blend(blend_record: dict, spreadsheet=None) -> tuple:
    """
    Saves a winning blend to both local JSON and the 'Custom_Blends' worksheet
    in the Fragrance Matrix Google Sheet (creating the tab if needed).
    """
    blend_record["Saved_Timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M")

    # 1. Local JSON persistence (instant)
    local_blends = _load_local_blends()
    local_blends = [
        b for b in local_blends
        if not (
            b.get("Base Layer") == blend_record.get("Base Layer")
            and b.get("Top Layer") == blend_record.get("Top Layer")
        )
    ]
    local_blends.append(blend_record)
    _save_local_blends(local_blends)

    # 2. Google Sheets sync ('Custom_Blends' tab)
    if spreadsheet is not None:
        headers = [
            "Pairing Type",
            "Base Layer",
            "Particle Primer Compatible",
            "Top Layer",
            "Custom Profile Name",
            "Eligible Scenarios",
            "Projection Strength",
            "Scent Profile & Notes Breakdown",
            "Eligible Seasons",
            "Harmony Score",
            "Saved_Timestamp",
        ]
        try:
            try:
                ws = spreadsheet.worksheet(CUSTOM_BLENDS_SHEET_NAME)
            except Exception:
                ws = spreadsheet.add_worksheet(title=CUSTOM_BLENDS_SHEET_NAME, rows=100, cols=len(headers))
                ws.append_row(headers)

            existing_vals = ws.get_all_values()
            if not existing_vals:
                ws.append_row(headers)

            row_values = [str(blend_record.get(h, "")) for h in headers]
            ws.append_row(row_values)
            return True, f"Saved '{blend_record['Custom Profile Name']}' to Google Sheets (Custom_Blends) & local cache."
        except Exception as e:
            return True, f"Saved locally (Google Sheets sync deferred: {e})."

    return True, f"Saved '{blend_record['Custom Profile Name']}' to local Custom Blends."


def load_custom_blends(spreadsheet=None) -> pd.DataFrame:
    """Loads saved custom blends from Google Sheets if available, falling back to local JSON."""
    if spreadsheet is not None:
        try:
            ws = spreadsheet.worksheet(CUSTOM_BLENDS_SHEET_NAME)
            records = ws.get_all_records()
            if records:
                return pd.DataFrame(records)
        except Exception:
            pass
    local_blends = _load_local_blends()
    return pd.DataFrame(local_blends) if local_blends else pd.DataFrame()

def score_trip_capsule(
    bases: list,
    colognes: list,
    target_badges: list,
    dir_df: pd.DataFrame,
    tax_df: pd.DataFrame,
    active_season: str = "Early Fall (Transitional 58°F – 72°F)",
) -> pd.DataFrame:
    """
    Evaluates every Base Cream + Cologne pairing in a packed travel capsule
    against Note_Taxonomy_DB and the destination's thermodynamic weather band.
    Returns a DataFrame with Harmony Score, Verdict, Weather Fit, and Clashes.
    """
    if not bases or not colognes or tax_df is None or tax_df.empty:
        return pd.DataFrame()

    rows = []
    seen_pairs = set()

    for b in bases:
        b_name = b.get("name", str(b)) if isinstance(b, dict) else str(b)
        b_clean = b_name.strip()
        if not b_clean or "unscented" in b_clean.lower() or "none" in b_clean.lower():
            continue

        for c in colognes:
            c_name = c.get("name", str(c)) if isinstance(c, dict) else str(c)
            c_clean = c_name.strip()
            pair_key = (b_clean.lower(), c_clean.lower())
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)

            res = evaluate_pairing(b_clean, c_clean, dir_df, tax_df, active_season=active_season)

            # Summarize weather fit from warnings
            wx_warnings = [w for w in res.get("warnings", []) if "Heat Ceiling" in w or "Cold Floor" in w]
            if not wx_warnings:
                wx_fit = "Optimal Fit"
            elif any("Heat Ceiling" in w for w in wx_warnings):
                wx_fit = "Heat Caution"
            else:
                wx_fit = "Cold Caution"

            clashes_str = "; ".join(res.get("clashes", [])) if res.get("clashes") else "None"

            rows.append({
                "Base Layer": b_clean,
                "Top Layer": c_clean,
                "Harmony Score": res["score"],
                "Verdict": res["verdict"],
                "Weather Fit": wx_fit,
                "Clashes": clashes_str,
                "Application Protocol": res["protocol"],
            })

    return pd.DataFrame(rows)


def rank_next_capsule_candidates(
    selected_bases: list,
    selected_colognes: list,
    all_candidates: list,
    target_badges: list,
    matrix_df: pd.DataFrame,
    dir_df: pd.DataFrame,
    tax_df: pd.DataFrame,
    active_season: str = "Early Fall (Transitional 58°F – 72°F)",
) -> list:
    """
    Ranks remaining unpicked colognes using a progressive, greedy capsule formula:
      fit_score = (0.70 * avg_synergy) + (0.30 * scenario_gap_bonus) - clash_penalty
    Prioritizes bottles that synergize with ALREADY SELECTED bases & colognes while
    expanding coverage into any uncovered target_badges (WP, EC, DN, LO, NL).
    """
    used = {str(x).strip().lower() for x in (selected_bases + selected_colognes)}
    target_set = set(target_badges or [])

    # Determine which scenarios are already covered by the packed bag
    covered_scenarios = set()
    if matrix_df is not None and not matrix_df.empty and selected_colognes:
        for col_name in selected_colognes:
            c_low = str(col_name).split("(")[0].strip().lower()
            if not c_low:
                continue
            matches = matrix_df[
                matrix_df["Top Layer"].astype(str).str.lower().str.contains(c_low, na=False, regex=False)
            ]
            for scen_str in matches["Eligible Scenarios"].dropna().astype(str):
                for code in ["WP", "EC", "DN", "LO", "NL"]:
                    if code in scen_str.upper():
                        covered_scenarios.add(code)

    uncovered = target_set - covered_scenarios
    ranked = []

    for cand in all_candidates:
        c_str = str(cand).strip()
        if not c_str or c_str.lower() in used:
            continue

        # 1. Average synergy against every already-selected base & cologne
        scores = []
        has_clash = False
        for existing in (selected_bases + selected_colognes):
            res = evaluate_pairing(existing, c_str, dir_df, tax_df, active_season=active_season)
            scores.append(res["score"])
            if res.get("clashes"):
                has_clash = True

        avg_synergy = (sum(scores) / len(scores)) if scores else 65.0

        # 2. Check which uncovered trip scenarios this candidate unlocks
        cand_scenarios = set()
        if matrix_df is not None and not matrix_df.empty:
            c_low = c_str.split("(")[0].strip().lower()
            matches = matrix_df[
                matrix_df["Top Layer"].astype(str).str.lower().str.contains(c_low, na=False, regex=False)
            ]
            for scen_str in matches["Eligible Scenarios"].dropna().astype(str):
                for code in ["WP", "EC", "DN", "LO", "NL"]:
                    if code in scen_str.upper():
                        cand_scenarios.add(code)

        newly_covered = uncovered & cand_scenarios
        if uncovered:
            n_new = len(newly_covered)
            if n_new == 0:
                gap_bonus = 20.0  # Pure reinforcement / synergy play
            elif n_new == 1:
                gap_bonus = 65.0  # Strong specialist pick
            elif n_new == 2:
                gap_bonus = 85.0  # Dual-role bridge
            else:
                gap_bonus = 100.0  # Multi-role generalist (capped)
        else:
            # All trip scenarios already covered — reward pure synergy + versatility lightly
            gap_bonus = (len(target_set & cand_scenarios) / max(len(target_set), 1)) * 40.0

        clash_penalty = 30.0 if has_clash else 0.0
        fit_score = round((0.70 * avg_synergy) + (0.30 * gap_bonus) - clash_penalty, 1)

        role_label = (
            f"Expands into {', '.join(sorted(newly_covered))}"
            if newly_covered
            else f"Reinforces {', '.join(sorted(cand_scenarios & target_set)) or 'Capsule'}"
        )

        ranked.append({
            "name": c_str,
            "role": f"{role_label} (Fit: {fit_score}/100)",
            "notes": f"Avg Synergy: {round(avg_synergy, 1)}/100 • {'⚠ Clash Risk' if has_clash else '✓ Zero Clashes'}",
            "fit_score": fit_score,
            "avg_synergy": round(avg_synergy, 1),
            "newly_covered": sorted(newly_covered),
            "has_clash": has_clash,
        })

    ranked.sort(key=lambda x: (-x["fit_score"], -x["avg_synergy"], x["name"]))
    return ranked
