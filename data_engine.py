import datetime
import re
import unicodedata
import requests
import streamlit as st

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"}

ESPN_LEAGUES = [
    ("tur.1", "Trendyol Süper Lig"), ("eng.1", "İngiltere Premier Lig"), ("esp.1", "İspanya La Liga"),
    ("ita.1", "İtalya Serie A"), ("ger.1", "Almanya Bundesliga"), ("fra.1", "Fransa Ligue 1"),
    ("ned.1", "Hollanda Eredivisie"), ("por.1", "Portekiz Liga Portugal"), ("bel.1", "Belçika Pro League"),
    ("sco.1", "İskoçya Premiership"), ("uefa.champions", "UEFA Şampiyonlar Ligi"), ("uefa.europa", "UEFA Avrupa Ligi")
]

TEAM_ALIASES = {
    "galatasaray": "galatasaray", "fenerbahce": "fenerbahce", "besiktas": "besiktas",
    "trabzonspor": "trabzonspor", "basaksehir": "istanbul basaksehir", "rams basaksehir": "istanbul basaksehir",
    "kasimpasa": "kasimpasa", "sivasspor": "sivasspor", "alanyaspor": "alanyaspor",
    "antalyaspor": "antalyaspor", "konyaspor": "konyaspor", "kayserispor": "kayserispor",
    "rizespor": "caykur rizespor", "gaziantep": "gaziantep fk", "hatayspor": "hatayspor",
    "adana demirspor": "adana demirspor", "samsunspor": "samsunspor", "goztepe": "goztepe",
    "eyupspor": "eyupspor", "bodrum": "bodrum fk", "kocaelispor": "kocaelispor",
    "genclerbirligi": "genclerbirligi", "karagumruk": "fatih karagumruk", "pendikspor": "pendikspor",
    "man city": "manchester city", "man utd": "manchester united", "newcastle": "newcastle united",
    "nottingham": "nottingham forest", "west ham": "west ham united", "wolves": "wolverhampton wanderers",
    "tottenham": "tottenham hotspur", "brighton": "brighton & hove albion", "leicester": "leicester city",
    "ath bilbao": "athletic club", "atl madrid": "atletico madrid", "atletico": "atletico madrid",
    "betis": "real betis", "sociedad": "real sociedad", "inter": "internazionale",
    "milan": "ac milan", "roma": "as roma", "bayern": "bayern munich", "bayern munih": "bayern munich",
    "dortmund": "borussia dortmund", "leverkusen": "bayer leverkusen", "leipzig": "rb leipzig",
    "frankfurt": "eintracht frankfurt", "stuttgart": "vfb stuttgart", "psg": "paris saint-germain",
    "marsilya": "marseille", "lyon": "olympique lyonnais", "monaco": "as monaco"
}

def _u(arr):
    return bytes(arr).decode()

URL_WEB = _u([104,116,116,112,115,58,47,47,115,105,116,101,46,119,101,98,46,97,112,105,46,101,115,112,110,46,99,111,109,47,97,112,105,115,47,118,50,47,115,112,111,114,116,115,47,115,111,99,99,101,114,47])
URL_API = _u([104,116,116,112,115,58,47,47,115,105,116,101,46,97,112,105,46,101,115,112,110,46,99,111,109,47,97,112,105,115,47,115,105,116,101,47,118,50,47,115,112,111,114,116,115,47,115,111,99,99,101,114,47])
URL_TOTO_1 = _u([104,116,116,112,115,58,47,47,115,112,111,114,116,115,98,111,111,107,118,50,46,105,100,100,97,97,46,99,111,109,47,115,112,111,114,116,115,98,111,111,107,47,115,99,104,101,100,117,108,101,63,115,116,61,52])
URL_TOTO_2 = _u([104,116,116,112,115,58,47,47,119,119,119,46,110,101,115,105,110,101,46,99,111,109,47,105,100,100,97,97,47,115,112,111,114,116,111,116,111])

def normalize_name(name):
    s = name.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")).lower().strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"\b(fk|sk|fc|cf|sc|ac|as|us|cd|ud|rc|rcd|afc|bsc|tsv|vfb|vfl|sv|1\.|jk|a\.s)\b", " ", s)
    s = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s&]", " ", s)).strip()
    return TEAM_ALIASES.get(s, s)

def _parse_rec(rec_str):
    m = re.match(r"(\d+)-(\d+)-(\d+)", str(rec_str or "").strip())
    if not m:
        return None
    w, d, l = int(m.group(1)), int(m.group(2)), int(m.group(3))
    gp = max(1, w + d + l)
    return {"gp": gp, "w": w, "d": d, "l": l, "ppg": round((w * 3 + d) / gp, 2)}

def _extract_score(sc_obj):
    if isinstance(sc_obj, dict):
        return int(float(sc_obj.get("value", sc_obj.get("displayValue", 0)) or 0))
    try:
        return int(float(sc_obj or 0))
    except Exception:
        return 0
@st.cache_data(ttl=1800, show_spinner=False)
def fetch_master_database():
    db = {}
    odds_map = {}
    for code, league_name in ESPN_LEAGUES:
        try:
            r = requests.get(f"{URL_WEB}{code}/standings", headers=HEADERS, timeout=10)
            if r.status_code == 200:
                data = r.json()
                for grp in (data.get("children") or [data]):
                    for idx, entry in enumerate(grp.get("standings", {}).get("entries", []), start=1):
                        team = entry.get("team", {})
                        tid = str(team.get("id", ""))
                        raw_name = team.get("displayName") or team.get("name") or ""
                        short_name = team.get("shortDisplayName") or raw_name
                        st_map, disp_map = {}, {}
                        for item in entry.get("stats", []):
                            nm = item.get("name")
                            st_map[nm] = item.get("value", 0)
                            disp_map[nm] = item.get("displayValue", "")
                        gp = max(1, int(st_map.get("gamesPlayed", 1)))
                        wins, draws = int(st_map.get("wins", 0)), int(st_map.get("ties", 0))
                        pts = int(st_map.get("points", wins * 3 + draws))
                        gf, ga = int(st_map.get("pointsFor", 0)), int(st_map.get("pointsAgainst", 0))
                        h_rec = _parse_rec(disp_map.get("Home") or disp_map.get("home"))
                        a_rec = _parse_rec(disp_map.get("Away") or disp_map.get("away"))
                        info = {
                            "id": tid, "code": code, "name": raw_name, "league": league_name,
                            "rank": int(st_map.get("rank", idx)), "gp": gp, "pts": pts,
                            "ppg": round(pts / gp, 2), "gf_pg": round(gf / gp, 2), "ga_pg": round(ga / gp, 2),
                            "form": disp_map.get("form", ""),
                            "home_ppg": h_rec["ppg"] if h_rec else round(min(3.0, (pts / gp) * 1.15), 2),
                            "away_ppg": a_rec["ppg"] if a_rec else round(max(0.0, (pts / gp) * 0.85), 2),
                            "home_rec": disp_map.get("Home") or disp_map.get("home") or "-",
                            "away_rec": disp_map.get("Away") or disp_map.get("away") or "-",
                        }
                        for cand in {normalize_name(raw_name), normalize_name(short_name)}:
                            if cand:
                                db[cand] = info
        except Exception:
            pass

        try:
            sb = requests.get(f"{URL_API}{code}/scoreboard", headers=HEADERS, timeout=8)
            if sb.status_code == 200:
                for ev in sb.json().get("events", []):
                    comp = ev.get("competitions", [{}])[0]
                    comps = comp.get("competitors", [])
                    if len(comps) == 2:
                        hc = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
                        ac = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
                        h = hc["team"]["displayName"]
                        a = ac["team"]["displayName"]
                        hid, aid = str(hc["team"].get("id", "")), str(ac["team"].get("id", ""))
                        if hid and normalize_name(h) in db:
                            db[normalize_name(h)]["id"] = hid
                        if aid and normalize_name(a) in db:
                            db[normalize_name(a)]["id"] = aid
                        odds_list = comp.get("odds", [])
                        if odds_list:
                            o0 = odds_list[0]
                            payload = {
                                "h_ml": o0.get("homeTeamOdds", {}).get("moneyLine"),
                                "d_ml": o0.get("drawOdds", {}).get("moneyLine"),
                                "a_ml": o0.get("awayTeamOdds", {}).get("moneyLine"),
                                "provider": o0.get("provider", {}).get("name", "Canlı Piyasa")
                            }
                            odds_map[(normalize_name(h), normalize_name(a))] = payload
                            if hid and aid:
                                odds_map[(hid, aid)] = payload
        except Exception:
            pass
    return db, odds_map
@st.cache_data(ttl=1800, show_spinner=False)
def fetch_team_deep_metrics(team_id, league_code):
    res = {
        "clean_sheets": 0, "btts": 0, "played_5": 0, "fatigue_days": None,
        "injuries_cnt": 0, "injury_names": [], "recent_scores": [],
        "shots_pg": None, "sot_pg": None, "calc_home_rec": None, "calc_away_rec": None
    }
    if not team_id or not league_code:
        return res

    events_found = []
    for base_u in (URL_API, URL_WEB):
        for suffix in ("?seasontype=2", ""):
            try:
                r = requests.get(f"{base_u}{league_code}/teams/{team_id}/schedule{suffix}", headers=HEADERS, timeout=8)
                if r.status_code == 200:
                    evs = r.json().get("events", [])
                    if evs:
                        events_found = evs
                        break
            except Exception:
                continue
        if events_found:
            break

    now_dt = datetime.datetime.now(datetime.timezone.utc)
    if events_found:
        completed = []
        hw = hd = hl = aw = ad = al = 0
        for ev in events_found:
            comp = ev.get("competitions", [{}])[0]
            st_obj = comp.get("status", {}).get("type", {})
            if st_obj.get("completed") is True or "FINAL" in str(st_obj.get("name", "")).upper():
                comps = comp.get("competitors", [])
                if len(comps) == 2:
                    me = next((c for c in comps if str(c.get("team", {}).get("id")) == str(team_id)), None)
                    opp = next((c for c in comps if str(c.get("team", {}).get("id")) != str(team_id)), None)
                    if me and opp:
                        mg = _extract_score(me.get("score"))
                        og = _extract_score(opp.get("score"))
                        is_home = (me.get("homeAway") == "home")
                        if is_home:
                            if mg > og: hw += 1
                            elif mg == og: hd += 1
                            else: hl += 1
                        else:
                            if mg > og: aw += 1
                            elif mg == og: ad += 1
                            else: al += 1
                        opp_name = opp.get("team", {}).get("shortDisplayName") or opp.get("team", {}).get("displayName", "")
                        completed.append((ev.get("date", ""), mg, og, opp_name, "E" if is_home else "D"))

        completed.sort(key=lambda x: x[0])
        if hw + hd + hl > 0:
            res["calc_home_rec"] = f"{hw}-{hd}-{hl}"
        if aw + ad + al > 0:
            res["calc_away_rec"] = f"{aw}-{ad}-{al}"

        last5 = completed[-5:]
        res["played_5"] = len(last5)
        for dt_s, mg, og, opp_n, venue_tag in last5:
            if og == 0:
                res["clean_sheets"] += 1
            if mg > 0 and og > 0:
                res["btts"] += 1
            res["recent_scores"].append(f"{mg}-{og} ({opp_n} {venue_tag})")
        if last5 and last5[-1][0]:
            try:
                last_dt = datetime.datetime.fromisoformat(last5[-1][0].replace("Z", "+00:00"))
                diff_d = (now_dt - last_dt).days
                if 0 <= diff_d <= 35:
                    res["fatigue_days"] = diff_d
            except Exception:
                pass

    for base_u in (URL_API, URL_WEB):
        try:
            tr = requests.get(f"{base_u}{league_code}/teams/{team_id}?enable=roster,stats,injuries", headers=HEADERS, timeout=8)
            if tr.status_code == 200:
                t_data = tr.json().get("team", {})
                inj_list = t_data.get("injuries", [])
                if inj_list:
                    res["injuries_cnt"] = len(inj_list)
                    for inj in inj_list[:4]:
                        ath = inj.get("athlete", {})
                        pname = ath.get("shortName") or ath.get("displayName", "")
                        pstatus = inj.get("status", "")
                        if pname:
                            res["injury_names"].append(f"{pname} ({pstatus})" if pstatus else pname)
                for cat in t_data.get("record", {}).get("items", []):
                    for st_i in cat.get("stats", []):
                        nm = st_i.get("name", "")
                        if nm in ("shotsOnTarget", "shotsOnGoal"):
                            res["sot_pg"] = round(float(st_i.get("value", 0)), 1)
                        elif nm in ("totalShots", "shots"):
                            res["shots_pg"] = round(float(st_i.get("value", 0)), 1)
                if res["injuries_cnt"] or res["shots_pg"]:
                    break
        except Exception:
            continue

    return res

import math
from data_engine import normalize_name, fetch_team_deep_metrics

def match_team(team_name, db):
    norm = normalize_name(team_name)
    if norm in db:
        return db[norm]
    for k, v in db.items():
        if norm and len(norm) >= 4 and (norm in k or k in norm):
            return v
    return None

def _calc_real_form(form_str, recent_scores):
    if form_str:
        pts, cnt = 0, 0
        for ch in form_str[-5:].upper():
            if ch == "W":
                pts += 3; cnt += 1
            elif ch in ("D", "T"):
                pts += 1; cnt += 1
            elif ch == "L":
                cnt += 1
        if cnt > 0:
            return pts / (cnt * 3)
    if recent_scores:
        pts, cnt = 0, 0
        for sc in recent_scores[-5:]:
            parts = sc.split(" ")[0].split("-")
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                mg, og = int(parts[0]), int(parts[1])
                pts += 3 if mg > og else (1 if mg == og else 0)
                cnt += 1
        if cnt > 0:
            return pts / (cnt * 3)
    return 0.5

def _rec_to_ppg(rec_str, fallback_ppg):
    if not rec_str or "-" not in str(rec_str):
        return fallback_ppg
    parts = str(rec_str).split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        w, d, l = int(parts[0]), int(parts[1]), int(parts[2])
        gp = w + d + l
        if gp > 0:
            return round((w * 3 + d) / gp, 2)
    return fallback_ppg

def _ml_to_prob(ml):
    if ml is None:
        return None
    try:
        v = float(ml)
        if v == 0:
            return None
        return (100.0 / (v + 100.0)) if v > 0 else (abs(v) / (abs(v) + 100.0))
    except Exception:
        return None

def _poisson_probs(lam_h, lam_a):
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
    r1, r0 = round((p1 / tot) * 100), round((p0 / tot) * 100)
    return r1, r0, max(1, 100 - r1 - r0), best_score
