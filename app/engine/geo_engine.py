import swisseph as swe
import math
import os
import requests
import numpy as np
from typing import Dict, Any, List, Optional, Set, Tuple

from app.engine.core.models import BirthInput
from kerykeion import AstrologicalSubjectFactory
from app.engine.core.utils import measure_time, get_utc_jd_from_input, tz_to_pytz, parse_ymd, parse_hm
from app.engine.core.constants import SWISSEPH_OBJECTS
from app.engine.core.geo_math import (
    to_dms, normalize_lon, generate_geodesic_path, 
    calculate_bearing, interpolate_dateline, destination_point
)
from app.engine.analyzers.astro_goals_matrix import get_goal_profile

PARAN_PLANETS = (
    "Sun",
    "Moon",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
    "Pluto",
)
PARAN_LAT_LIMIT = 70.0
PARAN_ORB_DEG = 1.0
HARMONIOUS_PARAN_PLANETS = {"Venus", "Jupiter", "Sun", "Moon"}
CHALLENGING_PARAN_PLANETS = {"Saturn", "Pluto", "Mars"}


def _normalize_180(deg: float) -> float:
    """Normalize angle in degrees to (-180.0, 180.0]."""
    val = ((deg + 180.0) % 360.0) - 180.0
    if val <= -180.0:
        val += 360.0
    return val


class GeoAstroEngine:

    def _get_equatorial_snapshot(self, jd_ut: float, target_planets=None) -> tuple[float, Dict[str, Tuple[float, float]]]:
        """Compute Greenwich Mean Sidereal Time (deg) and equatorial (RA, Dec) in degrees."""
        gst_deg = swe.sidtime(jd_ut) * 15.0
        objects = target_planets if target_planets is not None else SWISSEPH_OBJECTS.keys()
        coords: Dict[str, Tuple[float, float]] = {}
        for p_name in objects:
            p_id = SWISSEPH_OBJECTS.get(p_name)
            if p_id is None:
                continue
            try:
                res, _ = swe.calc_ut(jd_ut, p_id, swe.FLG_SWIEPH | swe.FLG_EQUATORIAL)
                coords[p_name] = (float(res[0]), float(res[1]))
            except Exception:
                continue
        return gst_deg, coords

    @measure_time
    def calculate_parans(
        self,
        jd_ut: float,
        planet_coords: Optional[Dict[str, Tuple[float, float]]] = None,
        gst_deg: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Analytically compute Latitudinal Parans for the 10 classical/modern major planets (45 pairs).
        Uses the exact same equatorial (RA, Dec) and GMST as get_astrocartography_lines so
        (lat, crossing_lon) lands strictly on ACG line intersections.
        """
        if planet_coords is None or gst_deg is None:
            computed_gst, computed_coords = self._get_equatorial_snapshot(jd_ut, PARAN_PLANETS)
            if gst_deg is None:
                gst_deg = computed_gst
            if planet_coords is None:
                planet_coords = computed_coords

        active_planets = [p for p in PARAN_PLANETS if p in planet_coords]
        parans: List[Dict[str, Any]] = []

        unit_vecs: Dict[str, Tuple[float, float, float]] = {}
        for p in active_planets:
            ra_deg, dec_deg = planet_coords[p]
            ra_rad = math.radians(ra_deg)
            dec_rad = math.radians(dec_deg)
            cos_dec = math.cos(dec_rad)
            unit_vecs[p] = (
                cos_dec * math.cos(ra_rad),
                cos_dec * math.sin(ra_rad),
                math.sin(dec_rad),
            )

        def _append_meridian_horizon(
            mer_planet: str,
            mer_ra: float,
            hor_planet: str,
            hor_ra: float,
            hor_dec: float,
        ) -> None:
            tan_dec = math.tan(math.radians(hor_dec))
            if abs(tan_dec) <= 1e-6:
                return
            for angle1, lst in (("MC", mer_ra % 360.0), ("IC", (mer_ra + 180.0) % 360.0)):
                h2 = _normalize_180(lst - hor_ra)
                lat = math.degrees(math.atan(-math.cos(math.radians(h2)) / tan_dec))
                if abs(lat) > PARAN_LAT_LIMIT:
                    continue
                angle2 = "ASC" if h2 < 0 else "DSC"
                crossing_lon = _normalize_180(lst - gst_deg)
                parans.append(
                    {
                        "p1": mer_planet,
                        "angle1": angle1,
                        "p2": hor_planet,
                        "angle2": angle2,
                        "lat": round(lat, 2),
                        "crossing_lon": round(crossing_lon, 2),
                        "type": "meridian_horizon",
                    }
                )

        n_planets = len(active_planets)
        for i in range(n_planets):
            p1 = active_planets[i]
            ra1, dec1 = planet_coords[p1]
            v1x, v1y, v1z = unit_vecs[p1]
            for j in range(i + 1, n_planets):
                p2 = active_planets[j]
                ra2, dec2 = planet_coords[p2]
                v2x, v2y, v2z = unit_vecs[p2]

                # 1. Meridian x Horizon in both directions (P1->P2 and P2->P1)
                _append_meridian_horizon(p1, ra1, p2, ra2, dec2)
                _append_meridian_horizon(p2, ra2, p1, ra1, dec1)

                # 2. Horizon x Horizon via scalar 3D cross-product
                cx = v1y * v2z - v1z * v2y
                cy = v1z * v2x - v1x * v2z
                cz = v1x * v2y - v1y * v2x
                norm_n = math.sqrt(cx * cx + cy * cy + cz * cz)
                if norm_n < 1e-6:
                    continue
                nx, ny, nz = cx / norm_n, cy / norm_n, cz / norm_n
                for sx, sy, sz in ((nx, ny, nz), (-nx, -ny, -nz)):
                    z_clamped = max(-1.0, min(1.0, sz))
                    lat = math.degrees(math.asin(z_clamped))
                    if abs(lat) > PARAN_LAT_LIMIT:
                        continue
                    lst = math.degrees(math.atan2(sy, sx)) % 360.0
                    crossing_lon = _normalize_180(lst - gst_deg)
                    h1 = _normalize_180(lst - ra1)
                    h2 = _normalize_180(lst - ra2)
                    angle1 = "ASC" if h1 < 0 else "DSC"
                    angle2 = "ASC" if h2 < 0 else "DSC"
                    parans.append(
                        {
                            "p1": p1,
                            "angle1": angle1,
                            "p2": p2,
                            "angle2": angle2,
                            "lat": round(lat, 2),
                            "crossing_lon": round(crossing_lon, 2),
                            "type": "horizon_horizon",
                        }
                    )

        return parans

    def match_parans_for_latitude(
        self,
        parans: List[Dict[str, Any]],
        target_lat: float,
        goal_key: Optional[str] = None,
        afflicted_planets: Optional[Set[str]] = None,
        limit: int = 5,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Match top latitudinal parans within +-1.0 deg of city_lat and classify tone."""
        if not parans or abs(target_lat) > PARAN_LAT_LIMIT + PARAN_ORB_DEG:
            return [], 0

        afflicted = afflicted_planets or set()
        target_set: Set[str] = set()
        avoid_set: Set[str] = set(afflicted)

        if goal_key:
            profile = get_goal_profile(goal_key)
            target_set = set(profile.get("target_planets", []))
            avoid_set |= set(profile.get("avoid_hard_aspects_from", []))

        matched: List[Dict[str, Any]] = []
        for paran in parans:
            delta_deg = abs(float(target_lat) - float(paran["lat"]))
            if delta_deg > PARAN_ORB_DEG:
                continue
            strength = round(1.0 - (delta_deg / PARAN_ORB_DEG), 2)
            delta_km = round(delta_deg * 111.32, 1)
            p1, p2 = paran["p1"], paran["p2"]

            if goal_key:
                if p1 in avoid_set or p2 in avoid_set:
                    tone = "challenging"
                elif p1 in target_set and p2 in target_set:
                    tone = "harmonious"
                else:
                    tone = "neutral"
            else:
                if p1 in afflicted or p2 in afflicted or (
                    p1 in CHALLENGING_PARAN_PLANETS and p2 in CHALLENGING_PARAN_PLANETS
                ):
                    tone = "challenging"
                elif p1 in HARMONIOUS_PARAN_PLANETS and p2 in HARMONIOUS_PARAN_PLANETS:
                    tone = "harmonious"
                else:
                    tone = "neutral"

            matched.append(
                {
                    **paran,
                    "delta_deg": round(delta_deg, 2),
                    "delta_km": delta_km,
                    "strength": strength,
                    "tone": tone,
                }
            )

        matched.sort(key=lambda item: (-item["strength"], item["delta_km"]))
        total_count = len(matched)
        return (matched[:limit] if limit > 0 else matched), total_count

    # ==========================================
    # 1. АСТРОКАРТОГРАФИЯ (ACG)
    # ==========================================
    @measure_time
    def get_astrocartography_lines(self, inp: BirthInput) -> Dict[str, Any]:
        result = {}
        jd = get_utc_jd_from_input(inp)
        gst_deg, eq_coords = self._get_equatorial_snapshot(jd)
        MAX_MERCATOR_LAT = 85.0
        base_lats = np.arange(-MAX_MERCATOR_LAT, MAX_MERCATOR_LAT + 1, 1.0).tolist()
        
        for p_name, (ra, decl) in eq_coords.items():
            lines = {"MC": [], "IC": [], "ASC": [], "DSC": [], "Zenith": []}
            
            lon_mc = normalize_lon(ra - gst_deg)
            lon_ic = normalize_lon(ra - gst_deg + 180.0)
            mc_pts, ic_pts = [], []
            for lat in range(int(-MAX_MERCATOR_LAT), int(MAX_MERCATOR_LAT) + 1, 5): 
                mc_pts.append([float(lat), round(lon_mc, 3)])
                ic_pts.append([float(lat), round(lon_ic, 3)])
            
            lines["MC"] = [mc_pts]; lines["IC"] = [ic_pts]; lines["Zenith"] = [round(decl, 3), round(lon_mc, 3)]
            
            asc_segments, dsc_segments = [], []
            curr_asc, curr_dsc = [], []
            prev_asc, prev_dsc = None, None
            
            limit_real = 90.0 - abs(decl)
            limit_map = min(limit_real, MAX_MERCATOR_LAT)
            lats = [lat for lat in base_lats if abs(lat) < (limit_map - 2.0)]
            
            if limit_real < MAX_MERCATOR_LAT:
                steps = [2.0, 1.0, 0.5, 0.2, 0.1, 0.05, 0.01]
                for s in steps:
                    if (limit_map - s) > lats[-1]: lats.extend([limit_map - s, -limit_map + s])
                lats.extend([limit_map, -limit_map])
            else: 
                lats.extend([MAX_MERCATOR_LAT, -MAX_MERCATOR_LAT])
                
            lats = sorted(list(set(lats)))
            decl_rad = math.radians(decl)
            tan_decl = math.tan(decl_rad)
            
            for lat in lats:
                try: 
                    tan_lat = math.tan(math.radians(lat))
                    cos_h = -tan_lat * tan_decl
                except: continue
                
                if cos_h > 1.0: cos_h = 1.0
                elif cos_h < -1.0: cos_h = -1.0
                
                h_deg = math.degrees(math.acos(cos_h))
                
                # Линия ASC
                lon_asc = normalize_lon((ra - h_deg) - gst_deg)
                if prev_asc is not None:
                    p_lat, p_lon = prev_asc; diff = lon_asc - p_lon
                    if abs(diff) > 180:
                        pt_end, pt_start = interpolate_dateline(p_lat, p_lon, lat, lon_asc)
                        if pt_end: curr_asc.append(pt_end); asc_segments.append(curr_asc); curr_asc = [pt_start]
                    elif abs(lat) >= (MAX_MERCATOR_LAT - 0.1) and abs(diff) > 20: 
                        asc_segments.append(curr_asc); curr_asc = []
                curr_asc.append([lat, round(lon_asc, 3)]); prev_asc = (lat, lon_asc)
                
                # Линия DSC
                lon_dsc = normalize_lon((ra + h_deg) - gst_deg)
                if prev_dsc is not None:
                    p_lat, p_lon = prev_dsc; diff = lon_dsc - p_lon
                    if abs(diff) > 180:
                        pt_end, pt_start = interpolate_dateline(p_lat, p_lon, lat, lon_dsc)
                        if pt_end: curr_dsc.append(pt_end); dsc_segments.append(curr_dsc); curr_dsc = [pt_start]
                    elif abs(lat) >= (MAX_MERCATOR_LAT - 0.1) and abs(diff) > 20: 
                        dsc_segments.append(curr_dsc); curr_dsc = []
                curr_dsc.append([lat, round(lon_dsc, 3)]); prev_dsc = (lat, lon_dsc)
                
            if curr_asc: asc_segments.append(curr_asc)
            if curr_dsc: dsc_segments.append(curr_dsc)
            lines["ASC"] = asc_segments; lines["DSC"] = dsc_segments
            result[p_name] = lines
        return result

    # ==========================================
    # 2. LOCAL SPACE
    # ==========================================
    @measure_time
    def get_local_space_lines(self, inp: BirthInput) -> Dict[str, Any]:
        jd = get_utc_jd_from_input(inp)
        swe.set_topo(float(inp.lon), float(inp.lat), 0.0)
        observer_coords = (float(inp.lon), float(inp.lat), 0.0)
        
        lines = {}

        # Углы
        try:
            try:
                cusps, ascmc = swe.houses(jd, float(inp.lat), float(inp.lon), b'P')
            except Exception:
                cusps, ascmc = swe.houses(jd, float(inp.lat), float(inp.lon), b'W')
            asc_deg, mc_deg = ascmc[0], ascmc[1]
            ecl_res = swe.calc_ut(jd, swe.ECL_NUT, 0)
            true_obliquity = ecl_res[0][1]

            angles_map = {'Ascendant': asc_deg, 'Medium_Coeli': mc_deg}
            for name, lon_deg in angles_map.items():
                t_res = swe.cotrans((lon_deg, 0.0, 1.0), -true_obliquity)
                ra, dec = t_res[0], t_res[1]
                
                res_az = swe.azalt(jd, swe.EQU2HOR, observer_coords, 0.0, 0.0, (ra, dec, 1.0))
                az_north = (res_az[0] + 180.0) % 360.0

                forward = generate_geodesic_path(inp.lat, inp.lon, az_north, 20000)
                reverse = generate_geodesic_path(inp.lat, inp.lon, (az_north + 180) % 360, 20000)

                lines[name] = {"azimuth": round(az_north, 4), "forward_paths": forward, "reverse_paths": reverse}
        except Exception as e: print(f"❌ Error Angles: {e}")

        # Планеты
        for p_name, p_id in SWISSEPH_OBJECTS.items():
            try:
                flags = swe.FLG_SWIEPH | swe.FLG_TOPOCTR | swe.FLG_EQUATORIAL
                res_pos = swe.calc_ut(jd, p_id, flags)
                planet_coords = tuple(res_pos[0])[:3]
                
                res_az = swe.azalt(jd, swe.EQU2HOR, observer_coords, 0.0, 0.0, planet_coords)
                az_north = (res_az[0] + 180.0) % 360.0

            except Exception as e: continue

            forward = generate_geodesic_path(inp.lat, inp.lon, az_north, 20000)
            reverse = generate_geodesic_path(inp.lat, inp.lon, (az_north + 180) % 360, 20000)

            lines[p_name] = {"azimuth": round(az_north, 4), "forward_paths": forward, "reverse_paths": reverse}

        return lines

    # ==========================================
    # 3. COMBINED SCORING 
    # ==========================================
    @measure_time
    def calculate_city_scores_combined(
        self,
        acg_data,
        ls_data,
        cities,
        birth_lat,
        birth_lon,
        goal_key: str = None,
        parans: Optional[List[Dict[str, Any]]] = None,
        afflicted_planets: Optional[Set[str]] = None,
    ):
        MAX_ORB_KM = 700.0; R_EARTH = 6371.0; LS_ORB_DEGREES = 3.0 
        
        # --- НОВАЯ ЛОГИКА: Получаем целевые планеты ---
        target_planets = None
        target_angles = None
        if goal_key:
            profile = get_goal_profile(goal_key)
            target_planets = profile.get("target_planets", [])
            target_angles = profile.get("target_angles", [])

        line_points, meta_store, line_meta_indices = [], [], []
        for planet, data in acg_data.items():
            # --- ФИЛЬТР ПО ПЛАНЕТЕ ---
            if target_planets and planet not in target_planets:
                continue

            for angle in ['MC', 'IC', 'ASC', 'DSC', 'Zenith']:
                if angle == 'Zenith':
                     if data.get('Zenith'):
                        line_points.append(data['Zenith'])
                        meta_store.append({'planet': planet, 'angle': 'Zenith', 'type': 'zenith'})
                        line_meta_indices.append(len(meta_store)-1)
                else:
                    for segment in data.get(angle, []):
                        for pt in segment:
                            line_points.append(pt)
                            meta_store.append({'planet': planet, 'angle': angle, 'type': 'line'})
                            line_meta_indices.append(len(meta_store)-1)

        if not cities: return []
        city_coords = np.array([[c['lat'], c['lon']] for c in cities], dtype=np.float32)
        city_rads = np.radians(city_coords)
        
        acg_results = {}
        if line_points:
            line_points_arr = np.array(line_points, dtype=np.float32)
            line_rads = np.radians(line_points_arr)
            lat1, lon1 = city_rads[:, 0:1], city_rads[:, 1:2]
            lat2, lon2 = line_rads[:, 0], line_rads[:, 1]
            
            # 🔥 ВЕКТОРНАЯ ОПТИМИЗАЦИЯ: Предотбор по широте перед тяжелой тригонометрией Haversine
            abs_dlat = np.abs(lat2 - lat1)
            candidate_mask = abs_dlat <= 0.1134 # ~6.5 градусов по широте (~720 км)
            valid_city_idx, valid_point_idx = np.where(candidate_mask)

            if len(valid_city_idx) > 0:
                clat1 = city_rads[valid_city_idx, 0]
                clon1 = city_rads[valid_city_idx, 1]
                llat2 = line_rads[valid_point_idx, 0]
                llon2 = line_rads[valid_point_idx, 1]

                cdlat = llat2 - clat1
                cdlon = llon2 - clon1

                a = np.sin(cdlat / 2.0)**2 + np.cos(clat1) * np.cos(llat2) * np.sin(cdlon / 2.0)**2
                c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - np.clip(a, 0, 1)))
                distances_km = R_EARTH * c
                
                within_orb = np.where(distances_km <= MAX_ORB_KM)[0]
                for idx in within_orb:
                    city_idx = valid_city_idx[idx]
                    point_idx = valid_point_idx[idx]
                    dist = float(distances_km[idx])
                    meta = meta_store[line_meta_indices[point_idx]]
                    
                    # --- Бонус за целевые углы ---
                    max_score = 150 if meta['type'] == 'zenith' else 100
                    if target_angles and meta['angle'] in target_angles:
                        max_score *= 1.5

                    score_val = max_score * (1 - (dist / MAX_ORB_KM))
                    aspect = {"planet": meta['planet'], "angle": meta['angle'], "distance_km": int(dist), "score": int(score_val), "type": meta['type']}
                    
                    if city_idx not in acg_results: acg_results[city_idx] = []
                    existing = next((x for x in acg_results[city_idx] if x['planet'] == aspect['planet'] and x['angle'] == aspect['angle']), None)
                    if existing:
                        if aspect['score'] > existing['score']: 
                            existing['distance_km'] = aspect['distance_km']
                            existing['score'] = aspect['score']
                    else: acg_results[city_idx].append(aspect)

        final_cities = []
        for i, city in enumerate(cities):
            current_aspects = acg_results.get(i, [])
            bearing_to_city = calculate_bearing(birth_lat, birth_lon, city['lat'], city['lon'])
            ls_aspects = []
            if ls_data:
                for planet, p_data in ls_data.items():
                    # --- ФИЛЬТР ПО ПЛАНЕТЕ ДЛЯ LOCAL SPACE ---
                    if target_planets and planet not in target_planets:
                        continue

                    planet_az = p_data['azimuth']
                    
                    diff_fwd = abs(bearing_to_city - planet_az)
                    if diff_fwd > 180: diff_fwd = 360 - diff_fwd
                    
                    planet_az_rev = (planet_az + 180.0) % 360.0
                    diff_rev = abs(bearing_to_city - planet_az_rev)
                    if diff_rev > 180: diff_rev = 360 - diff_rev

                    if diff_fwd <= LS_ORB_DEGREES:
                        score = 50 * (1 - diff_fwd/LS_ORB_DEGREES)
                        ls_aspects.append({"planet": planet, "angle": "Local Space", "distance_km": 0, "score": int(score), "type": "ls"})
                    elif diff_rev <= LS_ORB_DEGREES:
                        score = 50 * (1 - diff_rev/LS_ORB_DEGREES)
                        ls_aspects.append({"planet": planet, "angle": "Local Space (Оппозиция)", "distance_km": 0, "score": int(score), "type": "ls"})
            
            has_acg = len(current_aspects) > 0
            has_ls = len(ls_aspects) > 0
            acg_ls_crossing = has_acg and has_ls

            matched_parans: List[Dict[str, Any]] = []
            parans_count = 0
            if parans:
                matched_parans, parans_count = self.match_parans_for_latitude(
                    parans=parans,
                    target_lat=float(city['lat']),
                    goal_key=goal_key,
                    afflicted_planets=afflicted_planets,
                    limit=5,
                )

            all_aspects = current_aspects + ls_aspects
            all_aspects.sort(key=lambda x: x['score'], reverse=True)

            if all_aspects:
                # --- Считаем общий балл для города ---
                total_city_score = float(sum(asp['score'] for asp in all_aspects))
                # Бонус за пересечение ACG-линии и луча Local Space
                if acg_ls_crossing:
                    total_city_score *= 1.2
                # Бонус до +15% * strength за гармоничные широтные параны цели
                if matched_parans and goal_key:
                    best_harmonious_strength = max(
                        (p['strength'] for p in matched_parans if p.get('tone') == 'harmonious'),
                        default=0.0,
                    )
                    if best_harmonious_strength > 0:
                        total_city_score *= (1.0 + 0.15 * best_harmonious_strength)

                c_copy = city.copy()
                c_copy['aspects'] = all_aspects
                c_copy['is_crossing'] = acg_ls_crossing
                c_copy['acg_ls_crossing'] = acg_ls_crossing
                c_copy['parans'] = matched_parans
                c_copy['parans_count'] = parans_count
                c_copy['total_score'] = int(round(total_city_score)) # Добавляем общий балл для сортировки
                final_cities.append(c_copy)
                
        # --- Сортируем города по убыванию общего балла ---
        final_cities.sort(key=lambda x: x.get('total_score', 0), reverse=True)
        return final_cities

    def get_relocation_raw_data(self, inp: BirthInput, target_lat: float, target_lon: float, city_name: str) -> Dict[str, Any]:
        jd = get_utc_jd_from_input(inp)
        try: cusps, ascmc = swe.houses_ex(jd, target_lat, target_lon, b'P')
        except: cusps, ascmc = swe.houses_ex(jd, target_lat, target_lon, b'W')
        houses = cusps[1:]
        planets_data = {}
        for p_name, p_id in SWISSEPH_OBJECTS.items():
            try:
                res, _ = swe.calc_ut(jd, p_id, swe.FLG_SWIEPH)
                pl_lon = res[0]
                house_num = 1
                for i in range(12):
                    c_start = houses[i]
                    c_end = houses[(i + 1) % 12]
                    if c_start < c_end:
                        if c_start <= pl_lon < c_end: house_num = i + 1; break
                    else:
                        if pl_lon >= c_start or pl_lon < c_end: house_num = i + 1; break
                planets_data[p_name] = {"absolute_degree": round(pl_lon, 4), "new_house": house_num}
            except: continue
        return {
            "city": city_name,
            "coordinates": {"lat": target_lat, "lon": target_lon},
            "angles": {"Ascendant": round(ascmc[0], 4), "MC": round(ascmc[1], 4)},
            "cusps": [round(h, 4) for h in houses],
            "planets_in_houses": planets_data
        }

    @measure_time
    def check_single_point(
        self,
        inp: BirthInput,
        target_lat: float,
        target_lon: float,
        target_name: str = "Target",
        goal_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        acg_data = self.get_astrocartography_lines(inp)
        ls_data = self.get_local_space_lines(inp)
        jd = get_utc_jd_from_input(inp)
        parans = self.calculate_parans(jd)

        single_city = [{"name": target_name, "lat": target_lat, "lon": target_lon, "country": "Custom Point"}]

        results = self.calculate_city_scores_combined(
            acg_data,
            ls_data,
            single_city,
            float(inp.lat),
            float(inp.lon),
            goal_key=goal_key,
            parans=parans,
        )
        if results and len(results) > 0:
            return results[0]

        matched_parans, parans_count = self.match_parans_for_latitude(parans, target_lat, goal_key=goal_key, limit=5)
        return {
            "name": target_name,
            "lat": target_lat,
            "lon": target_lon,
            "aspects": [],
            "is_crossing": False,
            "acg_ls_crossing": False,
            "parans": matched_parans,
            "parans_count": parans_count,
        }

    @measure_time
    def check_local_space_point(self, inp: BirthInput, target_lat: float, target_lon: float, target_name: str = "Target") -> Dict[str, Any]:
        bearing_to_target = calculate_bearing(float(inp.lat), float(inp.lon), target_lat, target_lon)
        ls_data = self.get_local_space_lines(inp)
        LS_ORB_DEGREES = 3.0 
        aspects = []
        
        for planet, p_data in ls_data.items():
            planet_az = p_data['azimuth']
            
            diff_fwd = abs(bearing_to_target - planet_az)
            if diff_fwd > 180: diff_fwd = 360 - diff_fwd
            
            planet_az_rev = (planet_az + 180.0) % 360.0
            diff_rev = abs(bearing_to_target - planet_az_rev)
            if diff_rev > 180: diff_rev = 360 - diff_rev

            if diff_fwd <= LS_ORB_DEGREES:
                score = int(100 * (1 - diff_fwd/LS_ORB_DEGREES))
                aspects.append({"planet": planet, "type": "ls", "angle": "Local Space", "azimuth": round(planet_az, 2), "score": score})
            elif diff_rev <= LS_ORB_DEGREES:
                score = int(100 * (1 - diff_rev/LS_ORB_DEGREES))
                aspects.append({"planet": planet, "type": "ls", "angle": "Local Space (Оппозиция)", "azimuth": round(planet_az_rev, 2), "score": score})
                
        aspects.sort(key=lambda x: x['score'], reverse=True)
        return {
            "name": target_name, "center_lat": float(inp.lat), "center_lon": float(inp.lon),
            "lat": target_lat, "lon": target_lon, "bearing": round(bearing_to_target, 2),
            "aspects": aspects, "is_crossing": len(aspects) > 0
        }
    
    def get_local_space_chart(self, inp) -> Dict[str, Any]:
        """
        Рассчитывает круговую карту Local Space: 
        Азимуты (для радиальных линий), Высоту (над/под горизонтом) и аспекты.
        """
        # 1. Получаем Юлианский день (через Kerykeion для надежности)
        y, m, d = parse_ymd(inp.date)
        hh, mm = parse_hm(inp.time)
        subject = AstrologicalSubjectFactory.from_birth_data(
            name=inp.name, year=y, month=m, day=d, hour=hh, minute=mm,
            lng=float(inp.lon), lat=float(inp.lat), tz_str=tz_to_pytz(str(inp.tz))
        )
        swe.set_ephe_path('/usr/share/swisseph')
        jd = subject.julian_day
        
        # 2. Координаты наблюдателя (Долгота, Широта, Высота над морем = 0)
        geopos = (float(inp.lon), float(inp.lat), 0.0)
        
        ls_planets = []
        # Берем классические планеты + Хирон, Узлы, Лилит и Селену
        target_points = [
            "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", 
            "Saturn", "Uranus", "Neptune", "Pluto", "Chiron", 
            "True_North_Lunar_Node", "Mean_Lilith", "Selena"
        ]
        
        for p_name in target_points:
            swe_id = SWISSEPH_OBJECTS.get(p_name)
            if swe_id is None: continue
                
            try:
                # Получаем стандартные эклиптические координаты
                res_ecl, _ = swe.calc_ut(jd, swe_id, swe.FLG_SWIEPH)
            except Exception:
                try:
                    res_ecl, _ = swe.calc_ut(jd, swe_id, swe.FLG_MOSEPH)
                except Exception:
                    continue
            pos = (res_ecl[0], res_ecl[1], res_ecl[2]) # lon, lat, dist
            
            # Переводим эклиптику в горизонтальную систему координат
            # Флаг 0 означает входные данные из эклиптики
            azalt = swe.azalt(jd, 0, geopos, 0, 0, pos)
            
            # В SwissEph азимут по умолчанию считается от Юга (0°) к Западу (90°).
            # Переводим в классический компас: Север (0°), Восток (90°):
            raw_azimuth = azalt[0]
            compass_azimuth = (raw_azimuth + 180) % 360
            
            true_altitude = azalt[1]
            
            ls_planets.append({
                "name": p_name,
                "azimuth": round(compass_azimuth, 4),
                "altitude": round(true_altitude, 4),
                "is_above_horizon": true_altitude > 0
            })
            
        # 3. Считаем аспекты Local Space
        # Для LS используются строгие орбисы, так как энергия очень осязаема
        ls_aspect_rules = {
            0:   ("conjunction", 3.0),
            60:  ("sextile", 2.0),
            90:  ("square", 2.5),
            120: ("trine", 2.0),
            180: ("opposition", 3.0)
        }
        
        aspects = []
        for i in range(len(ls_planets)):
            for j in range(i + 1, len(ls_planets)):
                p1 = ls_planets[i]
                p2 = ls_planets[j]
                
                # Ищем кратчайшее расстояние по кругу
                diff = abs(p1["azimuth"] - p2["azimuth"])
                if diff > 180:
                    diff = 360 - diff
                    
                for angle, (asp_name, max_orb) in ls_aspect_rules.items():
                    orb = abs(diff - angle)
                    if orb <= max_orb:
                        aspects.append({
                            "p1": p1["name"],
                            "p2": p2["name"],
                            "type": asp_name,
                            "orb": round(orb, 4)
                        })
                        
        return {
            "meta": {
                "type": "local_space_chart",
                "lat": inp.lat,
                "lon": inp.lon
            },
            "planets": ls_planets,
            "aspects": aspects
        }