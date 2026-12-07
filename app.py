import re
import unicodedata
import requests
import pandas as pd
import streamlit as st

st.set_page_config(page_title="PusulaToto | Gerçek Veri Analizi", page_icon="⚽", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0e1117; color: #f0f2f6; }
.match-card { background: #161b22; border: 1px solid #30363d; border-radius: 10px; padding: 14px 18px; margin-bottom: 12px; }
.badge-banko { background: #1f6feb; color: #fff; padding: 3px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.badge-cifte { background: #2ea043; color: #fff; padding: 3px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.badge-risk { background: #d29922; color: #000; padding: 3px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.stat-sub { color: #8b949e; font-size: 13px; margin-top: 6px; }
</style>
""", unsafe_allow_html=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36"}

ESPN_LEAGUES = [
    ("tur.1", "Trendyol Süper Lig"), ("eng.1", "Premier Lig"), ("esp.1", "La Liga"),
    ("ita.1", "Serie A"), ("ger.1", "Bundesliga"), ("fra.1", "Ligue 1"),
    ("ned.1", "Eredivisie"), ("por.1", "Liga Portugal"), ("bel.1", "Pro League"),
    ("uefa.champions", "Şampiyonlar Ligi"), ("uefa.europa", "Avrupa Ligi")
]

TEAM_ALIASES = {
    "galatasaray": "galatasaray", "fenerbahce": "fenerbahce", "besiktas": "besiktas",
    "trabzonspor": "trabzonspor", "basaksehir": "istanbul basaksehir", "rams basaksehir": "istanbul basaksehir",
    "kasimpasa": "kasimpasa", "sivasspor": "sivasspor", "alanyaspor": "alanyaspor",
    "antalyaspor": "antalyaspor", "konyaspor": "konyaspor", "kayserispor": "kayserispor",
    "rizespor": "caykur rizespor", "gaziantep": "gaziantep fk", "hatayspor": "hatayspor",
    "adana demirspor": "adana demirspor", "samsunspor": "samsunspor", "goztepe": "goztepe",
    "eyupspor": "eyupspor", "bodrum": "bodrum fk", "kocaelispor": "kocaelispor",
    "genclerbirligi": "genclerbirligi", "karagumruk": "fatih karagumruk",
    "man city": "manchester city", "man utd": "manchester united", "newcastle": "newcastle united",
    "nottingham": "nottingham forest", "west ham": "west ham united", "wolves": "wolverhampton wanderers",
    "tottenham": "tottenham hotspur", "brighton": "brighton & hove albion",
    "ath bilbao": "athletic club", "atl madrid": "atletico madrid", "atletico": "atletico madrid",
    "betis": "real betis", "inter": "internazionale", "milan": "ac milan", "roma": "as roma",
    "bayern": "bayern munich", "bayern munih": "bayern munich", "dortmund": "borussia dortmund",
    "leverkusen": "bayer leverkusen", "leipzig": "rb leipzig", "frankfurt": "eintracht frankfurt",
    "stuttgart": "vfb stuttgart", "psg": "paris saint-germain", "marsilya": "marseille",
    "lyon": "olympique lyonnais", "monaco": "as monaco"
}

def normalize_name(name):
    s = name.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")).lower().strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"\b(fk|sk|fc|cf|sc|ac|as|us|cd|ud|rc|rcd|afc|bsc|tsv|vfb|vfl|sv|1\.|jk)\b", " ", s)
    s = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s&]", " ", s)).strip()
    return TEAM_ALIASES.get(s, s)
def analyze_match(home_name, away_name, db):
    h_st, a_st = match_team(home_name, db), match_team(away_name, db)
    if h_st and a_st:
        h_str = (h_st["ppg"] / 3.0) * 0.45 + form_score(h_st["form"]) * 0.25 + max(0.0, min(1.0, (h_st["gf_pg"] - h_st["ga_pg"] + 2.0) / 4.0)) * 0.20 + 0.10
        a_str = (a_st["ppg"] / 3.0) * 0.45 + form_score(a_st["form"]) * 0.25 + max(0.0, min(1.0, (a_st["gf_pg"] - a_st["ga_pg"] + 2.0) / 4.0)) * 0.20
        diff = h_str - a_str
        draw_base = max(0.18, 0.31 - abs(diff) * 0.35)
        h_share = 1.0 / (1.0 + pow(2.71828, -4.2 * diff))
        p1 = round((1.0 - draw_base) * h_share * 100)
        p0 = round(draw_base * 100)
        p2 = max(1, 100 - p1 - p0)
        reasons = [
            f"{h_st['league']} ({h_st['rank']}. sıra vs {a_st['rank']}. sıra)",
            f"Maç Başı Puan: {h_st['ppg']} - {a_st['ppg']}",
            f"Gol Ort: {h_st['gf_pg']}/{h_st['ga_pg']} vs {a_st['gf_pg']}/{a_st['ga_pg']}"
        ]
        if h_st["form"] or a_st["form"]:
            reasons.append(f"Son Form: {h_st['form'] or '-'} vs {a_st['form'] or '-'}")
    else:
        p1, p0, p2 = 42, 28, 30
        reasons = ["Canlı puan tablosunda eşleşme sınırlı — iç saha dengesi baz alındı."]

    probs = sorted([("1", p1), ("0", p0), ("2", p2)], key=lambda x: x[1], reverse=True)
    t1_k, t1_v = probs[0]
    t2_k, t2_v = probs[1]
    if t1_v >= 56:
        pick, tag, badge = t1_k, "BANKO", "badge-banko"
    elif t1_v + t2_v >= 76:
        pick = "-".join(sorted([t1_k, t2_k], key=lambda x: ["1", "0", "2"].index(x)))
        tag, badge = "ÇİFTE ŞANS", "badge-cifte"
    else:
        pick, tag, badge = "1-0-2", "RİSKLİ / KAPALI", "badge-risk"
    return {"home": home_name, "away": away_name, "p1": p1, "p0": p0, "p2": p2, "pick": pick, "tag": tag, "badge": badge, "reasons": reasons, "conf": t1_v - t2_v}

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

st.title("⚽ PusulaToto | Gerçek Veri Tabanlı 15 Maç Analizi")
st.caption("Canlı lig puan durumu, form grafiği ve gol ortalamalarıyla otomatik 15 maçlık analiz sistemi.")

with st.sidebar:
    st.header("⚙️ Kupon & Bütçe Ayarları")
    max_cols = st.select_slider("Maksimum Kolon Limiti", options=[1, 2, 4, 8, 16, 32, 64, 128, 256, 512], value=32)
    kolon_birim = st.number_input("Kolon Birim Fiyatı (TL)", min_value=1.0, value=10.0, step=1.0)
    if st.button("🔄 Verileri Yenile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

with st.spinner("Canlı lig verileri ve haftalık bülten çekiliyor..."):
    standings_db = fetch_all_standings()
    auto_matches, source_name = fetch_sportoto_bulletin()

st.info(f"📡 Aktif Veri Havuzu: **{len(standings_db)}** takımın canlı lig istatistiği | Kaynak: **{source_name}**")

with st.expander("📝 Haftalık 15 Maç Listesini Gör / Elle Düzenle", expanded=False):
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
    rows.append({"No": i, "Maç": f"{res['home']} - {res['away']}", "1 (%)": res["p1"], "0 (%)": res["p0"], "2 (%)": res["p2"], "Durum": res["tag"], "Kupon": bp})

st.subheader("🧾 Özet Kupon Tablosu")
st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
def analyze_match(home_name, away_name, db):
    h_st, a_st = match_team(home_name, db), match_team(away_name, db)
    if h_st and a_st:
        h_str = (h_st["ppg"] / 3.0) * 0.45 + form_score(h_st["form"]) * 0.25 + max(0.0, min(1.0, (h_st["gf_pg"] - h_st["ga_pg"] + 2.0) / 4.0)) * 0.20 + 0.10
        a_str = (a_st["ppg"] / 3.0) * 0.45 + form_score(a_st["form"]) * 0.25 + max(0.0, min(1.0, (a_st["gf_pg"] - a_st["ga_pg"] + 2.0) / 4.0)) * 0.20
        diff = h_str - a_str
        draw_base = max(0.18, 0.31 - abs(diff) * 0.35)
        h_share = 1.0 / (1.0 + pow(2.71828, -4.2 * diff))
        p1 = round((1.0 - draw_base) * h_share * 100)
        p0 = round(draw_base * 100)
        p2 = max(1, 100 - p1 - p0)
        reasons = [
            f"{h_st['league']} ({h_st['rank']}. sıra vs {a_st['rank']}. sıra)",
            f"Maç Başı Puan: {h_st['ppg']} - {a_st['ppg']}",
            f"Gol Ort: {h_st['gf_pg']}/{h_st['ga_pg']} vs {a_st['gf_pg']}/{a_st['ga_pg']}"
        ]
        if h_st["form"] or a_st["form"]:
            reasons.append(f"Son Form: {h_st['form'] or '-'} vs {a_st['form'] or '-'}")
    else:
        p1, p0, p2 = 42, 28, 30
        reasons = ["Canlı puan tablosunda eşleşme sınırlı — iç saha dengesi baz alındı."]

    probs = sorted([("1", p1), ("0", p0), ("2", p2)], key=lambda x: x[1], reverse=True)
    t1_k, t1_v = probs[0]
    t2_k, t2_v = probs[1]
    if t1_v >= 56:
        pick, tag, badge = t1_k, "BANKO", "badge-banko"
    elif t1_v + t2_v >= 76:
        pick = "-".join(sorted([t1_k, t2_k], key=lambda x: ["1", "0", "2"].index(x)))
        tag, badge = "ÇİFTE ŞANS", "badge-cifte"
    else:
        pick, tag, badge = "1-0-2", "RİSKLİ / KAPALI", "badge-risk"
    return {"home": home_name, "away": away_name, "p1": p1, "p0": p0, "p2": p2, "pick": pick, "tag": tag, "badge": badge, "reasons": reasons, "conf": t1_v - t2_v}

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

st.title("⚽ PusulaToto | Gerçek Veri Tabanlı 15 Maç Analizi")
st.caption("Canlı lig puan durumu, form grafiği ve gol ortalamalarıyla otomatik 15 maçlık analiz sistemi.")

with st.sidebar:
    st.header("⚙️ Kupon & Bütçe Ayarları")
    max_cols = st.select_slider("Maksimum Kolon Limiti", options=[1, 2, 4, 8, 16, 32, 64, 128, 256, 512], value=32)
    kolon_birim = st.number_input("Kolon Birim Fiyatı (TL)", min_value=1.0, value=10.0, step=1.0)
    if st.button("🔄 Verileri Yenile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

with st.spinner("Canlı lig verileri ve haftalık bülten çekiliyor..."):
    standings_db = fetch_all_standings()
    auto_matches, source_name = fetch_sportoto_bulletin()

st.info(f"📡 Aktif Veri Havuzu: **{len(standings_db)}** takımın canlı lig istatistiği | Kaynak: **{source_name}**")

with st.expander("📝 Haftalık 15 Maç Listesini Gör / Elle Düzenle", expanded=False):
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
    rows.append({"No": i, "Maç": f"{res['home']} - {res['away']}", "1 (%)": res["p1"], "0 (%)": res["p0"], "2 (%)": res["p2"], "Durum": res["tag"], "Kupon": bp})

st.subheader("🧾 Özet Kupon Tablosu")
st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
