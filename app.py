import streamlit as st
import datetime
import random
import pandas as pd
from PIL import Image
import base64
import io
import re

# Import modular components
from config import (
    ICON_B64, CUSTOM_CSS, PRESET_CITIES, SCENARIO_OPTIONS,
    DEFAULT_PALETTE
)
from weather_engine import (
    get_comprehensive_weather, get_trip_weather,
    search_city_geocoding, reverse_geocode_coords, evaluate_thermodynamic_band
)
try:
    from weather_engine import get_weekly_forecast
except ImportError:
    import requests as _req

    @st.cache_data(ttl=1800)
    def get_weekly_forecast(lat, lon, days=7):
        url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&daily=temperature_2m_max,temperature_2m_min,apparent_temperature_max,"
            "apparent_temperature_min,precipitation_probability_max,wind_speed_10m_max"
            f"&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone=auto&forecast_days={days}"
        )
        try:
            r = _req.get(url, timeout=8).json()
            daily = r.get("daily", {})
            dates = daily.get("time", [])
            highs = daily.get("temperature_2m_max", [])
            lows = daily.get("temperature_2m_min", [])
            app_highs = daily.get("apparent_temperature_max", [])
            app_lows = daily.get("apparent_temperature_min", [])
            rain_probs = daily.get("precipitation_probability_max", [])
            winds = daily.get("wind_speed_10m_max", [])

            forecast_days = []
            for i in range(len(dates)):
                hi = float(highs[i]) if i < len(highs) else 65.0
                lo = float(lows[i]) if i < len(lows) else 50.0
                app_hi = float(app_highs[i]) if i < len(app_highs) else hi
                app_lo = float(app_lows[i]) if i < len(app_lows) else lo
                rain = int(rain_probs[i]) if i < len(rain_probs) else 0
                wind = float(winds[i]) if i < len(winds) else 5.0

                day_temp = round((hi * 0.7) + (lo * 0.3), 1)
                day_feel = round((app_hi * 0.7) + (app_lo * 0.3), 1)
                primary_band = evaluate_thermodynamic_band(day_temp, day_feel)
                morning_band = evaluate_thermodynamic_band(lo, app_lo)

                forecast_days.append({
                    "date": dates[i],
                    "temp": day_temp,
                    "high": hi,
                    "low": lo,
                    "wind_chill": day_feel,
                    "rain_chance": rain,
                    "wind": wind,
                    "band": primary_band,
                    "swing_pivot": morning_band if morning_band != primary_band else None,
                })
            return forecast_days
        except Exception:
            return []

try:
    from data_layer import (
        fetch_all_workspace_data, fetch_matrix_from_drive, load_locked_fits,
        save_locked_fit, delete_locked_fit,
        load_wear_history, log_wear, get_recent_wears,
        load_favorites, toggle_favorite, is_favorite,
        fetch_note_taxonomy, fetch_directory_table, fetch_custom_blends_table,
        get_spreadsheet_handle
    )
    HAS_BATCH_LOADER = True
except ImportError:
    from data_layer import (
        fetch_matrix_from_drive, load_locked_fits,
        save_locked_fit, delete_locked_fit,
        load_wear_history, log_wear, get_recent_wears
    )
    HAS_BATCH_LOADER = False
    def load_favorites(): return {}
    def toggle_favorite(p, r): return False
    def is_favorite(p): return False
    def fetch_note_taxonomy(): return pd.DataFrame()
    def fetch_directory_table(): return pd.DataFrame()
    def fetch_custom_blends_table(): return pd.DataFrame()
    def get_spreadsheet_handle(): return None

try:
    from note_engine import (
        evaluate_pairing, save_custom_blend,
        load_custom_blends, find_missing_dna_gaps,
        score_trip_capsule, rank_next_capsule_candidates
    )
    HAS_NOTE_ENGINE = True
    HAS_TRIP_SCORER = True
except ImportError:
    rank_next_capsule_candidates = None
    HAS_TRIP_SCORER = False
    try:
        from note_engine import (
            evaluate_pairing, save_custom_blend,
            load_custom_blends, find_missing_dna_gaps
        )
        HAS_NOTE_ENGINE = True
    except ImportError:
        HAS_NOTE_ENGINE = False

from trip_engine import (
    get_capsule_recommendations, generate_all_playbook_combinations,
    load_saved_trips, save_trip, delete_saved_trip
)
try:
    from trip_engine import extract_packed_items, filter_matrix_by_trip
except ImportError:
    def extract_packed_items(trip_data):
        return [], []
    def filter_matrix_by_trip(matrix_df, trip_data):
        return matrix_df
try:
    from trip_engine import build_progressive_capsule, get_all_unique_colognes
    HAS_PROGRESSIVE_TRIP = True
except ImportError:
    HAS_PROGRESSIVE_TRIP = False

# Import transition engine with resilient fallback
try:
    from transition_engine import evaluate_scenario_transition
except ImportError:
    try:
        from transition_engine import evaluate_evening_transition as evaluate_scenario_transition
    except ImportError:
        def evaluate_scenario_transition(prev_scent, new_scent, prev_badge="DAY", new_badge="TARGET"):
            return {
                "status": "✨ Clean Neutral Bridge",
                "badge_color": "#58A6FF",
                "headline": f"{prev_badge} ➔ {new_badge} Shift",
                "guidance": f"Residual drydown of {prev_scent.split('(')[0].strip()} provides a subtle background canvas for {new_scent.split('(')[0].strip()}.",
                "protocol": "Apply 2–3 sprays to pulse points. If earlier projection is still assertive on clothes, target fresh skin only."
            }

from zoneinfo import ZoneInfo

# Optional GPS Geolocation & Client Timezone Detection
try:
    from streamlit_js_eval import get_geolocation, streamlit_js_eval
    HAS_GEOLOCATION = True
except ImportError:
    HAS_GEOLOCATION = False


def resolve_client_timezone():
    """
    Detects user device/phone IANA timezone once per session and caches it in
    st.session_state so subsequent tab switches never wait on JS iframe round-trips.
    """
    fallback_tz = "America/New_York"
    if "cached_device_tz" in st.session_state and st.session_state.cached_device_tz:
        return ZoneInfo(st.session_state.cached_device_tz)
    if not HAS_GEOLOCATION:
        return ZoneInfo(fallback_tz)
    try:
        device_tz_str = streamlit_js_eval(
            js_expressions="Intl.DateTimeFormat().resolvedOptions().timeZone",
            key="device_tz_eval"
        )
        if device_tz_str and isinstance(device_tz_str, str):
            tz_clean = device_tz_str.strip()
            st.session_state.cached_device_tz = tz_clean
            return ZoneInfo(tz_clean)
    except Exception:
        pass
    return ZoneInfo(fallback_tz)


def get_local_now(tz=None):
    if tz is None:
        tz = resolve_client_timezone()
    return datetime.datetime.now(tz)


def deduplicate_catalog(df):
    """
    Deduplicates recipes in-memory by (Custom Profile Name, Base Layer, Top Layer).
    Keeps Google Sheets untouched while preventing duplicate rows in Explorer and Directory.
    """
    if df.empty:
        return df
    subset = [c for c in ['Custom Profile Name', 'Base Layer', 'Top Layer'] if c in df.columns]
    if not subset:
        return df.drop_duplicates()
    df_clean = df.copy()
    for c in subset:
        df_clean[c] = df_clean[c].astype(str).str.strip()
    return df_clean.drop_duplicates(subset=subset, keep='first')


# ---------------------------------------------------------
# PAGE SETUP & CSS INJECTION
# ---------------------------------------------------------
app_icon_img = Image.open(io.BytesIO(base64.b64decode(ICON_B64)))

st.set_page_config(
    page_title="Fragrance Ops",
    page_icon=app_icon_img,
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ---------------------------------------------------------
# SIDEBAR CONTROLS & LIVE WEATHER
# ---------------------------------------------------------
with st.sidebar:
    st.image("https://images.unsplash.com/photo-1592945403244-b3fbafd7f539?w=500&auto=format&fit=crop&q=60", use_container_width=True)
    st.title("Fragrance Ops")
    st.caption("Modular Climate Engine • Live Matrix Sync")
    st.markdown("---")
    
    st.subheader("⚙️ Deployment Mode")
    rotation_mode = st.radio(
        "Wardrobe Deployment",
        ["🔄 Full Wardrobe (Mixology + Solo)", "🎯 Standalone Solo Only", "🧪 Layering & Mixology Only"],
        index=0
    )
    
    st.markdown("---")
    st.subheader("📍 Location Mode")
    loc_mode = st.radio(
        "Select Mode",
        ["📱 Phone GPS (Live)", "🔍 Search Any City", "🏙️ Quick Presets"],
        index=0 if HAS_GEOLOCATION else 2
    )
    
    active_location_label = "Washington, D.C."
    current_lat = PRESET_CITIES["Washington, D.C."]["lat"]
    current_lon = PRESET_CITIES["Washington, D.C."]["lon"]
    
    if loc_mode == "📱 Phone GPS (Live)":
        if HAS_GEOLOCATION:
            if "cached_gps_coords" not in st.session_state:
                st.session_state.cached_gps_coords = None
            if st.session_state.cached_gps_coords is None:
                device_loc = get_geolocation()
                if device_loc and "coords" in device_loc:
                    st.session_state.cached_gps_coords = {
                        "lat": device_loc["coords"]["latitude"],
                        "lon": device_loc["coords"]["longitude"],
                    }
            if st.session_state.cached_gps_coords is not None:
                current_lat = st.session_state.cached_gps_coords["lat"]
                current_lon = st.session_state.cached_gps_coords["lon"]
                resolved_name = reverse_geocode_coords(current_lat, current_lon)
                active_location_label = f"📱 {resolved_name}"
                st.success(f"Locked to device GPS: **{resolved_name}**")
                if st.button("📡 Refresh Phone GPS", use_container_width=True):
                    st.session_state.cached_gps_coords = None
                    st.rerun()
            else:
                st.info("Tap **Allow** on your phone to lock GPS. Baseline: D.C.")
                active_location_label = "Washington, D.C. (Default)"
        else:
            st.warning("Install `streamlit-js-eval` for phone GPS.")
            active_location_label = "Washington, D.C. (Default)"
            
    elif loc_mode == "🔍 Search Any City":
        search_input = st.text_input("Enter City, State or Country", placeholder="e.g. Philadelphia, St. Thomas, Paris...")
        if search_input:
            search_matches = search_city_geocoding(search_input)
            if search_matches:
                choice = st.selectbox("Matching Locations Found", search_matches, format_func=lambda x: x["label"])
                current_lat = choice["lat"]
                current_lon = choice["lon"]
                active_location_label = f"🔍 {choice['label']}"
            else:
                st.warning(f"No coordinates found for '{search_input}'.")
                active_location_label = "Washington, D.C. (Default)"
        else:
            st.caption("Type any destination above to query live global weather telemetry.")
            active_location_label = "Washington, D.C. (Default)"
            
    else:  # Quick Presets
        selected_city = st.selectbox("Select Metro Preset", list(PRESET_CITIES.keys()), index=0)
        current_lat = PRESET_CITIES[selected_city]["lat"]
        current_lon = PRESET_CITIES[selected_city]["lon"]
        active_location_label = f"🏙️ {selected_city}"

    wx = get_comprehensive_weather(current_lat, current_lon)
    active_band = evaluate_thermodynamic_band(wx["temp"], wx["wind_chill"])
    
    st.markdown("---")
    st.subheader("🌤️ Meteorological Panel")
    delta_chill = wx["wind_chill"] - wx["temp"]
    delta_str = f"Feels like {wx['wind_chill']:.1f}°F" if abs(delta_chill) >= 1.0 else "Stable air"
    st.metric("Live Ambient Temp", f"{wx['temp']:.1f} °F", delta_str)
    
    w_col1, w_col2 = st.columns(2)
    with w_col1:
        st.write(f"📈 **High:** {wx['high']:.0f}°F")
        st.write(f"📉 **Low:** {wx['low']:.0f}°F")
    with w_col2:
        st.write(f"💧 **Humidity:** {wx['humidity']}%")
        st.write(f"🌧️ **Rain:** {wx['rain_chance']}%")
        
    st.caption(f"🌬️ **Wind Speed:** {wx['wind']:.1f} mph | **Active:** {active_location_label}")
    st.info(f"**Target Seasonal Band:** {active_band}")
    
    if st.button("🔄 Sync with Google Drive Now"):
        st.cache_data.clear()
        st.success("Cache refreshed from Google Drive!")

# Load Master Matrix, Taxonomy, Directory, and Custom Blends in ONE batch call
if HAS_BATCH_LOADER:
    matrix_df, sartorial_registry, tax_df, dir_df, custom_blends_df = fetch_all_workspace_data()
else:
    matrix_df, sartorial_registry = fetch_matrix_from_drive()
    tax_df = fetch_note_taxonomy()
    dir_df = fetch_directory_table()
    custom_blends_df = fetch_custom_blends_table()

# --- SIDEBAR: VACATION / TRAVEL PROFILE LOCK ---
saved_trips_sidebar = load_saved_trips()
trip_lock_options = ["Home Wardrobe (All Items)"] + list(saved_trips_sidebar.keys())

with st.sidebar:
    st.markdown("---")
    st.subheader("🧳 Travel / Vacation Lock")
    selected_trip_lock = st.selectbox(
        "Active Rotation Pool:",
        options=trip_lock_options,
        key="active_vacation_profile",
        help="Load a saved Trip Capsule to restrict all daily recommendations strictly to packed items."
    )
    if selected_trip_lock != "Home Wardrobe (All Items)":
        active_trip_data = saved_trips_sidebar[selected_trip_lock]
        packed_bases_sb, packed_colognes_sb = extract_packed_items(active_trip_data)
        matrix_df = filter_matrix_by_trip(matrix_df, active_trip_data)
        st.success(f"Locked to **{selected_trip_lock}** ({len(matrix_df)} valid combos)")
        with st.expander("View Packed Capsule", expanded=False):
            st.markdown("**🧴 Packed Bases:**")
            for b in packed_bases_sb:
                st.markdown(f"- {b}")
            st.markdown("**🍾 Packed Colognes:**")
            for c in packed_colognes_sb:
                st.markdown(f"- {c}")

# ---------------------------------------------------------
# MAIN APP TABS
# ---------------------------------------------------------
tab_briefing, tab_explorer, tab_lab, tab_directory, tab_planner = st.tabs([
    "👔 Daily Brief",
    "🔍 Explorer",
    "🧪 Mixology Lab",
    "📖 Directory",
    "🧳 Trip Planner"
])

# ---------------------------------------------------------
# TAB 1: DAILY BRIEFING & OPS (TODAY VS. 7-DAY WEEKLY SIMULATOR)
# ---------------------------------------------------------
with tab_briefing:
    client_tz = resolve_client_timezone()
    local_now = get_local_now(client_tz)
    today_str = str(local_now.date())
    
    if "reroll_counter" not in st.session_state:
        st.session_state.reroll_counter = 0
    if "locked_fits" not in st.session_state:
        st.session_state.locked_fits = load_locked_fits()
    if "wear_history" not in st.session_state:
        st.session_state.wear_history = load_wear_history()
    if "favorites" not in st.session_state:
        st.session_state.favorites = load_favorites()

    brief_view = st.radio(
        "Operational View",
        ["📍 Today's Briefing", "📅 7-Day Weekly Simulator"],
        horizontal=True,
        key="briefing_mode_toggle",
        label_visibility="collapsed"
    )

    if brief_view == "📍 Today's Briefing":
        # Target Outing Time Simulation
        c_time1, c_time2 = st.columns([1.5, 2.5])
        with c_time1:
            time_mode = st.radio(
                "Deployment Time",
                ["Live Now", "Plan for Later"],
                horizontal=True,
                key="time_sim_mode"
            )

        target_h = None
        if time_mode == "Plan for Later":
            with c_time2:
                curr_h = local_now.hour
                remaining_hours = list(range(curr_h, 24))
                if not remaining_hours:
                    remaining_hours = [curr_h]

                def fmt_hour(h):
                    return f"{h % 12 or 12}:00 {'PM' if h >= 12 else 'AM'}"

                selected_h_label = st.selectbox(
                    "Target Outing Time",
                    remaining_hours,
                    format_func=fmt_hour,
                    index=min(2, len(remaining_hours) - 1)
                )
                target_h = selected_h_label

        # Telemetry calibrated for target hour
        wx = get_comprehensive_weather(current_lat, current_lon, target_hour=target_h)
        active_band = evaluate_thermodynamic_band(wx["temp"], wx["wind_chill"])

        time_badge = f" • ⏱️ {wx.get('source', '')}" if target_h is not None else " • 🔴 Live Ambient"
        st.markdown(f"""<div class="mobile-weather-bar">
<div>📍 <strong>{active_location_label}</strong>{time_badge}</div>
<div>🌡️ <strong>{wx['temp']:.1f}°F</strong> (H: {wx['high']:.0f}° | L: {wx['low']:.0f}°) • 💧 {wx['humidity']}%</div>
</div>""", unsafe_allow_html=True)
        
        today_w = local_now.weekday()
        default_idx = 0 if today_w in [0, 1, 2, 3, 4] else (1 if today_w == 5 else 4)
            
        selected_scenario_label = st.selectbox(
            "🎯 Operational Scenario Context",
            list(SCENARIO_OPTIONS.keys()),
            index=default_idx
        )
        
        scen_meta = SCENARIO_OPTIONS[selected_scenario_label]
        target_badge = scen_meta["badge"]
        
        active_lock = st.session_state.locked_fits.get(target_badge)
        is_locked_today = active_lock is not None and active_lock.get("date") == today_str
        
        # ---------------------------------------------------------
        # WEATHER FACTORING & SCENT FILTERING ENGINE
        # ---------------------------------------------------------
        candidate_df = matrix_df.copy()

        # 1. Lock candidate pool to the active temperature band
        if "Season_Sheet" in candidate_df.columns:
            band_lower = active_band.lower()
            if "deep winter" in band_lower:
                season_kw = "winter|all-season|universal"
            elif "pre-spring" in band_lower or "crisp fall" in band_lower:
                season_kw = "pre-spring|crisp fall|fall|all-season|universal"
            elif "early fall" in band_lower or "spring" in band_lower:
                season_kw = "early fall|spring|all-season|universal"
            else:
                season_kw = "summer|all-season|universal"

            season_mask = candidate_df["Season_Sheet"].astype(str).str.contains(
                season_kw, case=False, na=False
            )
            if "Eligible Seasons" in candidate_df.columns:
                custom_season_mask = (
                    candidate_df["Season_Sheet"].astype(str).str.lower() == "custom_blends"
                ) & (
                    candidate_df["Eligible Seasons"].astype(str).str.contains(
                        season_kw, case=False, na=False
                    )
                )
                season_mask = season_mask | custom_season_mask
            if season_mask.any():
                candidate_df = candidate_df[season_mask]

        # 2. Filter by Wardrobe Deployment Mode
        if rotation_mode == "🎯 Standalone Solo Only":
            candidate_df = candidate_df[candidate_df["Pairing Type"] == "Standalone Solo Wear"]
        elif rotation_mode == "🧪 Layering & Mixology Only":
            candidate_df = candidate_df[candidate_df["Pairing Type"] != "Standalone Solo Wear"]

        # 3. Filter by Operational Scenario Badge
        scen_col = candidate_df.get("Eligible Scenarios", pd.Series([], dtype=str))
        scenario_filtered_df = candidate_df[scen_col.str.contains(target_badge, case=False, na=False)]

        if scenario_filtered_df.empty:
            scenario_filtered_df = candidate_df
            
        # Weather dynamic filtering
        weather_tags = []
        if (wx["humidity"] >= 70 or wx["rain_chance"] >= 35):
            weather_tags.append("🌧️ Rain/Humidity Anchor")
            damp_mask = scenario_filtered_df["Scent Profile & Notes Breakdown"].str.contains(
                "sage|vetiver|leatherwood|ambroxan|oak|birch|ginger|cedar|pepper", case=False, na=False
            )
            if damp_mask.any():
                scenario_filtered_df = scenario_filtered_df[damp_mask]
                
        if wx["wind_chill"] < 50.0:
            weather_tags.append("❄️ Wind Chill Shield")
            chill_mask = ~scenario_filtered_df["Scent Profile & Notes Breakdown"].str.contains(
                "eau fraiche|frozen grapefruit|lime zest|coconut water", case=False, na=False
            )
            if chill_mask.any():
                scenario_filtered_df = scenario_filtered_df[chill_mask]

        if wx["high"] >= 78.0:
            weather_tags.append("☀️ Warm Peak Guard")
            warm_mask = ~scenario_filtered_df["Scent Profile & Notes Breakdown"].str.contains(
                "tonka bean|roasted vanilla|smoked agarwood|sweet almond|incense tears", case=False, na=False
            )
            if warm_mask.any():
                scenario_filtered_df = scenario_filtered_df[warm_mask]

        # Anti-repetition filter: Deprioritize fragrances worn in the last 3 days
        recent_wears_list = get_recent_wears(days=3)
        if not is_locked_today and len(scenario_filtered_df) > 1 and recent_wears_list:
            fresh_candidates = scenario_filtered_df[~scenario_filtered_df["Top Layer"].isin(recent_wears_list)]
            if not fresh_candidates.empty:
                scenario_filtered_df = fresh_candidates

        def safe_val(val, fallback="N/A"):
            s = str(val).strip()
            return fallback if not s or s.lower() == "nan" else s

        if is_locked_today:
            profile_name = active_lock["profile_name"]
            top_layer = active_lock["top_layer"]
            base_layer = active_lock["base_layer"]
            pairing_type = active_lock["pairing_type"]
            primer_compat = active_lock["primer_compat"]
            scent_notes = active_lock["scent_notes"]
            projection = active_lock.get("projection", scen_meta["cap"])
            
            is_palette_locked = active_lock.get("palette_locked", False)
            if is_palette_locked:
                current_opt_idx = active_lock.get("palette_idx", 0)
            else:
                if "palette_idx" not in st.session_state:
                    st.session_state.palette_idx = active_lock.get("palette_idx", 0)
                current_opt_idx = st.session_state.palette_idx
        elif not scenario_filtered_df.empty:
            today_num = local_now.date().toordinal()
            badge_seed = sum(ord(c) for c in target_badge)
            wx_seed = int(wx["temp"] * 3 + wx["humidity"] + wx["rain_chance"] + wx["wind_chill"])
            total_seed = today_num + wx_seed + badge_seed + st.session_state.reroll_counter
            random.seed(total_seed)
            
            daily_idx = random.randint(0, len(scenario_filtered_df) - 1)
            daily_choice = scenario_filtered_df.iloc[daily_idx]
            
            profile_name = safe_val(daily_choice.get("Custom Profile Name"), "Custom Executive Profile")
            pairing_type = safe_val(daily_choice.get("Pairing Type"), "Standalone Solo Wear")
            base_layer = safe_val(daily_choice.get("Base Layer"), "None (Unscented Canvas)")
            top_layer = safe_val(daily_choice.get("Top Layer"), "Givenchy Gentleman Society")
            primer_compat = safe_val(daily_choice.get("Particle Primer Compatible"), "Yes")
            projection = safe_val(daily_choice.get("Projection Strength"), scen_meta["cap"])
            scent_notes = safe_val(daily_choice.get("Scent Profile & Notes Breakdown"), "Harmonious scent progression tailored to the operational scenario.")
            
            if "palette_idx" not in st.session_state:
                st.session_state.palette_idx = 0
            current_opt_idx = st.session_state.palette_idx
        else:
            profile_name = None

        if profile_name:
            is_solo = (pairing_type == "Standalone Solo Wear" or "none" in base_layer.lower())
            is_mixology = (pairing_type == "Cologne Mixology")
            use_butter = (wx["wind_chill"] < 65.0)
            canvas_base = "Unscented Body Butter" if use_butter else "Unscented Body Lotion"
            
            if is_solo:
                canvas_recommendation = f"{canvas_base} (Clean Canvas Prep)"
                canvas_reason = (
                    f"Calibrated for {wx['temp']:.1f}°F air ({wx['humidity']}% humidity). "
                    f"{'Locks moisture against chill' if use_butter else 'Weightless hydration'} without competing with solo notes."
                )
            elif is_mixology:
                canvas_recommendation = f"{canvas_base} (Neutral Layering Canvas)"
                canvas_reason = (
                    f"Calibrated for {wx['temp']:.1f}°F air ({wx['humidity']}% humidity). "
                    f"Provides a fragrance-free lipid anchor so both colognes bond to skin cleanly without olfactory clash."
                )
            else:
                canvas_recommendation = f"{base_layer} (Direct Skin Application)"
                canvas_reason = "Scented cream lipids provide the foundational base notes and thermal bonding; no neutral lotion needed."
            
            spray_strategy = scen_meta["sprays"]
            if wx["wind"] >= 10.0 or target_badge == "LO":
                spray_strategy += f" *[Wind Defense: 1 extra mist across collar to counter {wx['wind']:.1f} mph shear].*"
                
            if is_solo or is_mixology or "none" in base_layer.lower():
                wash_rec = "Freshwater Body Wash (Neutral Canvas)"
            else:
                clean_base = base_layer.replace(" Cream", "").strip()
                wash_rec = f"{clean_base} Body Wash"
                
            palettes = sartorial_registry.get(profile_name) or sartorial_registry.get(f"{base_layer} + {top_layer}")
            if not palettes:
                palettes = [DEFAULT_PALETTE]
            elif isinstance(palettes, dict):
                palettes = [palettes]
                
            active_opt_idx = current_opt_idx % len(palettes)
            sartorial = palettes[active_opt_idx]
            opt_num_display = sartorial.get("opt_num", active_opt_idx + 1)
            total_opts = len(palettes)
            badge_style = "badge-solo" if is_solo else "badge-tag"
            is_fav = profile_name in st.session_state.favorites
            fav_badge_html = '<span class="badge-tag" style="background-color: rgba(241, 196, 15, 0.2); color: #F1C40F; border: 1px solid rgba(241, 196, 15, 0.5);">⭐ FAVORITE</span>' if is_fav else ""
            
            # Universal Scenario Transition Bridge
            prev_fit = None
            prev_scenario = None

            for sc_badge, lock_data in st.session_state.locked_fits.items():
                if sc_badge != target_badge and lock_data.get("date") == today_str:
                    prev_fit = lock_data
                    prev_scenario = sc_badge
                    break

            if not prev_fit and st.session_state.wear_history:
                today_wears = [h for h in st.session_state.wear_history if h.get("date") == today_str and h.get("scenario") != target_badge]
                if today_wears:
                    prev_fit = today_wears[-1]
                    prev_scenario = prev_fit.get("scenario")

            if prev_fit and prev_fit.get("top_layer") != top_layer:
                trans_eval = evaluate_scenario_transition(
                    prev_fit.get("top_layer", ""),
                    top_layer,
                    prev_badge=prev_scenario,
                    new_badge=target_badge
                )
                if trans_eval:
                    st.markdown(f"""<div style="background-color: #161B22; border-left: 5px solid {trans_eval['badge_color']}; border-radius: 8px; padding: 12px 16px; margin-bottom: 12px; box-shadow: 0 4px 10px rgba(0,0,0,0.3);">
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
<strong style="color: {trans_eval['badge_color']}; font-size: 13px;">🔄 SCENARIO TRANSITION BRIDGE</strong>
<span style="font-size: 11px; font-weight: 600; color: #8B949E;">PREVIOUS: {prev_scenario} ({prev_fit.get('top_layer', '').split('(')[0].strip()}) ➔ ACTIVE: {target_badge}</span>
</div>
<div style="font-weight: 700; font-size: 14.5px; color: #E6EDF3; margin-bottom: 4px;">{trans_eval['status']} • {trans_eval['headline']}</div>
<div style="font-size: 13px; color: #C9D1D9; margin-bottom: 6px;">{trans_eval['guidance']}</div>
<div style="font-size: 12.5px; color: #58A6FF; font-style: italic;">🎯 Protocol: {trans_eval['protocol']}</div>
</div>""", unsafe_allow_html=True)

            lock_status_html = f'<span class="locked-badge">🔒 LOCKED FOR TODAY ({target_badge}) • {active_lock.get("locked_time", "")}</span>' if is_locked_today else ''
            
            # Primary Recipe Card
            st.markdown(
                f"""<div class="metric-card">
<div style="margin-bottom: 6px;">
{lock_status_html}
{fav_badge_html}
<span class="badge-scenario">🎯 {target_badge} PROTOCOL</span>
<span class="{badge_style}">{"🎯 SOLO WEAR" if is_solo else "🧪 LAYERING PICK"}</span>
<span class="badge-tag">{pairing_type}</span>
<span class="badge-tag">Primer: {primer_compat}</span>
{' '.join([f'<span class="badge-weather">{tag}</span>' for tag in weather_tags])}
</div>
<h2 style="color: #58A6FF; margin-top: 6px; margin-bottom: 10px; font-weight: 700; font-size: 24px;">{profile_name}</h2>
<div style="background-color: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.06); border-radius: 8px; padding: 12px; margin-bottom: 10px;">
<p style="font-size: 16px; margin: 0 0 6px 0;">
<strong>{'Selected Fragrance' if is_solo else 'Top Layer'}:</strong> <span style="color: #58A6FF; font-weight: 600;">{top_layer}</span>
</p>
<p style="font-size: 14.5px; margin: 0; color: #C9D1D9;">
<strong>Base Preparation:</strong> {base_layer}
</p>
</div>
<p style="font-style: italic; color: #8B949E; font-size: 13.5px; margin-bottom: 0;">"{scent_notes}"</p>
</div>""",
                unsafe_allow_html=True,
            )
            
            # Action Row
            act_col1, act_col2, act_col3 = st.columns([1.2, 1, 1.2])
            with act_col1:
                if is_locked_today:
                    if st.button(f"🔓 Unlock / Reshuffle ({target_badge})", use_container_width=True):
                        delete_locked_fit(target_badge)
                        del st.session_state.locked_fits[target_badge]
                        st.rerun()
                else:
                    if st.button(f"🔒 Lock & Log ({target_badge})", use_container_width=True):
                        fit_info = {
                            "date": today_str,
                            "badge": target_badge,
                            "profile_name": profile_name,
                            "top_layer": top_layer,
                            "base_layer": base_layer,
                            "pairing_type": pairing_type,
                            "primer_compat": primer_compat,
                            "scent_notes": scent_notes,
                            "projection": projection,
                            "palette_idx": active_opt_idx,
                            "palette_locked": False,
                            "locked_time": local_now.strftime("%I:%M %p")
                        }
                        st.session_state.locked_fits[target_badge] = fit_info
                        save_locked_fit(target_badge, fit_info)

                        wear_payload = {
                            "date": today_str,
                            "scenario": target_badge,
                            "profile_name": profile_name,
                            "top_layer": top_layer,
                            "base_layer": base_layer,
                            "temp": wx["temp"],
                            "palette": sartorial["name"],
                            "logged_at": local_now.strftime("%I:%M %p")
                        }
                        log_wear(wear_payload)
                        st.session_state.wear_history = load_wear_history()
                        st.toast(f"Locked Fragrance: {top_layer}! Palette remains open.", icon="🎯")
                        st.rerun()

            with act_col2:
                fav_btn_label = "★ Favorited" if is_fav else "☆ Favorite"
                if st.button(fav_btn_label, use_container_width=True):
                    recipe_payload = {
                        "profile_name": profile_name,
                        "top_layer": top_layer,
                        "base_layer": base_layer,
                        "pairing_type": pairing_type,
                        "scent_notes": scent_notes,
                        "scenario": target_badge,
                        "projection": projection
                    }
                    added = toggle_favorite(profile_name, recipe_payload)
                    st.session_state.favorites = load_favorites()
                    st.toast(f"{'Saved to' if added else 'Removed from'} Favorites!", icon="⭐" if added else "🗑️")
                    st.rerun()

            with act_col3:
                if not is_locked_today:
                    if st.button("🎲 Roll Alternative", use_container_width=True):
                        st.session_state.reroll_counter += 1
                        if "palette_idx" in st.session_state:
                            st.session_state.palette_idx = 0
                        st.rerun()
                else:
                    st.caption(f"🔒 Locked at {active_lock.get('locked_time', 'Today')}")

            # Recent Wears Strip
            if st.session_state.wear_history:
                recent_summary = []
                for h in reversed(st.session_state.wear_history[-4:]):
                    recent_summary.append(f"**{h.get('top_layer', '').split('/')[0].strip()}** ({h.get('scenario')}, {h.get('date')[5:]})")
                if recent_summary:
                    st.markdown(f"<div style='font-size: 12px; color: #8B949E; margin-bottom: 8px;'>🕒 <strong>Recent Wears:</strong> {' • '.join(recent_summary)}</div>", unsafe_allow_html=True)

            # Application Strategy Card
            st.markdown(
                f"""<div class="sartorial-card">
<h4 style="color: #58A6FF; margin: 0 0 8px 0; font-size: 16px;">🎯 Application Strategy</h4>
<div style="font-size: 13.5px; color: #E6EDF3; line-height: 1.5;">
• <strong>Target Sillage Cap:</strong> {scen_meta['cap']}<br>
• <strong>Spray Distribution:</strong> {spray_strategy}<br>
• <strong>Shower Prep:</strong> {wash_rec}<br>
• <strong>Grooming Canvas:</strong> <strong>{canvas_recommendation}</strong><br>
<span style="color: #8B949E; font-size: 12.5px; font-style: italic;">{canvas_reason}</span>
</div>
</div>""",
                unsafe_allow_html=True,
            )

            # Determine palette lock status
            is_palette_locked = is_locked_today and active_lock.get("palette_locked", False)
            palette_badge = (
                f'<span class="locked-badge" style="background-color: rgba(57, 211, 83, 0.2); color: #39D353; border-color: rgba(57, 211, 83, 0.5);">'
                f'🔒 PALETTE LOCKED</span>'
                if is_palette_locked else
                '<span class="badge-tag" style="background-color: rgba(255, 255, 255, 0.08); color: #8B949E;">⏳ PALETTE OPEN</span>'
            )

            # Sartorial Harmony Card
            st.markdown(
                f"""<div class="sartorial-card">
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
<div style="display: flex; align-items: center; gap: 8px;">
<h4 style="color: #58A6FF; margin: 0; font-size: 16px;">🎨 Sartorial Color Harmony</h4>
{palette_badge}
</div>
<span class="badge-tag">OPTION {opt_num_display} OF {total_opts}</span>
</div>
<div style="font-weight: 600; font-size: 15px; margin-bottom: 8px;">{sartorial['name']}</div>
<div style="display: flex; gap: 16px; margin-bottom: 8px;">
<div><span class="swatch-box" style="background-color: {sartorial['primary']};"></span> Primary: <code>{sartorial['primary']}</code></div>
<div><span class="swatch-box" style="background-color: {sartorial['accent']};"></span> Accent: <code>{sartorial['accent']}</code></div>
</div>
<div style="font-size: 13px; color: #8B949E; margin-bottom: 6px;">{sartorial['styling']}</div>
</div>""",
                unsafe_allow_html=True,
            )

            # Independent Sartorial Palette Controls
            if is_palette_locked:
                if st.button("🔓 Unlock / Reshuffle Palette", use_container_width=True):
                    active_lock["palette_locked"] = False
                    save_locked_fit(target_badge, active_lock)
                    st.session_state.locked_fits[target_badge] = active_lock
                    st.rerun()
            else:
                p_col1, p_col2 = st.columns([1.2, 1.2])
                with p_col1:
                    if st.button("🎨 Next Colorway Option", use_container_width=True):
                        st.session_state.palette_idx = (current_opt_idx + 1) % total_opts
                        st.rerun()
                with p_col2:
                    lock_pal_label = f"🔒 Lock Palette (Option {opt_num_display})"
                    if st.button(lock_pal_label, use_container_width=True):
                        if is_locked_today:
                            active_lock["palette_idx"] = active_opt_idx
                            active_lock["palette_locked"] = True
                            active_lock["palette_name"] = sartorial["name"]
                            save_locked_fit(target_badge, active_lock)
                            st.session_state.locked_fits[target_badge] = active_lock

                            wear_payload = {
                                "date": today_str,
                                "scenario": target_badge,
                                "profile_name": profile_name,
                                "top_layer": top_layer,
                                "base_layer": base_layer,
                                "temp": wx["temp"],
                                "palette": sartorial["name"],
                                "logged_at": local_now.strftime("%I:%M %p")
                            }
                            log_wear(wear_payload)
                            st.session_state.wear_history = load_wear_history()
                        else:
                            st.session_state.palette_idx = active_opt_idx
                        st.toast(f"Locked Palette: {sartorial['name']}!", icon="🎨")
                        st.rerun()

    else:
        # ---------------------------------------------------------
        # 7-DAY WEEKLY OPS SIMULATOR
        # ---------------------------------------------------------
        st.markdown(f"""<div class="mobile-weather-bar">
<div>📍 <strong>{active_location_label}</strong> • 📅 7-Day Forecast Lineup</div>
<div style="font-size: 12px; color: #8B949E;">Sequential 3-day anti-fatigue rotation active</div>
</div>""", unsafe_allow_html=True)

        if "week_reroll_offsets" not in st.session_state:
            st.session_state.week_reroll_offsets = {i: 0 for i in range(7)}

        ctrl_c1, ctrl_c2 = st.columns([2, 1])
        with ctrl_c1:
            sim_rotation_mode = st.selectbox(
                "Weekly Wardrobe Mode",
                ["🔄 All Valid Options (Solo + Layering)", "🎯 Standalone Solo Only", "🧪 Layering & Mixology Only"],
                key="week_rot_mode"
            )
        with ctrl_c2:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("🎲 Reshuffle Full Week", use_container_width=True):
                for i in range(7):
                    st.session_state.week_reroll_offsets[i] += 1
                st.rerun()

        weekly_wx = get_weekly_forecast(current_lat, current_lon, days=7)

        if not weekly_wx:
            st.warning("Unable to retrieve 7-day forecast telemetry right now. Try refreshing in a moment.")
        else:
            SCENARIO_CODES = {
                "WP": "💼 Work & Professional",
                "EC": "☕ Everyday & Casual",
                "LO": "🌊 Leisure & Outdoor",
                "DN": "🍸 Date Night & Evening",
                "NL": "🪩 Nightlife & Lounges"
            }

            with st.expander("⚙️ Customize Daily Scenarios (Mon–Thu: WP | Fri: EC | Sat: LO | Sun: DN)", expanded=False):
                ov_cols = st.columns(7)
                custom_badges = {}
                for idx, day_wx in enumerate(weekly_wx):
                    dt_obj = datetime.date.fromisoformat(day_wx["date"])
                    wday = dt_obj.weekday()
                    default_code = "WP" if wday in [0, 1, 2, 3] else ("EC" if wday == 4 else ("LO" if wday == 5 else "DN"))
                    code_list = list(SCENARIO_CODES.keys())
                    with ov_cols[idx]:
                        chosen_code = st.selectbox(
                            f"{dt_obj.strftime('%a %m/%d')}",
                            code_list,
                            index=code_list.index(default_code),
                            key=f"wk_scen_{day_wx['date']}"
                        )
                        custom_badges[idx] = chosen_code

            # Seed rolling cooldown with recent logged wears from the past 3 days
            rolling_recent_tops = []
            if st.session_state.wear_history:
                cutoff = local_now.date() - datetime.timedelta(days=3)
                for h in st.session_state.wear_history:
                    try:
                        if datetime.date.fromisoformat(str(h.get("date", ""))) >= cutoff:
                            rolling_recent_tops.append(str(h.get("top_layer", "")).strip().lower())
                    except Exception:
                        pass

            simulated_lineup = []

            for idx, day_wx in enumerate(weekly_wx):
                dt_obj = datetime.date.fromisoformat(day_wx["date"])
                day_badge = custom_badges.get(idx, "WP")

                # 1. Lock candidate pool to day's thermodynamic seasonal bracket
                pool = matrix_df.copy()
                if "Season_Sheet" in pool.columns:
                    b_low = day_wx["band"].lower()
                    if "deep winter" in b_low:
                        s_kw = "winter|all-season|universal"
                    elif "pre-spring" in b_low or "crisp fall" in b_low:
                        s_kw = "pre-spring|crisp fall|fall|all-season|universal"
                    elif "early fall" in b_low or "spring" in b_low:
                        s_kw = "early fall|spring|all-season|universal"
                    else:
                        s_kw = "summer|all-season|universal"

                    s_mask = pool["Season_Sheet"].astype(str).str.contains(s_kw, case=False, na=False)
                    if s_mask.any():
                        pool = pool[s_mask]

                # 2. Wardrobe deployment filter
                if sim_rotation_mode == "🎯 Standalone Solo Only":
                    pool = pool[pool["Pairing Type"] == "Standalone Solo Wear"]
                elif sim_rotation_mode == "🧪 Layering & Mixology Only":
                    pool = pool[pool["Pairing Type"] != "Standalone Solo Wear"]

                # 3. Scenario badge filter
                scen_s = pool.get("Eligible Scenarios", pd.Series([], dtype=str))
                scen_pool = pool[scen_s.str.contains(day_badge, case=False, na=False)]
                if scen_pool.empty:
                    scen_pool = pool

                # 4. Weather hazard adjustments
                if day_wx["rain_chance"] >= 40:
                    damp_m = scen_pool["Scent Profile & Notes Breakdown"].str.contains(
                        "sage|vetiver|leatherwood|ambroxan|oak|birch|ginger|cedar|pepper", case=False, na=False
                    )
                    if damp_m.any():
                        scen_pool = scen_pool[damp_m]

                if day_wx["wind_chill"] < 50.0:
                    chill_m = ~scen_pool["Scent Profile & Notes Breakdown"].str.contains(
                        "eau fraiche|frozen grapefruit|lime zest|coconut water", case=False, na=False
                    )
                    if chill_m.any():
                        scen_pool = scen_pool[chill_m]

                # 5. Rolling 3-day anti-fatigue filter across the simulated week
                if rolling_recent_tops and len(scen_pool) > 1:
                    recent_window = rolling_recent_tops[-3:]
                    fresh_pool = scen_pool[
                        ~scen_pool["Top Layer"].astype(str).str.strip().str.lower().isin(recent_window)
                    ]
                    if not fresh_pool.empty:
                        scen_pool = fresh_pool

                # Deterministic selection per day + individual day reroll offset
                day_seed = dt_obj.toordinal() + sum(ord(c) for c in day_badge) + st.session_state.week_reroll_offsets[idx]
                random.seed(day_seed)
                pick = scen_pool.iloc[random.randint(0, len(scen_pool) - 1)] if not scen_pool.empty else matrix_df.iloc[0]

                top_name = str(pick.get("Top Layer", "Givenchy Gentleman Society")).strip()
                base_name = str(pick.get("Base Layer", "None")).strip()
                prof_name = str(pick.get("Custom Profile Name", "Custom Profile")).strip()
                p_type = str(pick.get("Pairing Type", "Standalone Solo Wear")).strip()
                rolling_recent_tops.append(top_name.lower())

                # Canvas & Palette lookup
                use_butter = day_wx["wind_chill"] < 65.0
                canvas_prep = "Unscented Body Butter" if use_butter else "Unscented Body Lotion"
                pal_opts = sartorial_registry.get(prof_name) or [DEFAULT_PALETTE]
                pal = pal_opts[0]

                simulated_lineup.append({
                    "idx": idx,
                    "dt_obj": dt_obj,
                    "wx": day_wx,
                    "badge": day_badge,
                    "profile_name": prof_name,
                    "top_layer": top_name,
                    "base_layer": base_name,
                    "pairing_type": p_type,
                    "canvas": canvas_prep,
                    "palette": pal,
                    "notes": str(pick.get("Scent Profile & Notes Breakdown", "")).strip()
                })

            # Render Daily Cards
            for item in simulated_lineup:
                d_wx = item["wx"]
                dt_label = item["dt_obj"].strftime("%A, %b %d")
                is_today_tag = " • TODAY" if item["dt_obj"] == local_now.date() else ""
                pivot_html = (
                    f"<span class='badge-weather'>⚠️ Morning Swing: {d_wx['swing_pivot'].split('(')[0].strip()}</span>"
                    if d_wx["swing_pivot"] else ""
                )
                pal = item["palette"]

                st.markdown(f"""<div class="metric-card" style="padding: 14px 16px; margin-bottom: 8px;">
<div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; margin-bottom: 6px;">
    <strong style="color: #E6EDF3; font-size: 15px;">{dt_label}{is_today_tag}</strong>
    <div>
        <span class="badge-scenario">{item['badge']}</span>
        <span class="badge-tag">{d_wx['band'].split('(')[0].strip()}</span>
        {pivot_html}
    </div>
</div>
<div style="font-size: 12.5px; color: #8B949E; margin-bottom: 8px;">
    🌡️ H: <strong>{d_wx['high']:.0f}°F</strong> / L: <strong>{d_wx['low']:.0f}°F</strong> (Feels {d_wx['wind_chill']:.0f}°F) • 🌧️ {d_wx['rain_chance']}% Rain • 💨 {d_wx['wind']:.0f} mph
</div>
<div style="font-size: 17px; font-weight: 700; color: #58A6FF; margin-bottom: 4px;">{item['profile_name']}</div>
<div style="font-size: 13.5px; color: #C9D1D9; margin-bottom: 6px;">
    <strong>Base:</strong> {item['base_layer']} &nbsp;|&nbsp; <strong>Top:</strong> {item['top_layer']}
</div>
<div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; font-size: 12.5px; color: #8B949E; border-top: 1px solid rgba(255,255,255,0.08); padding-top: 8px;">
    <span>🧴 Canvas: <strong>{item['canvas']}</strong></span>
    <span><span class="swatch-box" style="background-color: {pal['primary']};"></span><span class="swatch-box" style="background-color: {pal['accent']};"></span> {pal['name']}</span>
</div>
</div>""", unsafe_allow_html=True)

                b_col1, b_col2 = st.columns([1, 1])
                with b_col1:
                    if st.button(f"🎲 Reroll {item['dt_obj'].strftime('%a')}", key=f"reroll_wk_{item['idx']}", use_container_width=True):
                        st.session_state.week_reroll_offsets[item["idx"]] += 1
                        st.rerun()
                with b_col2:
                    if item["dt_obj"] == local_now.date():
                        if st.button(f"🔒 Lock Today ({item['badge']})", key="lock_from_wk_today", use_container_width=True):
                            fit_info = {
                                "date": today_str,
                                "badge": item["badge"],
                                "profile_name": item["profile_name"],
                                "top_layer": item["top_layer"],
                                "base_layer": item["base_layer"],
                                "pairing_type": item["pairing_type"],
                                "primer_compat": "Yes",
                                "scent_notes": item["notes"],
                                "projection": "Controlled",
                                "palette_idx": 0,
                                "palette_locked": False,
                                "locked_time": local_now.strftime("%I:%M %p")
                            }
                            st.session_state.locked_fits[item["badge"]] = fit_info
                            save_locked_fit(item["badge"], fit_info)
                            st.toast(f"Locked {item['top_layer']} for today!", icon="🔒")
                            st.rerun()

# ---------------------------------------------------------
# TAB 2: MATRIX EXPLORER
# ---------------------------------------------------------
with tab_explorer:
    st.header("Matrix Explorer")
    st.caption("Filter recipes across seasonal sheets, pairing modes, scenario badges, and favorites.")
    
    if "favorites" not in st.session_state:
        st.session_state.favorites = load_favorites()

    only_favs = st.checkbox("⭐ Show Favorites Only", value=False)

    CANONICAL_SEASONS = [
        "Deep Winter (< 45°F)",
        "Pre-Spring (Transitional 45°F – 58°F)",
        "Spring (Warming 55°F – 70°F)",
        "High Summer (75°F – 95°F+)",
        "Early Fall (Transitional 58°F – 72°F)",
        "Crisp Fall (45°F – 60°F)",
        "All-Season (6-Band Universal)"
    ]

    col_f1, col_f2 = st.columns(2)
    with col_f1:
        chosen_seasons = st.multiselect(
            "Seasonal Sheets (Multi-Select / Leave Blank for All 7)",
            CANONICAL_SEASONS,
            default=[]
        )
        chosen_mode = st.selectbox("Pairing Mode", ["All Modes", "Standalone Solo Wear", "Body Cream Layer", "Cologne Mixology"])
    with col_f2:
        chosen_scen = st.selectbox("Scenario Badge", ["All Scenarios", "WP (Work & Professional)", "LO (Leisure & Outdoor)", "DN (Date Night & Evening)", "NL (Nightlife & Lounges)", "EC (Everyday & Casual)"])
        primer_opt = st.selectbox("Particle Primer Compatible", ["Any", "Yes", "No"])
        
    filtered_df = matrix_df.copy()

    if chosen_seasons and "Season_Sheet" in filtered_df.columns:
        kw_map = {
            "Deep Winter": ["deep winter", "winter"],
            "Pre-Spring": ["pre-spring"],
            "Spring": ["spring"],
            "High Summer": ["summer", "vacation"],
            "Early Fall": ["early fall"],
            "Crisp Fall": ["crisp fall", "late fall", "fall"],
            "All-Season": ["all-season", "universal"]
        }
        active_keywords = []
        include_universal = False
        for opt in chosen_seasons:
            for cat, words in kw_map.items():
                if cat in opt:
                    active_keywords.extend(words)
                    if cat == "All-Season":
                        include_universal = True

        pat = "|".join(set(active_keywords))
        mask = filtered_df["Season_Sheet"].str.contains(pat, case=False, na=False)
        if not include_universal:
            mask = mask | filtered_df["Season_Sheet"].str.contains("all-season|universal", case=False, na=False)
        filtered_df = filtered_df[mask]

    filtered_df = deduplicate_catalog(filtered_df)

    if only_favs:
        fav_names = list(st.session_state.favorites.keys())
        filtered_df = filtered_df[filtered_df["Custom Profile Name"].isin(fav_names)]
    if chosen_mode != "All Modes" and "Pairing Type" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["Pairing Type"] == chosen_mode]
    if chosen_scen != "All Scenarios" and "Eligible Scenarios" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["Eligible Scenarios"].str.contains(chosen_scen.split()[0], case=False, na=False)]
    if primer_opt != "Any" and "Particle Primer Compatible" in filtered_df.columns:
        filtered_df = filtered_df[filtered_df["Particle Primer Compatible"].astype(str).str.strip().str.lower() == primer_opt.lower()]

    st.write(f"**Found {len(filtered_df)} Matching Recipes** (Deduplicated)")
    if st.button("🎲 Surprise Me (Random Filter Match)", use_container_width=True):
        if not filtered_df.empty:
            pick = filtered_df.sample(1).iloc[0]
            desc_text = pick.get("Scent Profile & Notes Breakdown", "")
            st.info(f"**Random Pick:** **{pick.get('Custom Profile Name')}** ({pick.get('Top Layer')})\n\n*{desc_text}*")
            
    disp_cols = [c for c in ['Custom Profile Name', 'Pairing Type', 'Base Layer', 'Top Layer', 'Eligible Scenarios', 'Projection Strength', 'Scent Profile & Notes Breakdown'] if c in filtered_df.columns]
    st.dataframe(filtered_df[disp_cols], use_container_width=True, hide_index=True)


# ---------------------------------------------------------
# TAB 3: OLFACTORY MIXOLOGY LAB (NOTE_TAXONOMY_DB ENGINE)
# ---------------------------------------------------------
with tab_lab:
    st.header("🧪 Olfactory Mixology Lab")
    st.caption("Test custom combinations against your 116-note taxonomy, auto-route scenarios & seasons, and save winning blends.")

    if not HAS_NOTE_ENGINE:
        st.warning("Add `note_engine.py` to your repository to unlock live olfactory scoring and custom blend saving.")
    elif tax_df.empty:
        st.info("Syncing `Note_Taxonomy_DB` from Google Sheets... Click **🔄 Sync with Google Drive Now** in the sidebar if empty.")
    else:
        # Build deduplicated, canonical roster of selectable bottles & creams
        CANONICAL_ROSTER_MAP = {
            "alt a": "Alt. A",
            "alt. a": "Alt. A",
            "alt blue fate": "Alt. Blue Fate",
            "alt. blue fate": "Alt. Blue Fate",
            "alt identity": "Alt. Identity",
            "alt. identity": "Alt. Identity",
            "alt pristine": "Alt. Pristine",
            "alt. pristine": "Alt. Pristine",
            "alt reality": "Alt. Reality",
            "alt. reality": "Alt. Reality",
            "alt splish": "Alt. Splish / D&G Light Blue",
            "alt. splish": "Alt. Splish / D&G Light Blue",
            "eyes of blue": "B&BW Eyes of Blue",
            "b&bw eyes of blue": "B&BW Eyes of Blue",
            "my signature": "B&BW My Signature",
            "b&bw my signature": "B&BW My Signature",
            "beyond savvy": "B&BW Beyond Savvy",
            "b&bw beyond savvy": "B&BW Beyond Savvy",
            "freshwater": "B&BW Freshwater (Body Cream)",
            "freshwater cream": "B&BW Freshwater (Body Cream)",
            "freshwater cologne": "B&BW Freshwater (Cologne)",
            "b&bw freshwater cologne": "B&BW Freshwater (Cologne)",
            "graphite": "B&BW Graphite (Body Cream)",
            "graphite cream": "B&BW Graphite (Body Cream)",
            "mahogany teakwood": "B&BW Mahogany Teakwood (Body Cream)",
            "mahogany teakwood cream": "B&BW Mahogany Teakwood (Body Cream)",
            "noir": "B&BW Noir (Body Cream)",
            "noir cream": "B&BW Noir (Body Cream)",
            "noir cologne": "B&BW Noir (Cologne)",
            "b&bw noir": "B&BW Noir (Cologne)",
            "ocean": "B&BW Ocean (Body Cream)",
            "ocean cream": "B&BW Ocean (Body Cream)",
            "ocean cologne": "B&BW Ocean (Cologne)",
            "b&bw ocean cologne": "B&BW Ocean (Cologne)",
            "vanilla noir": "B&BW Vanilla Noir (Body Cream)",
            "vanilla noir cream": "B&BW Vanilla Noir (Body Cream)",
            "vanilla noir cologne": "B&BW Vanilla Noir (Cologne)",
            "b&bw vanilla noir cologne": "B&BW Vanilla Noir (Cologne)",
            "whiskey reserve": "B&BW Whiskey Reserve (Body Cream)",
            "whiskey reserve cream": "B&BW Whiskey Reserve (Body Cream)",
            "whiskey reserve cologne": "B&BW Whiskey Reserve (Cologne)",
            "b&bw whiskey reserve cologne": "B&BW Whiskey Reserve (Cologne)",
            "hok immensity": "HOK Immensity",
            "house of kelam immensity": "HOK Immensity",
            "hok nomade ember": "HOK Nomade Ember",
            "house of kelam nomade ember": "HOK Nomade Ember",
            "hok oud noir": "HOK Oud Noir / Alt. Agar Gold",
            "hok sundrenched": "HOK Sundrenched",
        }

        def _canonical_item(raw_name: str) -> str:
            s = str(raw_name).strip()
            if not s or s.lower() in ("nan", "none", "none (unscented canvas)"):
                return ""
            if s.endswith("(Body Cream)") or s.endswith("(Cologne)") or s.endswith("(Standard EDT/EDP)"):
                return s
            no_paren = re.sub(r"\s*\([^)]*\)", "", s).strip()
            key = re.sub(r"\s+", " ", no_paren).lower()
            return CANONICAL_ROSTER_MAP.get(key, no_paren)

        roster_items = set()
        if not dir_df.empty and "Fragrance Name" in dir_df.columns:
            for item in dir_df["Fragrance Name"].dropna():
                c_item = _canonical_item(item)
                if c_item:
                    roster_items.add(c_item)
        if "Base Layer" in matrix_df.columns:
            for b in matrix_df["Base Layer"].dropna().unique():
                b_str = str(b).strip()
                if b_str and "/" not in b_str and " or " not in b_str.lower():
                    c_item = _canonical_item(b_str)
                    if c_item:
                        roster_items.add(c_item)
        if "Top Layer" in matrix_df.columns:
            for t in matrix_df["Top Layer"].dropna().unique():
                t_str = str(t).strip()
                if t_str and "/" not in t_str and " or " not in t_str.lower():
                    c_item = _canonical_item(t_str)
                    if c_item:
                        roster_items.add(c_item)

        all_items = sorted(roster_items)

        col_l1, col_l2, col_l3 = st.columns([2, 2, 1.5])
        with col_l1:
            base_choice = st.selectbox(
                "1st Layer (Base Cream or Cologne 1)",
                all_items,
                index=0,
                key="lab_base_choice",
            )
        with col_l2:
            top_choice = st.selectbox(
                "2nd Layer (Top Cologne)",
                all_items,
                index=min(1, len(all_items) - 1),
                key="lab_top_choice",
            )
        with col_l3:
            season_choices = [
                "Summer (High Heat 75°F – 95°F+)",
                "Spring (Warming 55°F – 70°F)",
                "Early Fall (Transitional 58°F – 72°F)",
                "Fall (Crisp 45°F – 60°F)",
                "Pre-Spring (Transitional 45°F – 58°F)",
                "Winter (Deep Cold < 45°F)",
            ]
            default_s_idx = next(
                (i for i, s in enumerate(season_choices) if s.split("(")[0].strip().lower() in active_band.lower()),
                2,
            )
            test_season = st.selectbox(
                "Target Weather Band",
                season_choices,
                index=default_s_idx,
                key="lab_target_season",
            )

        @st.cache_data(ttl=3600, show_spinner=False)
        def _cached_eval(b, t, s, _dir, _tax):
            return evaluate_pairing(b, t, _dir, _tax, active_season=s)

        result = _cached_eval(base_choice, top_choice, test_season, dir_df, tax_df)

        # Telemetry & Score Cards
        m1, m2, m3 = st.columns(3)
        m1.metric("Harmony Score", f"{result['score']} / 100", result["verdict"])
        m2.metric("Projected Sillage", result["projection"])
        m3.metric("Auto-Routed Scenarios", ", ".join(result["eligible_scenarios"]))

        st.markdown(f"""<div class="metric-card" style="padding: 14px 16px; margin-top: 8px;">
<div style="margin-bottom: 6px;">
    <span class="badge-tag">{result['verdict'].upper()}</span>
    <span class="badge-scenario">🎯 {', '.join(result['eligible_scenarios'])}</span>
</div>
<h3 style="color: #58A6FF; margin: 4px 0 8px 0;">{result['suggested_name']}</h3>
<div style="font-size: 13.5px; color: #E6EDF3; margin-bottom: 6px;">
    <strong>Application Protocol:</strong> {result['protocol']}
</div>
<div style="font-size: 12.5px; color: #8B949E;">
    <strong>Routed Seasons:</strong> {' • '.join(result['eligible_seasons'])}
</div>
</div>""", unsafe_allow_html=True)

        # Extracted Notes Comparison
        n_col1, n_col2 = st.columns(2)
        with n_col1:
            st.caption(f"**Layer 1 Notes ({base_choice}):** {', '.join(result['notes_a']) or 'No direct DB notes mapped'}")
        with n_col2:
            st.caption(f"**Layer 2 Notes ({top_choice}):** {', '.join(result['notes_b']) or 'No direct DB notes mapped'}")

        for s in result["synergies"]:
            st.success(f"✓ {s}")
        for w in result["warnings"]:
            st.warning(f"⚠ {w}")
        for c in result["clashes"]:
            st.error(f"✕ {c}")

        # Save Winning Blend Form
        with st.form("save_custom_blend_form"):
            st.subheader("💾 Save Winning Blend to Fragrance Matrix")
            c_name = st.text_input("Custom Profile Name", value=result["suggested_name"])
            f_col1, f_col2 = st.columns(2)
            with f_col1:
                c_scen = st.multiselect(
                    "Eligible Scenarios",
                    ["WP", "EC", "DN", "LO", "NL"],
                    default=result["eligible_scenarios"],
                )
            with f_col2:
                c_seasons = st.multiselect(
                    "Eligible Seasonal Brackets",
                    season_choices,
                    default=result["eligible_seasons"],
                )
            c_notes = st.text_area("Scent Profile & Notes Breakdown", value=result["breakdown"])

            if st.form_submit_button("💾 Save Blend to Matrix", use_container_width=True):
                pairing_type = "Body Cream Layer" if "cream" in base_choice.lower() else "Cologne Mixology"
                payload = {
                    "Pairing Type": pairing_type,
                    "Base Layer": base_choice,
                    "Particle Primer Compatible": result["primer_compatible"],
                    "Top Layer": top_choice,
                    "Custom Profile Name": c_name.strip() or result["suggested_name"],
                    "Eligible Scenarios": ", ".join(c_scen) if c_scen else "EC",
                    "Projection Strength": result["projection"],
                    "Scent Profile & Notes Breakdown": c_notes.strip(),
                    "Eligible Seasons": ", ".join(c_seasons) if c_seasons else test_season,
                    "Harmony Score": result["score"],
                }
                spreadsheet_handle = get_spreadsheet_handle()
                ok, msg = save_custom_blend(payload, spreadsheet=spreadsheet_handle)
                if ok:
                    st.success(msg)
                    st.cache_data.clear()

        # Saved Custom Blends Viewer (uses batch-loaded sheet data + local JSON cache with zero extra API calls)
        saved_blends_df = custom_blends_df if not custom_blends_df.empty else load_custom_blends(spreadsheet=None)
        if not saved_blends_df.empty:
            with st.expander(f"📚 Saved Custom Blends ({len(saved_blends_df)})", expanded=False):
                st.dataframe(saved_blends_df, use_container_width=True, hide_index=True)

        # Wishlist / Missing DNA Gap Finder
        with st.expander("🧬 Top Wishlist / Missing DNA Recommendations", expanded=False):
            st.caption("Unowned notes in Note_Taxonomy_DB ranked by how many bottles in your current collection they bridge with:")
            @st.cache_data(ttl=3600, show_spinner=False)
            def get_cached_missing_dna(_df):
                return find_missing_dna_gaps(_df, top_n=8)
            gaps = get_cached_missing_dna(tax_df)
            if gaps:
                st.dataframe(pd.DataFrame(gaps), use_container_width=True, hide_index=True)

# ---------------------------------------------------------
# TAB 3: STANDALONE DIRECTORY
# ---------------------------------------------------------
with tab_directory:
    st.header("Fragrance Directory")
    search_q = st.text_input("🔍 Search notes, cologne names, or DNA", placeholder="e.g. Sage, Ambroxan, YSL Y, Aventus, Vetiver...")
    if search_q:
        mask = matrix_df.astype(str).apply(lambda row: row.str.contains(search_q, case=False).any(), axis=1)
        res = deduplicate_catalog(matrix_df[mask])
        st.write(f"Found **{len(res)}** unique references:")
        disp = [c for c in ['Custom Profile Name', 'Base Layer', 'Top Layer', 'Scent Profile & Notes Breakdown'] if c in res.columns]
        st.dataframe(res[disp], use_container_width=True, hide_index=True)
    else:
        st.info("Type a note or fragrance name above to query matching profiles.")

# ---------------------------------------------------------
# TAB 4: 🧳 TRIP CAPSULE PLANNER
# ---------------------------------------------------------
with tab_planner:
    st.header("🧳 Trip Capsule Planner")
    st.caption("Custom capsule builder, slot-level shuffling, full tactical playbook, and trip save management.")
    
    if "trip_offsets" not in st.session_state:
        st.session_state.trip_offsets = {"base_1": 0, "base_2": 1, "col_1": 0, "col_2": 0, "col_3": 0, "col_4": 0, "col_5": 0, "col_6": 0}
    if "trip_bottle_count" not in st.session_state:
        st.session_state.trip_bottle_count = 1
    if "trip_manual_bases" not in st.session_state:
        st.session_state.trip_manual_bases = {"base_1": "Auto (Engine Pick)", "base_2": "Auto (Engine Pick)"}
    if "trip_manual_cols" not in st.session_state:
        st.session_state.trip_manual_cols = {}
    saved_trips_data = load_saved_trips()
    
    if saved_trips_data:
        with st.expander("📂 View / Load Saved Trip Capsules", expanded=False):
            trip_choice = st.selectbox("Select Saved Itinerary", list(saved_trips_data.keys()))
            if trip_choice:
                t_record = saved_trips_data[trip_choice]
                t_dest = t_record.get('dest', 'N/A')
                t_dates = t_record.get('dates', 'N/A')
                bases_list = [b.get('name', '') for b in t_record.get('bases', [])]
                colognes_list = [c.get('name', '') for c in t_record.get('colognes', [])]
                st.write(f"**Trip:** {trip_choice} | **Destination:** {t_dest} | **Dates:** {t_dates}")
                st.write(f"**Bases:** {', '.join(bases_list)}")
                st.write(f"**Colognes:** {', '.join(colognes_list)}")
                if st.button(f"🗑️ Delete Saved Itinerary '{trip_choice}'"):
                    delete_saved_trip(trip_choice)
                    st.rerun()
                    
    st.subheader("1. Trip Parameters")
    dest_mode = st.radio("Destination Method", ["🏙️ Choose Preset", "🔍 Search Any City / Island"], index=0, horizontal=True)
    if dest_mode == "🏙️ Choose Preset":
        chosen_dest_label = st.selectbox("Destination Preset", list(PRESET_CITIES.keys()), index=2 if "St. Thomas" in str(list(PRESET_CITIES.keys())) else 0)
        target_lat = PRESET_CITIES[chosen_dest_label]["lat"]
        target_lon = PRESET_CITIES[chosen_dest_label]["lon"]
        resolved_dest_title = chosen_dest_label
    else:
        dest_input = st.text_input("Destination City or Island", value="St. Thomas")
        s_matches = search_city_geocoding(dest_input)
        if s_matches:
            d_choice = st.selectbox("Matching Destination", s_matches, format_func=lambda x: x["label"])
            target_lat = d_choice["lat"]
            target_lon = d_choice["lon"]
            resolved_dest_title = d_choice["label"]
        else:
            target_lat, target_lon = 18.3419, -64.9307
            resolved_dest_title = "St. Thomas, USVI (Default)"
            
    d_start = local_now.date() + datetime.timedelta(days=4)
    d_end = d_start + datetime.timedelta(days=6)
    date_range = st.date_input("Travel Dates", value=(d_start, d_end))
    dates_str = f"{date_range[0]} to {date_range[1]}" if len(date_range) == 2 else str(date_range)
    
    st.write("**Scenarios to Cover:**")
    sc1, sc2 = st.columns(2)
    with sc1:
        scen_lo = st.checkbox("🌊 Leisure / Beach", value=True)
        scen_ec = st.checkbox("☕ Casual / Transit", value=True)
        scen_dn = st.checkbox("🍸 Date Night / Dinner", value=True)
    with sc2:
        scen_nl = st.checkbox("🪩 Nightlife / Clubs", value=False)
        scen_wp = st.checkbox("💼 Work / Meetings", value=False)
        
    cream_choice = st.radio("Base Cream Allowance", ["1 Universal Anchor Cream", "2 Dynamic Dual Creams"], index=0, horizontal=True)
    
    target_badges = []
    if scen_lo: target_badges.append("LO")
    if scen_ec: target_badges.append("EC")
    if scen_dn: target_badges.append("DN")
    if scen_nl: target_badges.append("NL")
    if scen_wp: target_badges.append("WP")
    if not target_badges:
        target_badges = ["LO", "EC", "DN"]
        
    s_date = date_range[0] if len(date_range) >= 1 else None
    e_date = date_range[1] if len(date_range) == 2 else s_date
    t_wx = get_trip_weather(target_lat, target_lon, s_date, e_date)
    t_band = evaluate_thermodynamic_band(t_wx["temp"], t_wx["wind_chill"])
    
    st.markdown("---")
    st.subheader("2. Curated Travel Capsule (Slot-by-Slot Shuffling)")
    
    wx_source_label = t_wx.get("source", "Historical Climatology")
    st.markdown(f"""<div style="background-color: #161B22; border-left: 4px solid #58A6FF; border-radius: 8px; padding: 12px 16px; margin-bottom: 12px; font-size: 13.5px;">
<div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
<span>📍 <strong>Location:</strong> <span style="color: #58A6FF; font-weight: 600;">{resolved_dest_title}</span></span>
<span style="font-size: 11.5px; color: #8B949E; background: rgba(255,255,255,0.05); padding: 2px 8px; border-radius: 10px;">📡 {wx_source_label}</span>
</div>
🌡️ <strong>Climate:</strong> ~<strong>{t_wx['temp']:.1f}°F</strong> (Avg High: <strong>{t_wx['high']:.0f}°F</strong> / Low: <strong>{t_wx['low']:.0f}°F</strong>) • {t_wx['humidity']}% Humid<br>
🌴 <strong>Seasonal Bracket:</strong> <span style="color: #39D353; font-weight: 600;">{t_band}</span><br>
🎯 <strong>Coverage Scenarios:</strong> {', '.join(target_badges)}
</div>""", unsafe_allow_html=True)

    capsule = get_capsule_recommendations(t_band, t_wx["temp"], cream_choice, st.session_state.trip_offsets)
    # Build full cream roster from Directory + Unscented Canvas options
    cream_options_list = ["Auto (Engine Pick)"]
    if not dir_df.empty and "Fragrance Name" in dir_df.columns:
        cream_options_list.extend(sorted([
            str(x).strip() for x in dir_df["Fragrance Name"].dropna().unique()
            if "(Body Cream)" in str(x)
        ]))
    for extra_c in ["Unscented Body Lotion", "Unscented Body Butter"]:
        if extra_c not in cream_options_list:
            cream_options_list.append(extra_c)

    b1_man = st.session_state.trip_manual_bases.get("base_1", "Auto (Engine Pick)")
    if b1_man != "Auto (Engine Pick)" and b1_man in cream_options_list:
        base_1 = {"name": b1_man, "desc": "Manual override selected — progressive bottle recommendations below are ranked around this cream."}
    else:
        base_1 = capsule["base_1"]

    base_2 = None
    if capsule["base_2"]:
        b2_man = st.session_state.trip_manual_bases.get("base_2", "Auto (Engine Pick)")
        if b2_man != "Auto (Engine Pick)" and b2_man in cream_options_list:
            base_2 = {"name": b2_man, "desc": "Manual override selected — progressive bottle recommendations below are ranked around both creams."}
        else:
            base_2 = capsule["base_2"]

    active_bases = [base_1] + ([base_2] if base_2 else [])

    st.markdown(f"""<div class="capsule-card">
<span class="badge-tag">FOUNDATION ANCHOR #1</span>
<h3 style="color: #58A6FF; margin: 4px 0; font-size: 18px;">{base_1['name']}</h3>
<p style="margin: 0; font-size: 13px; color: #8B949E;">{base_1['desc']}</p>
</div>""", unsafe_allow_html=True)
    b1_c1, b1_c2 = st.columns([2, 1])
    with b1_c1:
        b1_idx = cream_options_list.index(b1_man) if b1_man in cream_options_list else 0
        sel_b1 = st.selectbox("Anchor Cream #1 Override", cream_options_list, index=b1_idx, key="sel_manual_b1", label_visibility="collapsed")
        if sel_b1 != st.session_state.trip_manual_bases.get("base_1"):
            st.session_state.trip_manual_bases["base_1"] = sel_b1
            st.rerun()
    with b1_c2:
        if st.button("🎲 Shuffle #1", key="btn_shuf_b1", use_container_width=True):
            st.session_state.trip_manual_bases["base_1"] = "Auto (Engine Pick)"
            st.session_state.trip_offsets["base_1"] += 1
            st.rerun()

    if base_2:
        st.markdown(f"""<div class="capsule-card">
<span class="badge-tag">FOUNDATION ANCHOR #2</span>
<h3 style="color: #BC8CFF; margin: 4px 0; font-size: 18px;">{base_2['name']}</h3>
<p style="margin: 0; font-size: 13px; color: #8B949E;">{base_2['desc']}</p>
</div>""", unsafe_allow_html=True)
        b2_c1, b2_c2 = st.columns([2, 1])
        with b2_c1:
            b2_man = st.session_state.trip_manual_bases.get("base_2", "Auto (Engine Pick)")
            b2_idx = cream_options_list.index(b2_man) if b2_man in cream_options_list else 0
            sel_b2 = st.selectbox("Anchor Cream #2 Override", cream_options_list, index=b2_idx, key="sel_manual_b2", label_visibility="collapsed")
            if sel_b2 != st.session_state.trip_manual_bases.get("base_2"):
                st.session_state.trip_manual_bases["base_2"] = sel_b2
                st.rerun()
        with b2_c2:
            if st.button("🎲 Shuffle #2", key="btn_shuf_b2", use_container_width=True):
                st.session_state.trip_manual_bases["base_2"] = "Auto (Engine Pick)"
                st.session_state.trip_offsets["base_2"] += 1
                st.rerun()

    # Build full collection list for manual overrides
    if HAS_PROGRESSIVE_TRIP:
        all_trip_colognes = get_all_unique_colognes(matrix_df=matrix_df, dir_df=dir_df)
    else:
        all_trip_colognes = sorted([
            str(x).strip() for x in dir_df.get("Fragrance Name", pd.Series([], dtype=str)).dropna().unique()
            if "(Body Cream)" not in str(x) and "Particle No. 34" not in str(x)
        ]) if not dir_df.empty else []

    manual_bottle_options = ["Auto (Engine Pick)"] + all_trip_colognes
    base_names_for_rank = [b["name"] for b in active_bases]

    # Build progressive roster slot-by-slot, honoring any manual override locks
    colognes = []
    selected_names_so_far = []
    pool_fallback = [capsule["col_1"], capsule["col_2"], capsule["col_3"], capsule["col_4"]]

    for slot_i in range(1, st.session_state.trip_bottle_count + 1):
        slot_key = f"col_{slot_i}"
        man_choice = st.session_state.trip_manual_cols.get(slot_key, "Auto (Engine Pick)")
        if man_choice != "Auto (Engine Pick)" and man_choice in all_trip_colognes:
            entry = {
                "name": man_choice,
                "role": "🔒 Manual Override Selected",
                "notes": "Locked manually — subsequent slots re-rank around this bottle."
            }
        elif rank_next_capsule_candidates is not None and not tax_df.empty and all_trip_colognes:
            ranked = rank_next_capsule_candidates(
                selected_bases=base_names_for_rank,
                selected_colognes=selected_names_so_far,
                all_candidates=all_trip_colognes,
                target_badges=target_badges,
                matrix_df=matrix_df,
                dir_df=dir_df,
                tax_df=tax_df,
                active_season=t_band,
            )
            if ranked:
                off = st.session_state.trip_offsets.get(slot_key, 0) % len(ranked)
                entry = ranked[off]
            else:
                entry = pool_fallback[(slot_i - 1) % len(pool_fallback)]
        else:
            entry = pool_fallback[(slot_i - 1) % len(pool_fallback)]

        colognes.append(entry)
        selected_names_so_far.append(entry["name"])

    hdr_c1, hdr_c2, hdr_c3 = st.columns([2.5, 1.2, 1.2])
    with hdr_c1:
        st.write(f"**Curated {len(colognes)}-Bottle Roster:**")
    with hdr_c2:
        if st.button("➕ Add Bottle", key="btn_add_trip_bottle", use_container_width=True, disabled=(st.session_state.trip_bottle_count >= 6)):
            st.session_state.trip_bottle_count += 1
            st.rerun()
    with hdr_c3:
        if st.button("➖ Remove Bottle", key="btn_rem_trip_bottle", use_container_width=True, disabled=(st.session_state.trip_bottle_count <= 1)):
            rem_key = f"col_{st.session_state.trip_bottle_count}"
            st.session_state.trip_manual_cols.pop(rem_key, None)
            st.session_state.trip_bottle_count -= 1
            st.rerun()

    for i, col in enumerate(colognes, 1):
        slot_key = f"col_{i}"
        st.markdown(f"""<div style="background-color: #161B22; border-left: 4px solid #58A6FF; border-radius: 6px; padding: 10px 14px; margin-bottom: 4px;">
<div style="font-size: 14.5px; font-weight: 600; color: #E6EDF3;">Bottle #{i}: <span style="color: #58A6FF;">{col['name']}</span></div>
<div style="font-size: 12px; color: #BC8CFF; margin-top: 1px;">{col['role']}</div>
<div style="font-size: 12.5px; color: #8B949E; margin-top: 3px;">{col['notes']}</div>
</div>""", unsafe_allow_html=True)
        c_box1, c_box2 = st.columns([3, 1])
        with c_box1:
            curr_man = st.session_state.trip_manual_cols.get(slot_key, "Auto (Engine Pick)")
            man_idx = manual_bottle_options.index(curr_man) if curr_man in manual_bottle_options else 0
            sel_man = st.selectbox(
                f"Bottle #{i} Manual Override",
                manual_bottle_options,
                index=man_idx,
                key=f"sel_manual_{slot_key}",
                label_visibility="collapsed"
            )
            if sel_man != curr_man:
                st.session_state.trip_manual_cols[slot_key] = sel_man
                st.rerun()
        with c_box2:
            if st.button(f"🎲 Swap #{i}", key=f"btn_shuf_{slot_key}", use_container_width=True):
                st.session_state.trip_manual_cols[slot_key] = "Auto (Engine Pick)"
                st.session_state.trip_offsets[slot_key] += 1
                st.rerun()

    st.markdown("---")
    st.subheader("3. Exhaustive Trip Deployment Playbook (All Combinations)")
    st.caption("Full tactical matrix displaying every combination achievable with your selected travel kit across your chosen scenarios:")
    
    playbook_df = generate_all_playbook_combinations(active_bases, colognes, target_badges, matrix_df)
    if HAS_TRIP_SCORER and not tax_df.empty:
        scored_playbook = score_trip_capsule(active_bases, colognes, target_badges, dir_df, tax_df, active_season=t_band)
        if not scored_playbook.empty:
            st.markdown("**🧪 Live Note-Engine Audit (Harmony Score, Clash & Weather-Fit Check):**")
            col_s1, col_s2, col_s3 = st.columns(3)
            avg_score = round(scored_playbook["Harmony Score"].mean(), 1)
            clash_cnt = int((scored_playbook["Clashes"].astype(str).str.strip() != "None").sum())
            elite_cnt = int((scored_playbook["Harmony Score"] >= 80).sum())
            col_s1.metric("Avg Capsule Harmony", f"{avg_score} / 100")
            col_s2.metric("Elite Combos (80+)", f"{elite_cnt} / {len(scored_playbook)}")
            col_s3.metric("Clash Flags", clash_cnt)
            # Merge Harmony Score, Verdict, Weather Fit, and Clashes onto playbook_df by matching Base + Top
            playbook_df = playbook_df.copy()
            score_lookup = {
                (str(r["Base Layer"]).strip().lower(), str(r["Top Layer"]).strip().lower()): r
                for _, r in scored_playbook.iterrows()
            }
            scores_col, verdicts_col, wx_col, clash_col = [], [], [], []
            for _, row in playbook_df.iterrows():
                b_key = str(row.get("Base Layer", "")).strip().lower()
                t_key = str(row.get("Top Layer / Cologne", "")).strip().lower()
                if "clean canvas" in b_key or "none" in b_key:
                    scores_col.append("Solo")
                    verdicts_col.append("Clean Canvas")
                    wx_col.append("Destination Fit")
                    clash_col.append("None")
                elif (b_key, t_key) in score_lookup:
                    sr = score_lookup[(b_key, t_key)]
                    scores_col.append(f"{sr['Harmony Score']} / 100")
                    verdicts_col.append(sr["Verdict"])
                    wx_col.append(sr["Weather Fit"])
                    clash_col.append(sr["Clashes"])
                else:
                    scores_col.append("—")
                    verdicts_col.append("—")
                    wx_col.append("—")
                    clash_col.append("None")
            playbook_df["Harmony Score"] = scores_col
            playbook_df["Note Engine Verdict"] = verdicts_col
            playbook_df["Weather Fit"] = wx_col
            playbook_df["Clash Alert"] = clash_col
    st.dataframe(playbook_df, use_container_width=True, hide_index=True)
    
    st.markdown("---")
    st.subheader("4. 💾 Save This Capsule Itinerary")
    save_col1, save_col2 = st.columns([3, 1])
    with save_col1:
        new_trip_name = st.text_input("Itinerary Name", value=f"{resolved_dest_title} Capsule")
    with save_col2:
        st.write("")
        st.write("")
        if st.button("💾 Save Trip Plan", use_container_width=True):
            trip_payload = {
                "dest": resolved_dest_title,
                "dates": dates_str,
                "temp": t_wx["temp"],
                "band": t_band,
                "bases": active_bases,
                "colognes": colognes,
                "scenarios": target_badges,
                "saved_at": get_local_now().strftime("%Y-%m-%d %I:%M %p")
            }
            if save_trip(new_trip_name, trip_payload):
                st.success(f"Trip '{new_trip_name}' saved to disk!")
                st.rerun()
