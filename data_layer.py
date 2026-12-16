"""Data access, Google Drive synchronization, and state persistence layer."""

import json
import os
from config import NON_PAIRING_SHEETS, SARTORIAL_MAP, SCOPE
from google.oauth2.service_account import Credentials
import gspread
import pandas as pd
import streamlit as st

LOCKED_FITS_FILE = "locked_fits.json"

STANDALONE_MASTER = [
    {
        "Custom Profile Name": "The Crisp Blue Alpha",
        "Top Layer": "Alt. A (YSL Y DNA)",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, LO, NL",
        "Projection Strength": "Strong (5–6 ft / 4 sp cap)",
        "Scent Profile & Notes Breakdown": (
            "Green apple, fresh ginger, clary sage, and clean amberwood. Sharp,"
            " energetic workhorse."
        ),
        "Season_Sheet": "All-Season (6-Band Universal)",
    },
    {
        "Custom Profile Name": "The Luminous Modern Executive",
        "Top Layer": "Alt. Blue Fate (Blue Talisman DNA)",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, DN, LO",
        "Projection Strength": "Strong (5–6 ft / 3-4 sp cap)",
        "Scent Profile & Notes Breakdown": (
            "Juicy pear, bergamot, ginger, and radiant ambroxan/Akigalawood."
            " Modern luminous aura."
        ),
        "Season_Sheet": "Spring / Summer / Early Fall",
    },
    {
        "Custom Profile Name": "The Sovereign Society Executive",
        "Top Layer": "Givenchy Gentleman Society",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, DN, NL",
        "Projection Strength": "Strong (5–6 ft / 4 sp cap)",
        "Scent Profile & Notes Breakdown": (
            "Cardamom, French clary sage, wild narcissus, Haitian vetiver, and"
            " dark vanilla. Universal boardroom king."
        ),
        "Season_Sheet": "All-Season (6-Band Universal)",
    },
    {
        "Custom Profile Name": "The High-Tech Corporate Mind",
        "Top Layer": "Givenchy Pi Neo",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC",
        "Projection Strength": "Moderate (3–4 ft)",
        "Scent Profile & Notes Breakdown": (
            "Mandarin, bergamot, herbal myrtle, crystalline cedarwood, and"
            " patchouli. Clean tailored office cool."
        ),
        "Season_Sheet": "Pre-Spring / Spring / Early Fall",
    },
    {
        "Custom Profile Name": "The Modern Mineral Aristocrat",
        "Top Layer": "Valentino Uomo Born in Roma",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, DN",
        "Projection Strength": "Moderate (3–4 ft)",
        "Scent Profile & Notes Breakdown": (
            "Mineral salt accord, violet leaf, fresh ginger, aromatic sage, and"
            " smoky vetiver. Modern street-tailored edge."
        ),
        "Season_Sheet": "Pre-Spring / Spring / Early Fall",
    },
    {
        "Custom Profile Name": "The Alpine Aristocrat",
        "Top Layer": "Alt. Pristine (Aventus x BR540)",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, DN, NL",
        "Projection Strength": "Moderate to Strong (4–5 ft)",
        "Scent Profile & Notes Breakdown": (
            "Crisp pineapple, smoky birch, burnt sugar saffron, and radiant"
            " amberwood. Pristine modern luxury trail."
        ),
        "Season_Sheet": "Pre-Spring / Spring / Fall",
    },
    {
        "Custom Profile Name": "The Seductive Modern Barbershop",
        "Top Layer": "Gucci Guilty Pour Homme",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, DN",
        "Projection Strength": "Moderate (3 ft)",
        "Scent Profile & Notes Breakdown": (
            "Italian lemon, French lavender, orange blossom, and structured"
            " cedarwood/patchouli. Refined clean desk grooming."
        ),
        "Season_Sheet": "Pre-Spring / Spring / Early Fall",
    },
    {
        "Custom Profile Name": "The Luminous Imperial Tea",
        "Top Layer": "Alt. Reality (LV Imagination DNA)",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, LO",
        "Projection Strength": "Moderate (3–4 ft)",
        "Scent Profile & Notes Breakdown": (
            "Chinese black tea, Sicilian citrus, fresh ginger, and sparkling"
            " ambroxan. Spa-like executive refinement."
        ),
        "Season_Sheet": "Spring / High Summer / Early Fall",
    },
    {
        "Custom Profile Name": "The Modern Floral Executive",
        "Top Layer": "Alt. Identity (YSL MYSLF DNA)",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, DN",
        "Projection Strength": "Moderate (3–4 ft)",
        "Scent Profile & Notes Breakdown": (
            "Calabrian bergamot, orange blossom absolute, and crisp Ambrofix."
            " Tailored contemporary executive daily."
        ),
        "Season_Sheet": "Spring / Summer / Early Fall",
    },
    {
        "Custom Profile Name": "The Gunmetal Assassin",
        "Top Layer": "John Wick x Scentbird",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, DN, NL",
        "Projection Strength": "Moderate to Strong (4–5 ft)",
        "Scent Profile & Notes Breakdown": (
            "Cold gunmetal slide accord, spiced lemon, clary sage, and rich"
            " amber bourbon over cedar. Disciplined authority."
        ),
        "Season_Sheet": "Pre-Spring / Fall / Early Winter",
    },
    {
        "Custom Profile Name": "The Deep Abyssal Ocean",
        "Top Layer": "GA Acqua Di Gio Profondo",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, LO",
        "Projection Strength": "Strong (5–6 ft)",
        "Scent Profile & Notes Breakdown": (
            "Deep mineral marine notes, green mandarin, rosemary, and blue"
            " cypress. Waterfront and outdoor humidity defense."
        ),
        "Season_Sheet": "High Summer / Warm Spring",
    },
    {
        "Custom Profile Name": "The Golden Gourmand Sovereign",
        "Top Layer": "Givenchy Pi",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "No",
        "Eligible Scenarios": "DN, EC, WP",
        "Projection Strength": "Moderate to Strong (4–5 ft)",
        "Scent Profile & Notes Breakdown": (
            "Sweet almond, benzoin, tonka bean, and roasted vanilla."
            " Sentimental warmth for cold weather and close quarters."
        ),
        "Season_Sheet": "Crisp Fall / Deep Winter",
    },
    {
        "Custom Profile Name": "The Intimate Tobacco Seduction",
        "Top Layer": "D&G The One for Men",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "DN, WP",
        "Projection Strength": "Intimate to Moderate (2–3 ft)",
        "Scent Profile & Notes Breakdown": (
            "Warm cardamom, fresh ginger, cured tobacco, and cozy amber."
            " Close-proximity evening & date night benchmark."
        ),
        "Season_Sheet": "Early Fall / Crisp Fall / Deep Winter",
    },
    {
        "Custom Profile Name": "The Authentic Caribbean King",
        "Top Layer": "Creed Virgin Island Water",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "LO, EC",
        "Projection Strength": "Moderate (3–4 ft)",
        "Scent Profile & Notes Breakdown": (
            "Crisp Jamaican lime zest, coconut water, white rum, and sugar"
            " cane. High-heat resort and waterfront staple."
        ),
        "Season_Sheet": "High Summer / Vacation",
    },
    {
        "Custom Profile Name": "The Desert Oud Monarch",
        "Top Layer": "House of Kelam (HOK) Nomade Ember",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "No",
        "Eligible Scenarios": "NL, DN",
        "Projection Strength": "Nuclear / Beast Mode (8+ ft / 2 sp cap)",
        "Scent Profile & Notes Breakdown": (
            "Smoked agarwood, incense tears, sweet tart raspberry, and raw"
            " leather. Cold-weather formal evening galas."
        ),
        "Season_Sheet": "Deep Winter / Late Fall",
    },
    {
        "Custom Profile Name": "The Sovereign Agarwood Suite",
        "Top Layer": "House of Kelam (HOK) Oud Noir",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, DN, NL",
        "Projection Strength": "Strong (5–6 ft)",
        "Scent Profile & Notes Breakdown": (
            "Precious agarwood, rosewood, cardamom, Sichuan pepper, and smoky"
            " amber. Authority and evening depth."
        ),
        "Season_Sheet": "Deep Winter / Pre-Spring / Crisp Fall",
    },
    {
        "Custom Profile Name": "The Tactical Ambroxan Alpha",
        "Top Layer": "Dior Sauvage (EDT/EDP)",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, NL, LO",
        "Projection Strength": "Strong (5–6 ft / 3 sp cap)",
        "Scent Profile & Notes Breakdown": (
            "Calabrian bergamot, Sichuan pepper, geranium, and clean metallic"
            " ambroxan. Powerful projection engine."
        ),
        "Season_Sheet": "All-Season (6-Band Universal)",
    },
    {
        "Custom Profile Name": "The Mediterranean Blue Powerhouse",
        "Top Layer": "Versace Dylan Blue",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "No",
        "Eligible Scenarios": "WP, EC, NL, LO",
        "Projection Strength": "Strong (5–6 ft)",
        "Scent Profile & Notes Breakdown": (
            "Aquatic citrus, violet leaf, black pepper, ambroxan, and incense."
            " Clean modern power daily."
        ),
        "Season_Sheet": "Spring / Summer / Early Fall",
    },
    {
        "Custom Profile Name": "The Boozy Oak Aristocrat",
        "Top Layer": "B&BW Whiskey Reserve (Cologne)",
        "Pairing Type": "Standalone Solo Wear",
        "Base Layer": "None (Unscented Canvas)",
        "Particle Primer Compatible": "Yes",
        "Eligible Scenarios": "WP, EC, DN, LO",
        "Projection Strength": "Moderate to Strong (4–5 ft)",
        "Scent Profile & Notes Breakdown": (
            "Crisp red apple, single malt whiskey, and aged white oak barrel"
            " staves. Autumn stadium & lounge refinement."
        ),
        "Season_Sheet": "Early Fall / Crisp Fall",
    },
]


def get_fallback_dataframe():
  data = [
      {
          "Season_Sheet": "Early Fall (Transitional 58°F – 72°F)",
          "Pairing Type": "Body Cream Layer",
          "Base Layer": "Graphite Cream",
          "Particle Primer Compatible": "Yes",
          "Top Layer": "Givenchy Gentleman Society",
          "Custom Profile Name": "The Modern Herbal Executive",
          "Eligible Scenarios": "WP, DN",
          "Projection Strength": "Strong (5–6 ft / 4 sp cap)",
          "Scent Profile & Notes Breakdown": (
              "French sage mirrors Society sage; leatherwood grounds vetiver"
              " and cedarwood."
          ),
      },
      {
          "Season_Sheet": "Early Fall (Transitional 58°F – 72°F)",
          "Pairing Type": "Body Cream Layer",
          "Base Layer": "Mahogany Teakwood",
          "Particle Primer Compatible": "Yes",
          "Top Layer": "Alt. Blue Fate",
          "Custom Profile Name": "The Radiant Executive Timber",
          "Eligible Scenarios": "WP, DN, LO, NL",
          "Projection Strength": "Strong (5–6 ft)",
          "Scent Profile & Notes Breakdown": (
              "Juicy pear, fresh ginger, and orange blossom over rich mahogany"
              " and oak. Magnetic waterfront evening presence."
          ),
      },
      {
          "Season_Sheet": "Early Fall (Transitional 58°F – 72°F)",
          "Pairing Type": "Body Cream Layer",
          "Base Layer": "Graphite Cream",
          "Particle Primer Compatible": "Yes",
          "Top Layer": "Gucci Guilty Pour Homme",
          "Custom Profile Name": "The High-Style Executive",
          "Eligible Scenarios": "WP, DN, EC",
          "Projection Strength": "Moderate (3 ft)",
          "Scent Profile & Notes Breakdown": (
              "French lavender and lemon slice through thawing chill over"
              " structured leatherwood."
          ),
      },
      {
          "Season_Sheet": "Early Fall (Transitional 58°F – 72°F)",
          "Pairing Type": "Body Cream Layer",
          "Base Layer": "Mahogany Teakwood",
          "Particle Primer Compatible": "Yes",
          "Top Layer": "GA Acqua Di Gio Profondo",
          "Custom Profile Name": "The Oceanic Executive",
          "Eligible Scenarios": "WP, EC, LO",
          "Projection Strength": "Moderate to Strong (4–5 ft)",
          "Scent Profile & Notes Breakdown": (
              "Crisp mineral deep sea notes cut through rich timbers and"
              " frosted lavender. Waterfront & open air ready."
          ),
      },
      {
          "Season_Sheet": "Crisp Fall (45°F – 60°F)",
          "Pairing Type": "Body Cream Layer",
          "Base Layer": "Whiskey Reserve",
          "Particle Primer Compatible": "Yes",
          "Top Layer": "John Wick x Scentbird",
          "Custom Profile Name": "The Premium Lounge",
          "Eligible Scenarios": "DN, WP, NL, LO",
          "Projection Strength": "Moderate to Strong (4–5 ft)",
          "Scent Profile & Notes Breakdown": (
              "Amber bourbon and cedarwood lock directly onto whiskey and oak."
              " Warm stadium & chilly evening benchmark."
          ),
      },
      {
          "Season_Sheet": "Spring (Warming 55°F – 70°F)",
          "Pairing Type": "Cologne Mixology",
          "Base Layer": "Alt. Splish (D&G Light Blue)",
          "Particle Primer Compatible": "Yes",
          "Top Layer": "Alt. Reality (LV Imagination)",
          "Custom Profile Name": "The Sicilian Citrus Tea",
          "Eligible Scenarios": "EC, WP, LO",
          "Projection Strength": "Moderate (3–4 ft)",
          "Scent Profile & Notes Breakdown": (
              "Mandarin and grapefruit peel blend into black tea, ginger, and"
              " ambroxan."
          ),
      },
      {
          "Season_Sheet": "High Summer (75°F – 95°F+)",
          "Pairing Type": "Body Cream Layer",
          "Base Layer": "Ocean Cream",
          "Particle Primer Compatible": "Yes",
          "Top Layer": "Alt. Blue Fate (Blue Talisman)",
          "Custom Profile Name": "The Luminous Azure Sea",
          "Eligible Scenarios": "EC, WP, LO",
          "Projection Strength": "Moderate to Strong (4–5 ft)",
          "Scent Profile & Notes Breakdown": (
              "Juicy pear and Akigalawood float over coastal air and blue"
              " cypress."
          ),
      },
      {
          "Season_Sheet": "High Summer (75°F – 95°F+)",
          "Pairing Type": "Body Cream Layer",
          "Base Layer": "Freshwater Cream",
          "Particle Primer Compatible": "Yes",
          "Top Layer": "Creed Virgin Island Water",
          "Custom Profile Name": "The Caribbean Mountain Stream",
          "Eligible Scenarios": "LO, EC",
          "Projection Strength": "Moderate (3–4 ft)",
          "Scent Profile & Notes Breakdown": (
              "Lime zest, coconut water, and white rum gliding over mountain"
              " spring water and crisp bergamot."
          ),
      },
  ]
  return pd.DataFrame(data)


def clean_matrix_columns(df):
  col_map = {
      "Pairing Type": "Pairing Type",
      "Base Layer": "Base Layer",
      "Top Layer": "Top Layer",
      "Custom Profile Name": "Custom Profile Name",
      "Eligible Scenarios": "Eligible Scenarios",
      "Projection Strength": "Projection Strength",
      "Scent Profile & Notes Breakdown": "Scent Profile & Notes Breakdown",
      "Particle Primer Compatible": "Particle Primer Compatible",
  }
  for orig in df.columns:
    clean_orig = str(orig).strip()
    for standard in col_map:
      if (
          clean_orig.lower() == standard.lower()
          or standard.lower() in clean_orig.lower()
      ):
        df.rename(columns={orig: standard}, inplace=True)
        break
  return df


def _records_from_values(values):
  """Converts a 2D list of cell values from values_batch_get into a list of dicts."""
  if not values or len(values) < 2:
    return []
  raw_headers = [str(h).strip() for h in values[0]]
  records = []
  for row in values[1:]:
    if not any(str(cell).strip() for cell in row):
      continue
    rec = {}
    for idx, h in enumerate(raw_headers):
      if not h:
        continue
      rec[h] = row[idx] if idx < len(row) else ""
    records.append(rec)
  return records


@st.cache_resource
def get_spreadsheet_handle():
  """Caches a single gspread Spreadsheet handle across the session."""
  if "gcp_service_account" not in st.secrets:
    return None
  try:
    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"], scopes=SCOPE
    )
    client = gspread.authorize(creds)
    sheet_name = st.secrets.get("spreadsheet_name", "Fragrance Matrix")
    return client.open(sheet_name)
  except Exception:
    return None


@st.cache_data(
    ttl=1800, show_spinner="Syncing Fragrance Matrix (Batch Mode)..."
)
def fetch_all_workspace_data():
  """
  Downloads ALL worksheets from Fragrance Matrix in ONE single batch API call
  (values_batch_get), eliminating 12+ sequential round-trips to Google Sheets.
  """
  solo_df = pd.DataFrame(STANDALONE_MASTER)
  spreadsheet = get_spreadsheet_handle()
  if spreadsheet is None:
    return (
        pd.concat([get_fallback_dataframe(), solo_df], ignore_index=True),
        SARTORIAL_MAP,
        pd.DataFrame(),
        pd.DataFrame(),
        pd.DataFrame(),
    )

  try:
    worksheets = spreadsheet.worksheets()
    sheet_titles = [ws.title for ws in worksheets]
    # Single HTTP batch request for every tab in the workbook
    batch_resp = spreadsheet.values_batch_get(ranges=sheet_titles)
    value_ranges = batch_resp.get("valueRanges", [])

    all_dfs = []
    drive_sartorial = {}
    tax_df = pd.DataFrame()
    dir_df = pd.DataFrame()
    custom_df = pd.DataFrame()

    for title, vr in zip(sheet_titles, value_ranges):
      ws_title_lower = title.strip().lower()
      records = _records_from_values(vr.get("values", []))
      if not records:
        continue

      if "note_taxonomy" in ws_title_lower or "taxonomy" in ws_title_lower:
        tax_df = pd.DataFrame(records)
        continue

      if ws_title_lower == "directory":
        dir_df = pd.DataFrame(records)
        continue

      if ws_title_lower == "custom_blends":
        custom_df = pd.DataFrame(records)

      if "sartorial" in ws_title_lower:
        for r in records:
          p_name = str(
              r.get("Custom Scent Profile Name")
              or r.get("Custom Profile Name")
              or ""
          ).strip()
          base = str(
              r.get("Base Layer / Entity") or r.get("Base Layer") or ""
          ).strip()
          top = str(
              r.get("Top Layer / Partner") or r.get("Top Layer") or ""
          ).strip()

          opts = []
          for opt_idx in [1, 2, 3]:
            o_name = str(r.get(f"Option {opt_idx}: Palette Name") or "").strip()
            o_prim = str(
                r.get(f"Option {opt_idx}: Primary Swatch") or ""
            ).strip()
            o_acc = str(
                r.get(f"Option {opt_idx}: Highlight Swatch") or ""
            ).strip()
            o_sty = str(
                r.get(f"Option {opt_idx}: Styling Context") or ""
            ).strip()
            if o_name and o_prim and o_acc:
              opts.append({
                  "opt_num": opt_idx,
                  "name": o_name,
                  "primary": o_prim,
                  "accent": o_acc,
                  "styling": o_sty,
              })
          if opts:
            if p_name:
              drive_sartorial[p_name] = opts
            if base and top:
              drive_sartorial[f"{base} + {top}"] = opts
        continue

      if any(term in ws_title_lower for term in NON_PAIRING_SHEETS):
        continue

      w_df = pd.DataFrame(records)
      w_df["Season_Sheet"] = title
      w_df = clean_matrix_columns(w_df)
      all_dfs.append(w_df)

    full_sartorial = SARTORIAL_MAP.copy()
    full_sartorial.update(drive_sartorial)

    if all_dfs:
      master = pd.concat(all_dfs, ignore_index=True)
      master = master[
          master["Base Layer"].notna()
          & (master["Base Layer"].astype(str).str.strip() != "")
          & (master["Base Layer"].astype(str).str.strip().str.lower() != "nan")
      ]
      master.fillna("", inplace=True)
      combined = pd.concat([master, solo_df], ignore_index=True)
    else:
      combined = pd.concat([get_fallback_dataframe(), solo_df], ignore_index=True)

    return combined, full_sartorial, tax_df, dir_df, custom_df

  except Exception as e:
    st.sidebar.error(f"Google Drive Sync Notice: {e}")
    return (
        pd.concat([get_fallback_dataframe(), solo_df], ignore_index=True),
        SARTORIAL_MAP,
        pd.DataFrame(),
        pd.DataFrame(),
        pd.DataFrame(),
    )


def fetch_matrix_from_drive():
  combined, full_sartorial, _, _, _ = fetch_all_workspace_data()
  return combined, full_sartorial


def fetch_note_taxonomy():
  _, _, tax_df, _, _ = fetch_all_workspace_data()
  return tax_df


def fetch_directory_table():
  _, _, _, dir_df, _ = fetch_all_workspace_data()
  return dir_df


def fetch_custom_blends_table():
  _, _, _, _, custom_df = fetch_all_workspace_data()
  return custom_df


# ---------------------------------------------------------
# PERSISTENCE FOR DAILY LOCKED COMBINATIONS & PALETTES
# ---------------------------------------------------------
def load_locked_fits():
  if os.path.exists(LOCKED_FITS_FILE):
    try:
      with open(LOCKED_FITS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)
    except Exception:
      return {}
  return {}


def save_locked_fit(badge, fit_data):
  fits = load_locked_fits()
  fits[badge] = fit_data
  try:
    with open(LOCKED_FITS_FILE, "w", encoding="utf-8") as f:
      json.dump(fits, f, indent=2)
  except Exception as e:
    st.sidebar.warning(f"Could not save lock to disk: {e}")


def delete_locked_fit(badge):
  fits = load_locked_fits()
  if badge in fits:
    del fits[badge]
    try:
      with open(LOCKED_FITS_FILE, "w", encoding="utf-8") as f:
        json.dump(fits, f, indent=2)
    except Exception as e:
      st.sidebar.warning(f"Could not update disk locks: {e}")


# ---------------------------------------------------------
# PERSISTENCE FOR DAILY WEAR TRACKER & REPETITION FILTER
# ---------------------------------------------------------
WEAR_HISTORY_FILE = "wear_history.json"


def load_wear_history():
  if os.path.exists(WEAR_HISTORY_FILE):
    try:
      with open(WEAR_HISTORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)
    except Exception:
      return []
  return []


def log_wear(wear_entry):
  history = load_wear_history()
  history = [
      h
      for h in history
      if not (
          h.get("date") == wear_entry.get("date")
          and h.get("scenario") == wear_entry.get("scenario")
      )
  ]
  history.append(wear_entry)
  if len(history) > 60:
    history = history[-60:]
  try:
    with open(WEAR_HISTORY_FILE, "w", encoding="utf-8") as f:
      json.dump(history, f, indent=2)
    return True
  except Exception as e:
    st.sidebar.warning(f"Could not write wear history: {e}")
    return False


def get_recent_wears(days=3):
  import datetime

  history = load_wear_history()
  today = datetime.date.today()
  recent = []
  for h in reversed(history):
    d_str = h.get("date", "")
    try:
      h_date = datetime.date.fromisoformat(d_str)
      delta = (today - h_date).days
      if 0 <= delta <= days:
        top = h.get("top_layer", "")
        if top and top not in recent:
          recent.append(top)
    except Exception:
      continue
  return recent


# ---------------------------------------------------------
# PERSISTENCE FOR FAVORITE COMBINATIONS
# ---------------------------------------------------------
FAVORITES_FILE = "favorites.json"


def load_favorites():
  if os.path.exists(FAVORITES_FILE):
    try:
      with open(FAVORITES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)
    except Exception:
      return {}
  return {}


def toggle_favorite(profile_name, recipe_payload):
  favs = load_favorites()
  if profile_name in favs:
    del favs[profile_name]
    added = False
  else:
    favs[profile_name] = recipe_payload
    added = True
  try:
    with open(FAVORITES_FILE, "w", encoding="utf-8") as f:
      json.dump(favs, f, indent=2)
  except Exception as e:
    st.sidebar.warning(f"Could not update favorites: {e}")
  return added


def is_favorite(profile_name):
  favs = load_favorites()
  return profile_name in favs
