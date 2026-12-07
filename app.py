import math
import re
import unicodedata
import requests
import pandas as pd
import streamlit as st

st.set_page_config(page_title="PusulaToto | Ultra Veri Analiz Motoru", page_icon="⚽", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0e1117; color: #f0f2f6; }
.match-card { background: #161b22; border: 1px solid #30363d; border-radius: 10px; padding: 14px 18px; margin-bottom: 10px; }
.badge-banko { background: #1f6feb; color: #fff; padding: 3px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.badge-cifte { background: #2ea043; color: #fff; padding: 3px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.badge-risk { background: #d29922; color: #000; padding: 3px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.stat-sub { color: #8b949e; font-size: 13px; margin-top: 6px; }
</style>
""", unsafe_allow_html=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36"}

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

def normalize_name(name):
    s = name.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")).lower().strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"\b(fk|sk|fc|cf|sc|ac|as|us|cd|ud|rc|rcd|afc|bsc|tsv|vfb|vfl|sv|1\.|jk|a\.s)\b", " ", s)
    s = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s&]", " ", s)).strip()
    return TEAM_ALIASES.get(s, s)
def parse_split_record(rec_str):
    m = re.match(r"(\d+)-(\d+)-(\d+)", str(rec_str or "").strip())
    if not m:
        return None
    w, d, l = int(m.group(1)), int(m.group(2)), int(m.group(3))
    gp = max(1, w + d + l)
    return {"gp": gp, "w": w, "d": d, "l": l, "ppg": round((w * 3 + d) / gp, 2)}

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_all_standings():
    db = {}
    host_web = bytes([104,116,116,112,115,58,47,47,115,105,116,101,46,119,101,98,46,97,112,105,46,101,115,112,110,46,99,111,109,47,97,112,105,115,47,118,50,47,115,112,111,114,116,115,47,115,111,99,99,101,114,47]).decode()
    for code, league_name in ESPN_LEAGUES:
        try:
            r = requests.get(f"{host_web}{code}/standings", headers=HEADERS, timeout=10)
            if r.status_code != 200:
                continue
            data = r.json()
            for grp in (data.get("children") or [data]):
                for idx, entry in enumerate(grp.get("standings", {}).get("entries", []), start=1):
                    team = entry.get("team", {})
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
                    home_rec = parse_split_record(disp_map.get("Home") or disp_map.get("home"))
                    away_rec = parse_split_record(disp_map.get("Away") or disp_map.get("away"))
                    info = {
                        "name": raw_name, "league": league_name, "rank": int(st_map.get("rank", idx)),
                        "gp": gp, "pts": pts, "ppg": round(pts / gp, 2),
                        "gf_pg": round(gf / gp, 2), "ga_pg": round(ga / gp, 2),
                        "form": disp_map.get("form", ""),
                        "home_ppg": home_rec["ppg"] if home_rec else round(min(3.0, (pts / gp) * 1.15), 2),
                        "away_ppg": away_rec["ppg"] if away_rec else round(max(0.0, (pts / gp) * 0.85), 2),
                        "home_rec": disp_map.get("Home") or disp_map.get("home") or "-",
                        "away_rec": disp_map.get("Away") or disp_map.get("away") or "-",
                    }
                    for cand in {normalize_name(raw_name), normalize_name(short_name)}:
                        if cand:
                            db[cand] = info
        except Exception:
            continue
    return db

def match_team(team_name, db):
    norm = normalize_name(team_name)
    if norm in db:
        return db[norm]
    for k, v in db.items():
        if norm and len(norm) >= 4 and (norm in k or k in norm):
            return v
    return None

@st.cache_data(ttl=900, show_spinner=False)
def fetch_sportoto_bulletin():
    auto_fixtures = []
    # 1. Türkiye Spor Toto resmi 15 maçlık bülten uçları
    tr_endpoints = [
        bytes([104,116,116,112,115,58,47,47,115,112,111,114,116,115,98,111,111,107,118,50,46,105,100,100,97,97,46,99,111,109,47,115,112,111,114,116,115,98,111,111,107,47,115,99,104,101,100,117,108,101,63,115,116,61,52]).decode(),
        bytes([104,116,116,112,115,58,47,47,119,119,119,46,110,101,115,105,110,101,46,99,111,109,47,105,100,100,97,97,47,115,112,111,114,116,111,116,111]).decode(),
    ]
    for idx, url in enumerate(tr_endpoints):
        try:
            r = requests.get(url, headers=HEADERS, timeout=8)
            if r.status_code != 200:
                continue
            if idx == 0:
                for ev in r.json().get("data", {}).get("events", []):
                    hn, an = ev.get("hn", "").strip(), ev.get("an", "").strip()
                    if hn and an:
                        auto_fixtures.append((hn, an))
                    if len(auto_fixtures) == 15:
                        return auto_fixtures, "Türkiye Spor Toto Resmi Programı"
            else:
                pairs = re.findall(r'"HomeTeamName"\s*:\s*"([^"]+)"[^}]*"AwayTeamName"\s*:\s*"([^"]+)"', r.text)
                for hn, an in pairs[:15]:
                    auto_fixtures.append((hn.strip(), an.strip()))
                if len(auto_fixtures) == 15:
                    return auto_fixtures, "Nesine Spor Toto Resmi Bülteni"
        except Exception:
            continue

    # 2. Yedek: Süper Lig + 5 Büyük Avrupa Ligi haftalık fikstürü
    host_api = bytes([104,116,116,112,115,58,47,47,115,105,116,101,46,97,112,105,46,101,115,112,110,46,99,111,109,47,97,112,105,115,47,115,105,116,101,47,118,50,47,115,112,111,114,116,115,47,115,111,99,99,101,114,47]).decode()
    for code, _ in ESPN_LEAGUES[:8]:
        try:
            r = requests.get(f"{host_api}{code}/scoreboard", headers=HEADERS, timeout=8)
            if r.status_code != 200:
                continue
            for ev in r.json().get("events", []):
                comps = ev.get("competitions", [{}])[0].get("competitors", [])
                if len(comps) == 2:
                    h = next((c["team"]["displayName"] for c in comps if c.get("homeAway") == "home"), comps[0]["team"]["displayName"])
                    a = next((c["team"]["displayName"] for c in comps if c.get("homeAway") == "away"), comps[1]["team"]["displayName"])
                    auto_fixtures.append((h, a))
                if len(auto_fixtures) == 15:
                    break
        except Exception:
            continue
        if len(auto_fixtures) == 15:
            break
    return auto_fixtures[:15], "Süper Lig & Avrupa Haftalık Bülten Akışı"

def form_score(form_str):
    if not form_str:
        return 0.5
    pts, cnt = 0, 0
    for ch in form_str[-5:].upper():
        if ch == "W":
            pts += 3; cnt += 1
        elif ch in ("D", "T"):
            pts += 1; cnt += 1
        elif ch == "L":
            cnt += 1
    return (pts / (cnt * 3)) if cnt > 0 else 0.5
def poisson_probs(lam_h, lam_a):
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

def analyze_match(home_name, away_name, db):
    h_st, a_st = match_team(home_name, db), match_team(away_name, db)
    if h_st and a_st:
        hf, af = form_score(h_st["form"]), form_score(a_st["form"])
        # Poisson Beklenen Gol (xG) + İç/Dış Saha Ayrı Puan Gücü
        lam_h = max(0.35, min(3.4, ((h_st["gf_pg"] + a_st["ga_pg"]) / 2.0) * (0.85 + 0.30 * hf) * (0.95 + 0.10 * (h_st["home_ppg"] / 3.0))))
        lam_a = max(0.25, min(3.0, ((a_st["gf_pg"] + h_st["ga_pg"]) / 2.0) * (0.85 + 0.30 * af) * (0.90 + 0.10 * (a_st["away_ppg"] / 3.0))))
        p1, p0, p2, top_score = poisson_probs(lam_h, lam_a)
        reasons = [
            f"{h_st['league']} ({h_st['rank']}. vs {a_st['rank']}.)",
            f"İç/Dış Puan Ort: {h_st['home_ppg']} (Ev: {h_st['home_rec']}) vs {a_st['away_ppg']} (Dep: {a_st['away_rec']})",
            f"Beklenen Gol (xG): {lam_h:.2f} - {lam_a:.2f} (En Olası Skor: {top_score})",
            f"Son 5 Form: {h_st['form'] or '-'} vs {a_st['form'] or '-'}"
        ]
        detail = {
            "Ev Lig/Sıra": f"{h_st['league']} #{h_st['rank']}", "Dep Lig/Sıra": f"{a_st['league']} #{a_st['rank']}",
            "Ev İç Saha": f"{h_st['home_rec']} ({h_st['home_ppg']} puan/maç)", "Dep Dış Saha": f"{a_st['away_rec']} ({a_st['away_ppg']} puan/maç)",
            "Gol Atma/Yeme": f"{h_st['gf_pg']}/{h_st['ga_pg']} vs {a_st['gf_pg']}/{a_st['ga_pg']}", "xG Beklentisi": f"{lam_h:.2f} - {lam_a:.2f}"
        }
    else:
        p1, p0, p2, top_score = 42, 28, 30, "1-1"
        reasons = ["Takım canlı tabloda bulunamadı — dengeli iç saha dağılımı uygulandı."]
        detail = {"Durum": "Canlı lig eşleşmesi bulunamadı"}

    probs = sorted([("1", p1), ("0", p0), ("2", p2)], key=lambda x: x[1], reverse=True)
    t1_k, t1_v = probs[0]
    t2_k, t2_v = probs[1]
    if t1_v >= 55:
        pick, tag, badge = t1_k, "BANKO", "badge-banko"
    elif t1_v + t2_v >= 76:
        pick = "-".join(sorted([t1_k, t2_k], key=lambda x: ["1", "0", "2"].index(x)))
        tag, badge = "ÇİFTE ŞANS", "badge-cifte"
    else:
        pick, tag, badge = "1-0-2", "RİSKLİ / KAPALI", "badge-risk"
    return {"home": home_name, "away": away_name, "p1": p1, "p0": p0, "p2": p2, "pick": pick, "tag": tag, "badge": badge, "reasons": reasons, "detail": detail, "conf": t1_v - t2_v}

def optimize_coupon(results, max_columns):
    choices = [[r["pick"].split("-")[0]] for r in results]
    ranked = sorted(range(len(results)), key=lambda i: results[i]["conf"])
    def calc(ch):
        t = 1
        for c in ch:
            t *= len(c)
        return t
    for idx in ranked:
        r = results[idx]
        ord_k = [x[0] for x in sorted([("1", r["p1"]), ("0", r["p0"]), ("2", r["p2"])], key=lambda x: x[1], reverse=True)]
        if len(choices[idx]) == 1:
            test = [list(c) for c in choices]
            test[idx] = sorted([ord_k[0], ord_k[1]], key=lambda x: ["1", "0", "2"].index(x))
            if calc(test) <= max_columns:
                choices = test
    for idx in ranked:
        if len(choices[idx]) == 2:
            test = [list(c) for c in choices]
            test[idx] = ["1", "0", "2"]
            if calc(test) <= max_columns:
                choices = test
    return ["-".join(c) for c in choices]

st.title("⚽ PusulaToto | Ultra İstatistik & Poisson Analiz Motoru")
st.caption("İç/Dış saha ayrı puan gücü, Poisson gol beklentisi (xG) ve canlı form verileriyle şeffaf 15 maç analizi.")

with st.sidebar:
    st.header("⚙️ Kupon & Bütçe Ayarları")
    max_cols = st.select_slider("Maksimum Kolon Limiti", options=[1, 2, 4, 8, 16, 32, 64, 128, 256, 512], value=32)
    kolon_birim = st.number_input("Kolon Birim Fiyatı (TL)", min_value=1.0, value=10.0, step=1.0)
    if st.button("🔄 Canlı Verileri Yenile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

with st.spinner("Canlı lig tabloları, iç/dış saha serileri ve haftalık bülten çekiliyor..."):
    standings_db = fetch_all_standings()
    auto_matches, source_name = fetch_sportoto_bulletin()

st.info(f"📡 Canlı Veri Havuzu: **{len(standings_db)}** takımın iç/dış saha istatistiği aktif | Bülten Kaynağı: **{source_name}**")

with st.expander("📝 Haftalık 15 Maç Listesini Gör / İstersen Elle Düzenle", expanded=False):
    default_txt = "\n".join([f"{h} - {a}" for h, a in auto_matches]) if auto_matches else ""
    custom_txt = st.text_area("Her satıra 'Ev Sahibi - Deplasman' formatında yazın:", value=default_txt, height=250)

parsed = [(p[0].strip(), p[1].strip()) for line in custom_txt.splitlines() if "-" in line for p in [line.split("-", 1)] if p[0].strip() and p[1].strip()]
if not parsed:
    st.warning("Analiz edilecek maç bulunamadı.")
    st.stop()

results = [analyze_match(h, a, standings_db) for h, a in parsed[:15]]
b_picks = optimize_coupon(results, max_cols)
total_cols = 1
for bp in b_picks:
    total_cols *= len(bp.split("-"))

c1, c2, c3 = st.columns(3)
c1.metric("Analiz Edilen Maç", f"{len(results)} Maç")
c2.metric("Oluşturulan Kolon", f"{total_cols} Kolon")
c3.metric("Tahmini Tutar", f"{total_cols * kolon_birim:,.2f} TL")

rows = []
for i, (res, bp) in enumerate(zip(results, b_picks), start=1):
    st.markdown(f"""
    <div class="match-card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <span style="font-size:16px; font-weight:700;">{i}. {res['home']} - {res['away']}</span>
        <div><span class="{res['badge']}">{res['tag']} ({res['pick']})</span> &nbsp; <span style="background:#21262d; border:1px solid #484f58; padding:3px 10px; border-radius:6px; font-size:12px;">Kupon: <b>{bp}</b></span></div>
      </div>
      <div style="margin-top:8px; font-size:14px;"><b>1:</b> %{res['p1']} &nbsp;|&nbsp; <b>0:</b> %{res['p0']} &nbsp;|&nbsp; <b>2:</b> %{res['p2']}</div>
      <div class="stat-sub">📌 {' • '.join(res['reasons'])}</div>
    </div>""", unsafe_allow_html=True)
    with st.expander(f"🔍 {i}. Maç Derin İstatistik Karnesi ({res['home']} - {res['away']})"):
        st.json(res["detail"])
    rows.append({"No": i, "Maç": f"{res['home']} - {res['away']}", "1 (%)": res["p1"], "0 (%)": res["p0"], "2 (%)": res["p2"], "Durum": res["tag"], "Kupon": bp})

st.subheader("🧾 Özet Kupon Tablosu")
st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
