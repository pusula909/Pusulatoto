import datetime
import re
import unicodedata
import requests
import streamlit as st

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"}

ESPN_LEAGUES = [
    ("tur.1", "Trendyol Süper Lig"), ("tur.2", "Trendyol 1. Lig"),
    ("eng.1", "İngiltere Premier Lig"), ("eng.2", "İngiltere Championship"),
    ("esp.1", "İspanya La Liga"), ("esp.2", "İspanya La Liga 2"),
    ("ita.1", "İtalya Serie A"), ("ita.2", "İtalya Serie B"),
    ("ger.1", "Almanya Bundesliga"), ("ger.2", "Almanya 2. Bundesliga"),
    ("fra.1", "Fransa Ligue 1"), ("ned.1", "Hollanda Eredivisie"),
    ("por.1", "Portekiz Liga Portugal"), ("bel.1", "Belçika Pro League"),
    ("sco.1", "İskoçya Premiership"), ("uefa.champions", "UEFA Şampiyonlar Ligi"),
    ("uefa.europa", "UEFA Avrupa Ligi")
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
    "corum": "corum fk", "corum fk": "corum fk", "amed": "amed", "amed sportif": "amed",
    "amed sportif faaliyetler": "amed", "amed sk": "amed", "erzurumspor": "erzurumspor fk",
    "erzurumspor fk": "erzurumspor fk", "bb erzurumspor": "erzurumspor fk",
    "ankaragucu": "mke ankaragucu", "mke ankaragucu": "mke ankaragucu",
    "sakaryaspor": "sakaryaspor", "boluspor": "boluspor", "bandirmaspor": "bandirmaspor",
    "manisa": "manisa fk", "manisa fk": "manisa fk", "umraniyespor": "umraniyespor",
    "keciorengucu": "ankara keciorengucu", "sanliurfaspor": "sanliurfaspor",
    "igdir": "igdir fk", "igdir fk": "igdir fk", "esenler erokspor": "esenler erokspor",
    "erokspor": "esenler erokspor", "yeni malatyaspor": "yeni malatyaspor",
    "adanaspor": "adanaspor", "altay": "altay",
    "man city": "manchester city", "man utd": "manchester united", "newcastle": "newcastle united",
    "nottingham": "nottingham forest", "west ham": "west ham united", "wolves": "wolverhampton wanderers",
    "tottenham": "tottenham hotspur", "brighton": "brighton & hove albion", "leicester": "leicester city",
    "leeds": "leeds united", "leeds unit": "leeds united", "sunderland": "sunderland",
    "ath bilbao": "athletic club", "atl madrid": "atletico madrid", "atletico": "atletico madrid",
    "betis": "real betis", "sociedad": "real sociedad", "inter": "internazionale",
    "milan": "ac milan", "roma": "as roma", "bayern": "bayern munich", "bayern munih": "bayern munich",
    "dortmund": "borussia dortmund", "leverkusen": "bayer leverkusen", "leipzig": "rb leipzig",
    "frankfurt": "eintracht frankfurt", "stuttgart": "vfb stuttgart", "werder bre": "werder bremen",
    "psg": "paris saint-germain", "marsilya": "marseille", "lyon": "olympique lyonnais", "monaco": "as monaco"
}

def _u(arr):
    return bytes(arr).decode()

URL_WEB = _u([104,116,116,112,115,58,47,47,115,105,116,101,46,119,101,98,46,97,112,105,46,101,115,112,110,46,99,111,109,47,97,112,105,115,47,118,50,47,115,112,111,114,116,115,47,115,111,99,99,101,114,47])
URL_API = _u([104,116,116,112,115,58,47,47,115,105,116,101,46,97,112,105,46,101,115,112,110,46,99,111,109,47,97,112,105,115,47,115,105,116,101,47,118,50,47,115,112,111,114,116,115,47,115,111,99,99,101,114,47])
URL_TOTO_1 = _u([104,116,116,112,115,58,47,47,115,112,111,114,116,115,98,111,111,107,118,50,46,105,100,100,97,97,46,99,111,109,47,115,112,111,114,116,115,98,111,111,107,47,115,99,104,101,100,117,108,101,63,115,116,61,52])

def normalize_name(name):
    s = name.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")).lower().strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"\b(fk|sk|fc|cf|sc|ac|as|us|cd|ud|rc|rcd|afc|bsc|tsv|vfb|vfl|sv|1\.|jk|a\.s|sportif|faaliyetler|kulubu)\b", " ", s)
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
    db, odds_map, finished_scores = {}, {}, {}
    for code, league_name in ESPN_LEAGUES:
        is_uefa = code.startswith("uefa.")
        try:
            r = requests.get(f"{URL_WEB}{code}/standings", headers=HEADERS, timeout=10)
            if r.status_code == 200:
                for grp in (r.json().get("children") or [r.json()]):
                    entries = grp.get("standings", {}).get("entries", [])
                    total_teams = max(1, len(entries))
                    for idx, entry in enumerate(entries, start=1):
                        team = entry.get("team", {})
                        tid = str(team.get("id", ""))
                        raw_name = team.get("displayName") or team.get("name") or ""
                        short_name = team.get("shortDisplayName") or raw_name
                        st_map, disp_map = {}, {}
                        for item in entry.get("stats", []):
                            st_map[item.get("name")] = item.get("value", 0)
                            disp_map[item.get("name")] = item.get("displayValue", "")
                        gp = max(1, int(st_map.get("gamesPlayed", 1)))
                        wins, draws = int(st_map.get("wins", 0)), int(st_map.get("ties", 0))
                        pts = int(st_map.get("points", wins * 3 + draws))
                        gf, ga = int(st_map.get("pointsFor", 0)), int(st_map.get("pointsAgainst", 0))
                        h_rec = _parse_rec(disp_map.get("Home") or disp_map.get("home"))
                        a_rec = _parse_rec(disp_map.get("Away") or disp_map.get("away"))
                        info = {
                            "id": tid, "code": code, "name": raw_name, "league": league_name,
                            "rank": int(st_map.get("rank", idx)), "total_teams": total_teams,
                            "gp": gp, "pts": pts, "ppg": round(pts / gp, 2),
                            "gf_pg": round(gf / gp, 2), "ga_pg": round(ga / gp, 2),
                            "form": disp_map.get("form", ""),
                            "home_ppg": h_rec["ppg"] if h_rec else round(min(3.0, (pts / gp) * 1.15), 2),
                            "away_ppg": a_rec["ppg"] if a_rec else round(max(0.0, (pts / gp) * 0.85), 2),
                            "home_rec": disp_map.get("Home") or disp_map.get("home") or "-",
                            "away_rec": disp_map.get("Away") or disp_map.get("away") or "-",
                        }
                        for cand in {normalize_name(raw_name), normalize_name(short_name)}:
                            if cand:
                                if is_uefa and cand in db:
                                    continue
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
                        h, a = hc["team"]["displayName"], ac["team"]["displayName"]
                        hid, aid = str(hc["team"].get("id", "")), str(ac["team"].get("id", ""))
                        if hid and normalize_name(h) in db and not is_uefa:
                            db[normalize_name(h)]["id"] = hid
                        if aid and normalize_name(a) in db and not is_uefa:
                            db[normalize_name(a)]["id"] = aid
                        st_obj = comp.get("status", {}).get("type", {})
                        if st_obj.get("completed") is True or "FINAL" in str(st_obj.get("name", "")).upper():
                            hg, ag = _extract_score(hc.get("score")), _extract_score(ac.get("score"))
                            res_code = "1" if hg > ag else ("0" if hg == ag else "2")
                            finished_scores[(normalize_name(h), normalize_name(a))] = {"score": f"{hg}-{ag}", "res": res_code}
                        if comp.get("odds"):
                            o0 = comp["odds"][0]
                            pay = {"h_ml": o0.get("homeTeamOdds", {}).get("moneyLine"), "d_ml": o0.get("drawOdds", {}).get("moneyLine"), "a_ml": o0.get("awayTeamOdds", {}).get("moneyLine"), "provider": o0.get("provider", {}).get("name", "Canlı Piyasa")}
                            odds_map[(normalize_name(h), normalize_name(a))] = pay
                            if hid and aid:
                                odds_map[(hid, aid)] = pay
        except Exception:
            pass
    return db, odds_map, finished_scores
@st.cache_data(ttl=1800, show_spinner=False)
def fetch_team_deep_metrics(team_id, league_code, opp_id=None):
    res = {"clean_sheets": 0, "btts": 0, "unbeaten_5": 0, "fatigue_days": None, "recent_scores": [], "recent_event_ids": [], "calc_home_rec": None, "calc_away_rec": None, "h2h_list": [], "h2h_w": 0, "h2h_d": 0, "h2h_l": 0, "injuries_cnt": 0, "injury_names": []}
    if not team_id or not league_code:
        return res
    events_found = []
    for base_u in (URL_API, URL_WEB):
        for suffix in ("?seasontype=2", ""):
            try:
                r = requests.get(f"{base_u}{league_code}/teams/{team_id}/schedule{suffix}", headers=HEADERS, timeout=8)
                if r.status_code == 200 and r.json().get("events"):
                    events_found = r.json()["events"]
                    break
            except Exception:
                continue
        if events_found:
            break

    now_dt = datetime.datetime.now(datetime.timezone.utc)
    if events_found:
        completed, hw, hd, hl, aw, ad, al = [], 0, 0, 0, 0, 0, 0
        for ev in events_found:
            comp = ev.get("competitions", [{}])[0]
            st_obj = comp.get("status", {}).get("type", {})
            if st_obj.get("completed") is True or "FINAL" in str(st_obj.get("name", "")).upper():
                ev_dt_str = ev.get("date", "")
                is_just_finished = False
                if ev_dt_str:
                    try:
                        ev_dt = datetime.datetime.fromisoformat(ev_dt_str.replace("Z", "+00:00"))
                        if abs((now_dt - ev_dt).total_seconds()) < 18 * 3600:
                            is_just_finished = True
                    except Exception:
                        pass
                comps = comp.get("competitors", [])
                if len(comps) == 2:
                    me = next((c for c in comps if str(c.get("team", {}).get("id")) == str(team_id)), None)
                    opp = next((c for c in comps if str(c.get("team", {}).get("id")) != str(team_id)), None)
                    if me and opp:
                        mg, og = _extract_score(me.get("score")), _extract_score(opp.get("score"))
                        is_home = (me.get("homeAway") == "home")
                        opp_tid = str(opp.get("team", {}).get("id", ""))
                        if opp_id and opp_tid == str(opp_id) and not is_just_finished:
                            res["h2h_list"].append(f"{mg}-{og} ({'E' if is_home else 'D'})")
                            if mg > og: res["h2h_w"] += 1
                            elif mg == og: res["h2h_d"] += 1
                            else: res["h2h_l"] += 1
                        if is_home:
                            hw += int(mg > og); hd += int(mg == og); hl += int(mg < og)
                        else:
                            aw += int(mg > og); ad += int(mg == og); al += int(mg < og)
                        opp_n = opp.get("team", {}).get("shortDisplayName") or opp.get("team", {}).get("displayName", "")
                        if not is_just_finished:
                            completed.append((ev_dt_str, mg, og, opp_n, "E" if is_home else "D", str(ev.get("id", ""))))
        completed.sort(key=lambda x: x[0])
        if hw + hd + hl > 0: res["calc_home_rec"] = f"{hw}-{hd}-{hl}"
        if aw + ad + al > 0: res["calc_away_rec"] = f"{aw}-{ad}-{al}"
        last5 = completed[-5:]
        for dt_s, mg, og, opp_n, v_tag, eid in last5:
            if og == 0: res["clean_sheets"] += 1
            if mg > 0 and og > 0: res["btts"] += 1
            if mg >= og: res["unbeaten_5"] += 1
            res["recent_scores"].append(f"{mg}-{og} ({opp_n} {v_tag})")
            if eid: res["recent_event_ids"].append(eid)
        if last5 and last5[-1][0]:
            try:
                diff_d = (now_dt - datetime.datetime.fromisoformat(last5[-1][0].replace("Z", "+00:00"))).days
                if 1 <= diff_d <= 35:
                    res["fatigue_days"] = diff_d
            except Exception:
                pass

    try:
        tr = requests.get(f"{URL_API}{league_code}/teams/{team_id}?enable=injuries", headers=HEADERS, timeout=6)
        if tr.status_code == 200:
            inj_list = tr.json().get("team", {}).get("injuries", [])
            res["injuries_cnt"] = len(inj_list)
            for inj in inj_list[:4]:
                pn = inj.get("athlete", {}).get("shortName") or inj.get("athlete", {}).get("displayName", "")
                if pn: res["injury_names"].append(pn)
    except Exception:
        pass
    return res

@st.cache_data(ttl=900, show_spinner=False)
def fetch_official_bulletin():
    fixtures = []
    try:
        r = requests.get(URL_TOTO_1, headers=HEADERS, timeout=7)
        if r.status_code == 200:
            for ev in r.json().get("data", {}).get("events", []):
                hn, an = ev.get("hn", "").strip(), ev.get("an", "").strip()
                if hn and an:
                    fixtures.append((hn, an))
                if len(fixtures) == 15:
                    return fixtures, "Türkiye Spor Toto Resmi Bülteni (İddaa)"
    except Exception:
        pass

    open_sources = [
        ("Sporx Spor Toto Bülteni", _u([104,116,116,112,115,58,47,47,119,119,119,46,115,112,111,114,120,46,99,111,109,47,115,112,111,114,45,116,111,116,111])),
        ("Nesine Spor Toto Bülteni", _u([104,116,116,112,115,58,47,47,119,119,119,46,110,101,115,105,110,101,46,99,111,109,47,105,100,100,97,97,47,115,112,111,114,116,111,116,111])),
        ("Mackolik Spor Toto", _u([104,116,116,112,115,58,47,47,119,119,119,46,109,97,99,107,111,108,105,107,46,99,111,109,47,115,112,111,114,45,116,111,116,111])),
        ("NTVSpor Spor Toto", _u([104,116,116,112,115,58,47,47,119,119,119,46,110,116,118,115,112,111,114,46,110,101,116,47,115,112,111,114,45,116,111,116,111])),
    ]
    team_kw = ["spor", "united", "city", "real", "inter", "milan", "bayern", "arsenal", "chelsea", "liverpool", "barcelona", "madrid", "juventus", "napoli", "roma", "dortmund", "paris", "lyon", "monaco", "ajax", "porto", "benfica", "galatasaray", "fenerbahce", "besiktas", "trabzon", "kasimpasa", "goztepe", "samsun", "kocaeli", "eyup", "konya", "kayseri", "rize", "antalya", "alanya", "gaziantep", "basaksehir", "corum", "amed", "erzurum", "ankaragucu", "sakarya", "bolu", "bandirma", "manisa", "everton", "fulham", "newcastle", "sunderland", "tottenham", "brighton", "villa", "palace", "brentford", "bournemouth", "west ham", "wolves", "nottingham", "leeds"]
    for src_label, url in open_sources:
        try:
            r = requests.get(url, headers=HEADERS, timeout=9)
            if r.status_code != 200:
                continue
            json_pairs = re.findall(r'"(?:HomeTeamName|homeTeam|hn)"\s*:\s*"([^"]{3,30})"[^}]{1,120}"(?:AwayTeamName|awayTeam|an)"\s*:\s*"([^"]{3,30})"', r.text)
            if len(json_pairs) >= 15:
                return [(h.strip(), a.strip()) for h, a in json_pairs[:15]], src_label
            found = []
            for line in re.sub(r"<[^>]+>", "\n", r.text).splitlines():
                line = " ".join(line.split()).strip()
                m = re.match(r"^(?:\d{1,2}[\.\)\-\s]+)?([A-Za-zÇĞİÖŞÜçğıöşü0-9\.\&\s]{3,28})\s*[-–]\s*([A-Za-zÇĞİÖŞÜçğıöşü0-9\.\&\s]{3,28})$", line)
                if m and 7 <= len(line) <= 70:
                    h, a = m.group(1).strip(), m.group(2).strip()
                    if any(k in (h + " " + a).lower() for k in team_kw) and (h, a) not in found:
                        found.append((h, a))
                if len(found) == 15:
                    return found, src_label
        except Exception:
            continue

    for code, _ in ESPN_LEAGUES[:8]:
        try:
            r = requests.get(f"{URL_API}{code}/scoreboard", headers=HEADERS, timeout=8)
            if r.status_code != 200:
                continue
            for ev in r.json().get("events", []):
                comps = ev.get("competitions", [{}])[0].get("competitors", [])
                if len(comps) == 2:
                    h = next((c["team"]["displayName"] for c in comps if c.get("homeAway") == "home"), comps[0]["team"]["displayName"])
                    a = next((c["team"]["displayName"] for c in comps if c.get("homeAway") == "away"), comps[1]["team"]["displayName"])
                    fixtures.append((h, a))
                if len(fixtures) == 15:
                    break
        except Exception:
            continue
        if len(fixtures) == 15:
            break
    return fixtures[:15], "Süper Lig & Avrupa Haftalık Maç Akışı"
