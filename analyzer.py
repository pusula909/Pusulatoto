def full_match_analysis(home_name, away_name, db, odds_map):
    h_st, a_st = match_team(home_name, db), match_team(away_name, db)
    if h_st and a_st:
        h_deep = fetch_team_deep_metrics(h_st["id"], h_st["code"])
        a_deep = fetch_team_deep_metrics(a_st["id"], a_st["code"])
        hf = _calc_real_form(h_st["form"], h_deep["recent_scores"])
        af = _calc_real_form(a_st["form"], a_deep["recent_scores"])

        h_rec_str = h_st["home_rec"] if h_st["home_rec"] != "-" else (h_deep.get("calc_home_rec") or "-")
        a_rec_str = a_st["away_rec"] if a_st["away_rec"] != "-" else (a_deep.get("calc_away_rec") or "-")
        h_home_ppg = _rec_to_ppg(h_rec_str, h_st["home_ppg"])
        a_away_ppg = _rec_to_ppg(a_rec_str, a_st["away_ppg"])

        h_pen, a_pen, alerts = 0.0, 0.0, []
        if h_deep["fatigue_days"] is not None and h_deep["fatigue_days"] <= 3:
            h_pen += 0.08
            alerts.append(f"⚠️ {home_name} son {h_deep['fatigue_days']} gün içinde maç oynadı (Yorgunluk)")
        if a_deep["fatigue_days"] is not None and a_deep["fatigue_days"] <= 3:
            a_pen += 0.08
            alerts.append(f"⚠️ {away_name} son {a_deep['fatigue_days']} gün içinde maç oynadı (Yorgunluk)")
        if h_deep["injuries_cnt"] >= 2:
            h_pen += min(0.12, h_deep["injuries_cnt"] * 0.025)
            alerts.append(f"🏥 {home_name} kadrosunda {h_deep['injuries_cnt']} eksik/sakat")
        if a_deep["injuries_cnt"] >= 2:
            a_pen += min(0.12, a_deep["injuries_cnt"] * 0.025)
            alerts.append(f"🏥 {away_name} kadrosunda {a_deep['injuries_cnt']} eksik/sakat")

        h_att = min(100, max(20, round((h_st["gf_pg"] / 2.6) * 80 + hf * 20)))
        a_att = min(100, max(20, round((a_st["gf_pg"] / 2.6) * 80 + af * 20)))
        h_def = min(100, max(20, round(max(0, (2.2 - h_st["ga_pg"]) / 2.2) * 75 + (h_deep["clean_sheets"] / 5.0) * 25)))
        a_def = min(100, max(20, round(max(0, (2.2 - a_st["ga_pg"]) / 2.2) * 75 + (a_deep["clean_sheets"] / 5.0) * 25)))
        h_venue = min(100, max(20, round((h_home_ppg / 3.0) * 100)))
        a_venue = min(100, max(20, round((a_away_ppg / 3.0) * 100)))

        lam_h = max(0.35, min(3.4, ((h_st["gf_pg"] + a_st["ga_pg"]) / 2.0) * (0.86 + 0.28 * hf) * (0.94 + 0.12 * (h_home_ppg / 3.0)) * (1.0 - h_pen)))
        lam_a = max(0.25, min(3.0, ((a_st["gf_pg"] + h_st["ga_pg"]) / 2.0) * (0.86 + 0.28 * af) * (0.88 + 0.14 * (a_away_ppg / 3.0)) * (1.0 - a_pen)))
        p1, p0, p2, top_score = _poisson_probs(lam_h, lam_a)

        mkt = match_odds(home_name, away_name, h_st, a_st, odds_map)
        mkt_note = "Piyasa oranı bu karşılaşma için henüz açılmamış"
        dec_odds_str = "-"
        value_flag = None
        if mkt:
            mh, dh = _ml_to_prob_and_dec(mkt.get("h_ml"))
            md, dd = _ml_to_prob_and_dec(mkt.get("d_ml"))
            ma, da = _ml_to_prob_and_dec(mkt.get("a_ml"))
            if mh and md and ma:
                s_m = mh + md + ma
                mp1, mp0, mp2 = round((mh / s_m) * 100), round((md / s_m) * 100), round((ma / s_m) * 100)
                dec_odds_str = f"1: {dh} | 0: {dd} | 2: {da}"
                mkt_note = f"{mkt.get('provider')} Oranları ({dec_odds_str}) → Örtük Olasılık: 1:%{mp1} | 0:%{mp0} | 2:%{mp2}"
                if p1 - mp1 >= 7:
                    value_flag = f"💎 VALUE (1): Modelimiz ev sahibini piyasadan +%{p1 - mp1} daha avantajlı görüyor (Oran: {dh})"
                elif p2 - mp2 >= 7:
                    value_flag = f"💎 VALUE (2): Modelimiz deplasmanı piyasadan +%{p2 - mp2} daha avantajlı görüyor (Oran: {da})"
                elif p0 - mp0 >= 7:
                    value_flag = f"💎 VALUE (0): Beraberlik ihtimali piyasa beklentisinin +%{p0 - mp0} üzerinde (Oran: {dd})"
                elif mp1 - p1 >= 9:
                    value_flag = f"🪤 TUZAK FAVORİ (1): Piyasa ev sahibini +%{mp1 - p1} aşırı şişirmiş (Oran: {dh})"
                elif mp2 - p2 >= 9:
                    value_flag = f"🪤 TUZAK FAVORİ (2): Piyasa deplasmanı +%{mp2 - p2} aşırı şişirmiş (Oran: {da})"

        reasons = [
            f"{h_st['league']} (#{h_st['rank']} vs #{a_st['rank']})",
            f"İç/Dış Puan: {h_home_ppg} ({h_rec_str}) vs {a_away_ppg} ({a_rec_str})",
            f"xG Beklentisi: {lam_h:.2f} - {lam_a:.2f} (Olası Skor: {top_score})",
            f"Son 5 Clean Sheet: {h_deep['clean_sheets']}/5 vs {a_deep['clean_sheets']}/5"
        ]
        if dec_odds_str != "-":
            reasons.append(f"Piyasa Oran: {dec_odds_str}")
        if value_flag:
            alerts.insert(0, value_flag)

        h_inj_txt = f"{h_deep['injuries_cnt']} eksik" + (f": {', '.join(h_deep['injury_names'])}" if h_deep.get("injury_names") else "")
        a_inj_txt = f"{a_deep['injuries_cnt']} eksik" + (f": {', '.join(a_deep['injury_names'])}" if a_deep.get("injury_names") else "")
        evidence = {
            "Lig & Sıralama": f"{h_st['league']} ({h_st['rank']}. sıra vs {a_st['rank']}. sıra)",
            "İç Saha vs Dış Saha Serisi": f"Ev: {h_rec_str} ({h_home_ppg} puan/maç) | Dep: {a_rec_str} ({a_away_ppg} puan/maç)",
            "Son 5 Maç Skorları (Ev)": ", ".join(h_deep["recent_scores"]) or "-",
            "Son 5 Maç Skorları (Dep)": ", ".join(a_deep["recent_scores"]) or "-",
            "Son 5 Maç Gol Yememe / KG": f"Ev CS:{h_deep['clean_sheets']}/5 KG:{h_deep['btts']}/5 | Dep CS:{a_deep['clean_sheets']}/5 KG:{a_deep['btts']}/5",
            "Maç Başı Şut / İsabetli Şut": f"Ev: {h_deep['shots_pg'] or '-'} / {h_deep['sot_pg'] or '-'} | Dep: {a_deep['shots_pg'] or '-'} / {a_deep['sot_pg'] or '-'}",
            "Dinlenme Süresi & Sakatlık": f"Ev: {h_deep['fatigue_days'] if h_deep['fatigue_days'] is not None else 'Normal'} gün dinlendi ({h_inj_txt}) | Dep: {a_deep['fatigue_days'] if a_deep['fatigue_days'] is not None else 'Normal'} gün dinlendi ({a_inj_txt})",
            "Canlı Piyasa Oran Analizi": mkt_note,
        }
        scores = {"h_att": h_att, "a_att": a_att, "h_def": h_def, "a_def": a_def, "h_form": round(hf * 100), "a_form": round(af * 100), "h_venue": h_venue, "a_venue": a_venue}
    else:
        p1, p0, p2, top_score = 42, 28, 30, "1-1"
        reasons = ["Takım canlı veri havuzunda bulunamadı — dengeli iç saha dağılımı uygulandı."]
        alerts = []
        evidence = {"Durum": "Canlı lig eşleşmesi bulunamadı"}
        scores = {"h_att": 50, "a_att": 50, "h_def": 50, "a_def": 50, "h_form": 50, "a_form": 50, "h_venue": 55, "a_venue": 45}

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

    return {
        "home": home_name, "away": away_name, "p1": p1, "p0": p0, "p2": p2,
        "pick": pick, "tag": tag, "badge": badge, "reasons": reasons,
        "alerts": alerts, "evidence": evidence, "scores": scores, "conf": t1_v - t2_v
    }

def build_strategy_coupon(results, max_columns, strategy="Dengeli Analiz"):
    choices = [[r["pick"].split("-")[0]] for r in results]
    if strategy == "Sürpriz Avcısı (Yüksek İkramiye)":
        ranked = sorted(range(len(results)), key=lambda i: (0 if results[i]["alerts"] else 1, results[i]["conf"]))
    elif strategy == "Banko Ağırlıklı (Düşük Risk)":
        ranked = sorted(range(len(results)), key=lambda i: results[i]["conf"])
    else:
        ranked = sorted(range(len(results)), key=lambda i: results[i]["conf"] - (6 if results[i]["alerts"] else 0))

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
import re
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from data_engine import fetch_master_database, fetch_official_bulletin
from analyzer import full_match_analysis, build_strategy_coupon

st.set_page_config(page_title="PusulaToto VIP | Ultra Veri Analiz Terminali", page_icon="👑", layout="wide")

st.markdown("""
<style>
@import url('https://googleapis.com');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
.stApp { background: radial-gradient(circle at top right, #141926 0%, #090B10 55%); color: #F8FAFC !important; }
h1, h2, h3, p, span, label, div { color: #F8FAFC; }
[data-testid="stSidebar"] { background-color: #0D1017 !important; border-right: 1px solid rgba(212, 175, 55, 0.25); }
[data-testid="stMetric"] {
    background: linear-gradient(145deg, #131824, #0E121B);
    border: 1px solid rgba(212, 175, 55, 0.35);
    border-radius: 14px;
    padding: 14px 18px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
}
[data-testid="stMetricValue"] { color: #F3D06B !important; font-size: 30px !important; font-weight: 800 !important; }
[data-testid="stMetricLabel"] { color: #CBD5E1 !important; font-size: 13px !important; font-weight: 600 !important; text-transform: uppercase; letter-spacing: 0.5px; }
.vip-header {
    background: linear-gradient(90deg, rgba(212,175,55,0.16) 0%, rgba(17,21,32,0.9) 100%);
    border: 1px solid rgba(212, 175, 55, 0.4);
    border-radius: 16px;
    padding: 20px 24px;
    margin-bottom: 18px;
}
.match-card {
    background: linear-gradient(145deg, #121722 0%, #0D1119 100%);
    border: 1px solid rgba(212, 175, 55, 0.24);
    border-left: 4px solid #D4AF37;
    border-radius: 14px;
    padding: 18px 22px;
    margin-bottom: 10px;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
}
.match-title { font-size: 18px; font-weight: 800; color: #FFFFFF !important; letter-spacing: 0.2px; }
.prob-line { margin-top: 10px; font-size: 14.5px; color: #E2E8F0 !important; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.prob-box { background: #1A2130; border: 1px solid rgba(212, 175, 55, 0.35); padding: 4px 11px; border-radius: 8px; font-weight: 700; color: #F8FAFC !important; }
.badge-banko { background: linear-gradient(135deg, #D4AF37, #AA821C); color: #090B10 !important; padding: 5px 13px; border-radius: 8px; font-weight: 800; font-size: 12px; letter-spacing: 0.4px; }
.badge-cifte { background: linear-gradient(135deg, #10B981, #059669); color: #FFFFFF !important; padding: 5px 13px; border-radius: 8px; font-weight: 800; font-size: 12px; }
.badge-risk { background: rgba(245, 158, 11, 0.18); border: 1px solid #F59E0B; color: #FCD34D !important; padding: 5px 13px; border-radius: 8px; font-weight: 800; font-size: 12px; }
.coupon-pill { background: #181E2C; border: 1px solid #D4AF37; color: #F3D06B !important; padding: 5px 13px; border-radius: 8px; font-size: 13px; font-weight: 700; }
.alert-pill { background: rgba(212, 175, 55, 0.12); border: 1px solid rgba(212, 175, 55, 0.5); color: #FDE68A !important; padding: 5px 11px; border-radius: 8px; font-size: 12px; font-weight: 600; display: inline-block; margin: 8px 6px 0 0; }
.stat-sub { color: #94A3B8 !important; font-size: 13.5px; margin-top: 9px; }
.ev-table { width: 100%; border-collapse: collapse; margin-top: 6px; font-size: 13.5px; border-radius: 10px; overflow: hidden; }
.ev-table td { border: 1px solid #232B3E; padding: 9px 14px; color: #F8FAFC !important; background: #0C0F17; }
.ev-table td:first-child { font-weight: 700; color: #F3D06B !important; width: 32%; background: #141926; }
</style>
""", unsafe_allow_html=True)

def smart_parse_bulletin(raw_text):
    """Nesine, Bilyoner veya herhangi bir yerden kopyalanan karmaşık Spor Toto metninden 15 maçı otomatik ayıklar."""
    cleaned = []
    for line in raw_text.splitlines():
        line = re.sub(r"\b\d{1,2}[:\.]\d{2}\b", " ", line)
        line = re.sub(r"\b\d+\.\d{2}\b", " ", line)
        line = re.sub(r"^\s*\d{1,2}[\.\)\-\s]+", "", line)
        line = " ".join(line.split()).strip()
        if "-" in line or "–" in line or " vs " in line.lower():
            parts = re.split(r"\s*[-–]\s*|\s+vs\s+", line, maxsplit=1, flags=re.IGNORECASE)
            if len(parts) == 2:
                h = re.sub(r"[^A-Za-zÇĞİÖŞÜçğıöşü0-9\.\&\s]", "", parts[0]).strip()
                a = re.sub(r"[^A-Za-zÇĞİÖŞÜçğıöşü0-9\.\&\s]", "", parts[1]).strip()
                if len(h) >= 3 and len(a) >= 3:
                    cleaned.append((h, a))
    return cleaned[:15]

st.markdown("""
<div class="vip-header">
  <div style="font-size:28px; font-weight:800; color:#F3D06B; letter-spacing:0.3px;">👑 PusulaToto VIP &mdash; Ultra Veri Analiz Terminali</div>
  <div style="color:#CBD5E1; font-size:14.5px; margin-top:4px;">İç/Dış Saha Ayrı Güç Motoru &bull; Son 5 Maç Derin Metrikler &bull; Fikstür Yorgunluğu &amp; Sakatlık &bull; Canlı Oran Value/Tuzak Dedektörü &bull; Poisson xG</div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("<h3 style='color:#F3D06B;'>⚙️ Strateji & Kupon Ayarları</h3>", unsafe_allow_html=True)
    strategy = st.selectbox(
        "Kupon Üretim Stratejisi",
        ["Dengeli Analiz", "Banko Ağırlıklı (Düşük Risk)", "Sürpriz Avcısı (Yüksek İkramiye)"],
    )
    max_cols = st.select_slider("Maksimum Kolon Limiti", options=[1, 2, 4, 8, 16, 32, 64, 128, 256, 512], value=32)
    kolon_birim = st.number_input("Kolon Birim Fiyatı (TL)", min_value=1.0, value=10.0, step=1.0)
    st.divider()
    if st.button("🔄 Tüm Canlı Verileri Şimdi Yenile", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

with st.spinner("12 ligin canlı puan durumu, iç/dış saha serileri, piyasa oranları ve haftalık bülten çekiliyor..."):
    standings_db, odds_map = fetch_master_database()
    auto_matches, source_name = fetch_official_bulletin()

st.info(f"📡 Aktif Veri Havuzu: **{len(standings_db)}** takım • Canlı Oran Havuzu: **{len(odds_map)}** kayıt • Bülten: **{source_name}**")

with st.expander("📝 Haftalık 15 Maç Bültenini Gör / İstersen Nesine-Bilyoner'den Kopyala Yapıştır", expanded=True):
    default_txt = "\n".join([f"{h} - {a}" for h, a in auto_matches]) if auto_matches else ""
    custom_txt = st.text_area(
        "Otomatik bülten yüklendi. Dilerseniz Nesine / Bilyoner Spor Toto sayfasından 15 maçı kopyalayıp doğrudan buraya yapıştırın (saat ve oranları otomatik temizler):",
        value=default_txt,
        height=230,
    )

parsed = smart_parse_bulletin(custom_txt)
if not parsed:
    st.warning("Analiz edilecek maç bulunamadı.")
    st.stop()
