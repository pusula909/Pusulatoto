import re
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from data_engine import fetch_master_database, fetch_official_bulletin
from analyzer import full_match_analysis, build_strategy_coupon

st.set_page_config(page_title="PusulaToto VIP | Ultra Veri Analiz Terminali", page_icon="👑", layout="wide")

st.markdown("""
<style>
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
        "Otomatik bülten yüklendi. Dilerseniz Nesine / Bilyoner Spor Toto sayfasından 15 maçı kopyalayıp doğrudan buraya yapıştırın:",
        value=default_txt,
        height=230,
    )

parsed = smart_parse_bulletin(custom_txt)
if not parsed:
    st.warning("Analiz edilecek maç bulunamadı.")
    st.stop()
with st.spinner("15 maç için derin takım metrikleri, sakatlık/yorgunluk ve piyasa sapmaları hesaplanıyor..."):
    results = [full_match_analysis(h, a, standings_db, odds_map) for h, a in parsed[:15]]

b_picks = build_strategy_coupon(results, max_cols, strategy)
total_cols = 1
for bp in b_picks:
    total_cols *= len(bp.split("-"))

value_cnt = sum(1 for r in results if any("VALUE" in a or "TUZAK" in a for a in r["alerts"]))
c1, c2, c3, c4 = st.columns(4)
c1.metric("Analiz Edilen Maç", f"{len(results)} Maç")
c2.metric("Value / Tuzak Tespiti", f"{value_cnt} Maç")
c3.metric("Oluşturulan Kolon", f"{total_cols} Kolon")
c4.metric("Kupon Tutarı", f"{total_cols * kolon_birim:,.2f} TL")

st.markdown("<h3 style='color:#F3D06B; margin-top:18px;'>📊 15 Maçlık Olasılık Dağılım Grafiği (1 - 0 - 2)</h3>", unsafe_allow_html=True)
fig = go.Figure()
labels = [f"{i}. {r['home'][:11]}-{r['away'][:11]}" for i, r in enumerate(results, 1)]
fig.add_trace(go.Bar(name="1 (Ev)", x=labels, y=[r["p1"] for r in results], marker_color="#D4AF37", text=[f"%{r['p1']}" for r in results], textposition="inside", textfont=dict(color="#090B10", weight="bold")))
fig.add_trace(go.Bar(name="0 (Beraberlik)", x=labels, y=[r["p0"] for r in results], marker_color="#475569", text=[f"%{r['p0']}" for r in results], textposition="inside", textfont=dict(color="#FFFFFF")))
fig.add_trace(go.Bar(name="2 (Deplasman)", x=labels, y=[r["p2"] for r in results], marker_color="#10B981", text=[f"%{r['p2']}" for r in results], textposition="inside", textfont=dict(color="#FFFFFF", weight="bold")))
fig.update_layout(
    barmode="stack", height=350, margin=dict(l=12, r=12, t=30, b=12),
    paper_bgcolor="#111520", plot_bgcolor="#111520",
    font=dict(color="#F8FAFC", size=12),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
)
st.plotly_chart(fig, use_container_width=True)

st.markdown("<h3 style='color:#F3D06B; margin-top:14px;'>🎯 Maç Bazlı 5 Katmanlı Derin Analiz Kartları</h3>", unsafe_allow_html=True)
rows = []
for i, (res, bp) in enumerate(zip(results, b_picks), start=1):
    alert_html = "".join([f"<span class='alert-pill'>{a}</span>" for a in res["alerts"]])
    sc = res["scores"]
    st.markdown(f"""
    <div class="match-card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <span class="match-title">{i}. {res['home']} - {res['away']}</span>
        <div>
          <span class="{res['badge']}">{res['tag']} ({res['pick']})</span>
          &nbsp;
          <span class="coupon-pill">Strateji Kuponu: {bp}</span>
        </div>
      </div>
      <div class="prob-line">
        <span class="prob-box">1: %{res['p1']}</span>
        <span class="prob-box">0: %{res['p0']}</span>
        <span class="prob-box">2: %{res['p2']}</span>
        <span style="color:#CBD5E1; font-size:13px;">Hücum: <b style="color:#F3D06B;">{sc['h_att']}-{sc['a_att']}</b> &bull; Savunma: <b style="color:#F3D06B;">{sc['h_def']}-{sc['a_def']}</b> &bull; Form: <b style="color:#F3D06B;">{sc['h_form']}-{sc['a_form']}</b> &bull; Saha: <b style="color:#F3D06B;">{sc['h_venue']}-{sc['a_venue']}</b></span>
      </div>
      <div class="stat-sub">📌 {' &bull; '.join(res['reasons'])}</div>
      <div>{alert_html}</div>
    </div>
    """, unsafe_allow_html=True)

    with st.expander(f"🔬 {i}. Maç Ham Veri & Kanıt Karnesi ({res['home']} - {res['away']})"):
        ev_rows = "".join([f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in res["evidence"].items()])
        st.markdown(f"<table class='ev-table'>{ev_rows}</table>", unsafe_allow_html=True)

    rows.append({
        "No": i, "Maç": f"{res['home']} - {res['away']}",
        "1 (%)": res["p1"], "0 (%)": res["p0"], "2 (%)": res["p2"],
        "Durum": res["tag"], "Kupon": bp, "Uyarılar": " | ".join(res["alerts"]) or "-"
    })

st.markdown("<h3 style='color:#F3D06B; margin-top:18px;'>🧾 Özet Kupon Tablosu & Hızlı Kopyalama</h3>", unsafe_allow_html=True)
quick_line = " | ".join([f"{i}:{bp}" for i, bp in enumerate(b_picks, 1)])
st.code(quick_line, language="text")
df_out = pd.DataFrame(rows)
st.dataframe(df_out, use_container_width=True, hide_index=True)
st.download_button("📥 Kuponu CSV / Excel Olarak İndir", data=df_out.to_csv(index=False).encode("utf-8-sig"), file_name="pusulatoto_vip_kupon.csv", mime="text/csv")
