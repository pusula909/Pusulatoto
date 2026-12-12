import math
import random
import requests
import streamlit as st
from data_engine import HEADERS, URL_API

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_team_pressure_stats(team_id, league_code, event_ids):
    """Son 3 maçtan isabetli şut, toplam şut, korner ve ilk 11 kadro sürekliliğini çıkarır."""
    res = {"sot_pg": None, "shots_pg": None, "corners_pg": None, "dominance": 50, "lineup_stability": 100, "missing_regulars": []}
    if not team_id or not league_code or not event_ids:
        return res

    sot_list, shots_list, cor_list = [], [], []
    match_starters = []

    for eid in event_ids[-3:]:
        try:
            r = requests.get(f"{URL_API}{league_code}/summary?event={eid}", headers=HEADERS, timeout=6)
            if r.status_code != 200:
                continue
            data = r.json()
            for tb in data.get("boxscore", {}).get("teams", []):
                if str(tb.get("team", {}).get("id")) == str(team_id):
                    for st_item in tb.get("statistics", []):
                        nm = str(st_item.get("name", "")).lower()
                        val_s = str(st_item.get("displayValue", "0")).split(" ")[0]
                        try:
                            val = float(val_s)
                        except Exception:
                            continue
                        if nm in ("shotsontarget", "shotsongoal"):
                            sot_list.append(val)
                        elif nm in ("totalshots", "shots"):
                            shots_list.append(val)
                        elif nm in ("cornerkicks", "corners"):
                            cor_list.append(val)

            for r_grp in data.get("rosters", []):
                if str(r_grp.get("team", {}).get("id")) == str(team_id):
                    starters = []
                    for ath in r_grp.get("roster", []):
                        if ath.get("starter") is True:
                            pname = ath.get("athlete", {}).get("shortName") or ath.get("athlete", {}).get("displayName", "")
                            if pname:
                                starters.append(pname)
                    if len(starters) >= 8:
                        match_starters.append(starters)
        except Exception:
            continue

    if sot_list:
        res["sot_pg"] = round(sum(sot_list) / len(sot_list), 1)
    if shots_list:
        res["shots_pg"] = round(sum(shots_list) / len(shots_list), 1)
    if cor_list:
        res["corners_pg"] = round(sum(cor_list) / len(cor_list), 1)

    if res["sot_pg"] is not None or res["corners_pg"] is not None:
        sot_score = min(50, ((res["sot_pg"] or 4.0) / 7.5) * 50)
        cor_score = min(50, ((res["corners_pg"] or 4.5) / 8.0) * 50)
        res["dominance"] = max(20, min(98, round(sot_score + cor_score)))

    if len(match_starters) >= 2:
        prev_set = set(match_starters[-2])
        last_set = set(match_starters[-1])
        missing = [p for p in prev_set if p not in last_set]
        res["missing_regulars"] = missing[:3]
        kept_ratio = len(prev_set.intersection(last_set)) / max(1, len(prev_set))
        res["lineup_stability"] = max(45, min(100, round(kept_ratio * 100)))

    return res

def run_monte_carlo_poisson(lam_h, lam_a, trials=10000):
    """Analitik Poisson dağılımını 10.000 maçlık Monte Carlo simülasyonu ile birleştirir."""
    p1 = p0 = p2 = 0.0
    best_score, best_p = "1-1", 0.0
    for hg in range(7):
        ph = (math.exp(-lam_h) * (lam_h ** hg)) / math.factorial(hg)
        for ag in range(7):
            pa = (math.exp(-lam_a) * (lam_a ** ag)) / math.factorial(ag)
            p = ph * pa
            if p > best_p:
                best_p, best_score = p, f"{hg}-{ag}"
            if hg > ag:
                p1 += p
            elif hg == ag:
                p0 += p
            else:
                p2 += p
    tot = max(0.001, p1 + p0 + p2)
    ap1, ap0, ap2 = p1 / tot, p0 / tot, p2 / tot

    rng = random.Random(int((lam_h * 1000) + (lam_a * 100)))
    mc1 = mc0 = mc2 = 0
    for _ in range(trials):
        g_h = 0
        L_h, p_h = math.exp(-lam_h), 1.0
        while True:
            p_h *= rng.random()
            if p_h <= L_h:
                break
            g_h += 1
        g_a = 0
        L_a, p_a = math.exp(-lam_a), 1.0
        while True:
            p_a *= rng.random()
            if p_a <= L_a:
                break
            g_a += 1
        if g_h > g_a:
            mc1 += 1
        elif g_h == g_a:
            mc0 += 1
        else:
            mc2 += 1

    r1 = round(((ap1 * 0.6) + ((mc1 / trials) * 0.4)) * 100)
    r0 = round(((ap0 * 0.6) + ((mc0 / trials) * 0.4)) * 100)
    return r1, r0, max(1, 100 - r1 - r0), best_score
