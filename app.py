import re
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from data_engine import fetch_master_database, fetch_official_bulletin, normalize_name
from analyzer import full_match_analysis, build_dual_coupons

st.set_page_config(page_title="PusulaToto VIP | Ultra Otonom Terminal", page_icon="👑", layout="wide")

st.markdown("""
<style>
.stApp { background: #090B10; color: #F8FAFC !important; }
h1, h2, h3, p, span, label, div { color: #F8FAFC; }
[data-testid="stMetric"] { background: #131824; border: 1px solid #D4AF37; border-radius: 12px; padding: 12px; }
[data-testid="stMetricValue"] { color: #F3D06B !important; font-size: 26px !important; font-weight: 800 !important; }
.match-card { background: #121722; border: 1px solid #2B3245; border-left: 4px solid #D4AF37; border-radius: 12px; padding: 15px; margin-bottom: 10px; }
.badge-super { background: linear-gradient(135deg, #38BDF8, #0284C7); color: #FFFFFF !important; padding: 4px 10px; border-radius: 6px; font-weight: 800; font-size: 12px; }
.badge-banko { background: #D4AF37; color: #090B10 !important; padding: 4px 10px; border-radius: 6px; font-weight: 800; font-size: 12px; }
.badge-cifte { background: #10B981; color: #FFFFFF !important; padding: 4px 10px; border-radius: 6px; font-weight: 800; font-size: 12px; }
.badge-risk { background: #F59E0B; color: #090B10 !important; padding: 4px 10px; border-radius: 6px; font-weight: 800; font-size: 12px; }
.coupon-pill { background: #181E2C; border: 1px solid #D4AF37; color: #F3D06B !important; padding: 4px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.guard-pill { background: #132A24; border: 1px solid #10B981; color: #6EE7B7 !important; padding: 4px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.alert-pill { background: #292010; border: 1px solid #D4AF37; color: #FDE68A !important; padding: 4px 9px; border-radius: 6px; font-size: 12px; display: inline-block; margin: 6px 6px 0 0; }
.super-box { background: linear-gradient(90deg, rgba(56,189,248,0.14), rgba(19,24,36,0.95)); border: 1px solid #38BDF8; border-radius: 12px; padding: 14px 18px; margin-bottom: 16px; }
.ev-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.ev-table td { border: 1px solid #232B3E; padding: 7px 10px; color: #F8FAFC !important; background: #0C0F17; }
.ev-table td:first-child { color: #F3D06B !important; font-weight: 700; width: 32%; background: #141926; }
</style>
""", unsafe_allow_html=True)

def smart_parse_bulletin(raw_text):
    cleaned = []
    for line in raw_text.splitlines():
        line = re.sub(r"\b\d{1,2}[:\.]\d{2}\b|\b\d+\.\d{2}\b|^\s*\d{1,2}[\.\)\-\s]+", " ", line)
        line = " ".join(line.split()).strip()
        if "-" in line or "–" in line or " vs " in line.lower():
            parts = re.split(r"\s*[-–]\s*|\s+vs\s+", line, maxsplit=1, flags=re.IGNORECASE)
            if len(parts) == 2:
                h = re.sub(r"[^A-Za-zÇĞİÖŞÜçğıöşü0-9\.\&\s]", "", parts[0]).strip()
                a = re.sub(r"[^A-Za-zÇĞİÖŞÜçğıöşü0-9\.\&\s]", "", parts[1]).strip()
                if len(h) >= 3 and len(a) >= 3:
                    cleaned.append((h, a))
    return cleaned[:15]

if "vip_mode" not in st.session_state:
    st.session_state.vip_mode = "Dengeli VIP Mod"

st.title("👑 PusulaToto VIP — Tam Otonom Analiz Terminali")

with st.sidebar:
    st.subheader("🎯 Tek Tıkla Analiz Modu")
    if st.button("⚖️ Dengeli VIP Mod", use_container_width=True, type="primary" if st.session_state.vip_mode == "Dengeli VIP Mod" else "secondary"):
        st.session_state.vip_mode = "Dengeli VIP Mod"; st.rerun()
    if st.button("⚡ Sürpriz Avcısı Modu", use_container_width=True, type="primary" if st.session_state.vip_mode == "Sürpriz Avcısı Modu" else "secondary"):
        st.session_state.vip_mode = "Sürpriz Avcısı Modu"; st.rerun()
    if st.button("🛡️ Garantici Banko Mod", use_container_width=True, type="primary" if st.session_state.vip_mode == "Garantici Banko Mod" else "secondary"):
        st.session_state.vip_mode = "Garantici Banko Mod"; st.rerun()
    st.caption(f"Aktif Mod: **{st.session_state.vip_mode}**")
    st.divider()
    st.subheader("💰 Bütçe & Çift Kupon")
    max_cols = st.select_slider("Kupon Başına Maks. Kolon", options=[1, 2, 4, 8, 16, 32, 64, 128, 256, 512], value=32)
    kolon_birim = st.number_input("Birim Fiyat (TL)", min_value=1.0, value=10.0, step=1.0)
    if st.button("🔄 Tüm Verileri Yenile", use_container_width=True):
        st.cache_data.clear(); st.rerun()

with st.spinner("17 lig puan durumu, ilk 11 kadro sürekliliği, şut/korner baskısı, H2H ve canlı oranlar taranıyor..."):
    standings_db, odds_map, finished_scores = fetch_master_database()
    auto_matches, source_name = fetch_official_bulletin()

st.info(f"📡 Veri Havuzu: **{len(standings_db)}** takım (17 Lig) • Aktif Mod: **{st.session_state.vip_mode}** • Bülten: **{source_name}**")

with st.expander("📝 Haftalık 15 Maç Bülteni (Otomatik Yüklendi — Dilersen Kopyala Yapıştır)", expanded=False):
    default_txt = "\n".join([f"{h} - {a}" for h, a in auto_matches]) if auto_matches else ""
    custom_txt = st.text_area("Maç Listesi:", value=default_txt, height=210)

parsed = smart_parse_bulletin(custom_txt)
if not parsed:
    st.warning("Maç listesi bulunamadı.")
    st.stop()
with st.spinner("15 maç için 10.000 simülasyon, ilk 11 kadro istikrarı ve çift kupon hesaplanıyor..."):
    results = [full_match_analysis(h, a, standings_db, odds_map, st.session_state.vip_mode) for h, a in parsed[:15]]

main_picks, guard_picks = build_dual_coupons(results, max_cols, st.session_state.vip_mode)
total_cols = 1
for bp in main_picks:
    total_cols *= len(bp.split("-"))

super_list = [f"<b>{i}. {r['home']} - {r['away']} ({r['pick']})</b>" for i, r in enumerate(results, 1) if r.get("is_super")]
if super_list:
    st.markdown(f"<div class='super-box'>💎 <b>Haftanın Kilit Süper Bankoları (Tüm Kriterler Onaylı):</b> {' &nbsp;|&nbsp; '.join(super_list)}</div>", unsafe_allow_html=True)

banko_cnt = sum(1 for r in results if "BANKO" in r["tag"])
c1, c2, c3, c4 = st.columns(4)
c1.metric("Analiz Edilen", f"{len(results)} Maç")
c2.metric("Banko / Süper Banko", f"{banko_cnt} Maç")
c3.metric("Kupon Kolon Sayısı", f"{total_cols} Kolon")
c4.metric("Tek Kupon Tutarı", f"{total_cols * kolon_birim:,.2f} TL")

fig = go.Figure()
labels = [f"{i}. {r['home'][:10]}-{r['away'][:10]}" for i, r in enumerate(results, 1)]
fig.add_trace(go.Bar(name="1", x=labels, y=[r["p1"] for r in results], marker_color="#D4AF37", text=[f"%{r['p1']}" for r in results], textposition="inside"))
fig.add_trace(go.Bar(name="0", x=labels, y=[r["p0"] for r in results], marker_color="#475569", text=[f"%{r['p0']}" for r in results], textposition="inside"))
fig.add_trace(go.Bar(name="2", x=labels, y=[r["p2"] for r in results], marker_color="#10B981", text=[f"%{r['p2']}" for r in results], textposition="inside"))
fig.update_layout(barmode="stack", height=310, margin=dict(l=10, r=10, t=20, b=10), paper_bgcolor="#111520", plot_bgcolor="#111520", font=dict(color="#F8FAFC"))
st.plotly_chart(fig, use_container_width=True)

rows, hit_main, hit_guard, played_cnt = [], 0, 0, 0
for i, (res, bp, gp) in enumerate(zip(results, main_picks, guard_picks), start=1):
    fin = finished_scores.get((normalize_name(res["home"]), normalize_name(res["away"])))
    live_badge = ""
    if fin:
        played_cnt += 1
        is_hit = fin["res"] in bp.split("-")
        if is_hit: hit_main += 1
        if fin["res"] in gp.split("-"): hit_guard += 1
        live_badge = f"<span style='background:{'#065F46' if is_hit else '#991B1B'}; border:1px solid {'#10B981' if is_hit else '#EF4444'}; color:#fff; padding:3px 8px; border-radius:6px; font-size:12px; font-weight:700;'>MS: {fin['score']} ({'TUTTU' if is_hit else 'YATTI'})</span>"

    alert_html = "".join([f"<span class='alert-pill'>{a}</span>" for a in res["alerts"]])
    sc = res["scores"]
    st.markdown(f"""
    <div class="match-card">
      <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:6px;">
        <b>{i}. {res['home']} - {res['away']} {live_badge}</b>
        <div><span class="{res['badge']}">{res['tag']} ({res['pick']})</span> <span class="coupon-pill">Ana: {bp}</span> <span class="guard-pill">Koruma: {gp}</span></div>
      </div>
      <div style="margin-top:6px;"><b>1:</b> %{res['p1']} | <b>0:</b> %{res['p0']} | <b>2:</b> %{res['p2']} &bull; Hücum:{sc['h_att']}-{sc['a_att']} Sav:{sc['h_def']}-{sc['a_def']} Form:{sc['h_form']}-{sc['a_form']} Saha:{sc['h_venue']}-{sc['a_venue']} Baskı:{sc.get('h_dom', 50)}-{sc.get('a_dom', 50)}</div>
      <div style="color:#94A3B8; font-size:13px; margin-top:4px;">📌 {' • '.join(res['reasons'])}</div>
      {alert_html}
    </div>""", unsafe_allow_html=True)
    with st.expander(f"🔬 {i}. Maç Kanıt Karnesi"):
        ev_rows = "".join([f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in res["evidence"].items()])
        st.markdown(f"<table class='ev-table'>{ev_rows}</table>", unsafe_allow_html=True)
    rows.append({"No": i, "Maç": f"{res['home']} - {res['away']}", "1 (%)": res["p1"], "0 (%)": res["p0"], "2 (%)": res["p2"], "Durum": res["tag"], "Ana Kupon": bp, "Koruma Kuponu": gp, "Sonuç": fin["score"] if fin else "-"})

if played_cnt > 0:
    st.success(f"🏁 Canlı Performans Karnesi: Tamamlanan **{played_cnt}** maçta Ana Kupon **{hit_main}**, Sürpriz Koruma Kuponu **{hit_guard}** isabet sağladı!")

st.subheader("🧾 Tek Tıkla Kopyalanabilir Çift Kupon")
st.markdown("**1️⃣ Ana VIP Kupon:**")
st.code(" | ".join([f"{i}:{bp}" for i, bp in enumerate(main_picks, 1)]), language="text")
st.markdown("**2️⃣ Sürpriz Koruma Kuponu:**")
st.code(" | ".join([f"{i}:{gp}" for i, gp in enumerate(guard_picks, 1)]), language="text")

df_out = pd.DataFrame(rows)
st.dataframe(df_out, use_container_width=True, hide_index=True)
st.download_button("📥 Tüm Analizi & Çift Kuponu CSV İndir", data=df_out.to_csv(index=False).encode("utf-8-sig"), file_name="pusulatoto_vip_cift_kupon.csv", mime="text/csv")
