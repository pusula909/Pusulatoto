import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from data_engine import fetch_master_database, fetch_official_bulletin
from analyzer import full_match_analysis, build_strategy_coupon

st.set_page_config(page_title="PusulaToto Pro | Ultra Analiz Motoru", page_icon="⚽", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0b0e14; color: #f0f2f6; }
.match-card { background: #151a23; border: 1px solid #2b3240; border-radius: 12px; padding: 16px 20px; margin-bottom: 10px; }
.badge-banko { background: #1f6feb; color: #fff; padding: 4px 11px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.badge-cifte { background: #2ea043; color: #fff; padding: 4px 11px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.badge-risk { background: #d29922; color: #000; padding: 4px 11px; border-radius: 6px; font-weight: 700; font-size: 12px; }
.alert-pill { background: #2a1f14; border: 1px solid #9e6a03; color: #f2cc60; padding: 4px 10px; border-radius: 6px; font-size: 12px; display: inline-block; margin: 4px 6px 0 0; }
.stat-sub { color: #8b949e; font-size: 13px; margin-top: 8px; }
</style>
""", unsafe_allow_html=True)

st.title("⚽ PusulaToto Pro | 5 Katmanlı Ultra Veri Analiz Motoru")
st.caption("İç/Dış saha ayrı güç analizi • Son 5 maç şut & clean sheet • Fikstür yorgunluğu & sakatlık • Piyasa Value/Tuzak dedektörü • Poisson xG")

with st.sidebar:
    st.header("⚙️ Strateji & Kupon Ayarları")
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

st.info(f"📡 Aktif Veri Havuzu: **{len(standings_db)}** takım • Canlı Oran Havuzu: **{len(odds_map)}** maç • Bülten: **{source_name}**")

with st.expander("📝 Haftalık 15 Maç Bültenini Gör / İstersen Elle Düzenle", expanded=False):
    default_txt = "\n".join([f"{h} - {a}" for h, a in auto_matches]) if auto_matches else ""
    custom_txt = st.text_area("Her satıra 'Ev Sahibi - Deplasman' formatında 15 maç girin:", value=default_txt, height=250)

parsed = [(p[0].strip(), p[1].strip()) for line in custom_txt.splitlines() if "-" in line for p in [line.split("-", 1)] if p[0].strip() and p[1].strip()]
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

st.subheader("📊 15 Maçlık Olasılık Dağılım Grafiği (1 - 0 - 2)")
fig = go.Figure()
labels = [f"{i}. {r['home'][:12]}-{r['away'][:12]}" for i, r in enumerate(results, 1)]
fig.add_trace(go.Bar(name="1 (Ev)", x=labels, y=[r["p1"] for r in results], marker_color="#1f6feb"))
fig.add_trace(go.Bar(name="0 (Beraberlik)", x=labels, y=[r["p0"] for r in results], marker_color="#8b949e"))
fig.add_trace(go.Bar(name="2 (Deplasman)", x=labels, y=[r["p2"] for r in results], marker_color="#2ea043"))
fig.update_layout(barmode="stack", height=320, margin=dict(l=10, r=10, t=20, b=10), paper_bgcolor="#151a23", plot_bgcolor="#151a23", font=dict(color="#f0f2f6"))
st.plotly_chart(fig, use_container_width=True)

st.subheader("🎯 Maç Bazlı 5 Katmanlı Derin Analiz Kartları")
rows = []
for i, (res, bp) in enumerate(zip(results, b_picks), start=1):
    alert_html = "".join([f"<span class='alert-pill'>{a}</span>" for a in res["alerts"]])
    sc = res["scores"]
    st.markdown(f"""
    <div class="match-card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
        <span style="font-size:17px; font-weight:700;">{i}. {res['home']} - {res['away']}</span>
        <div>
          <span class="{res['badge']}">{res['tag']} ({res['pick']})</span>
          &nbsp;
          <span style="background:#21262d; border:1px solid #484f58; padding:4px 11px; border-radius:6px; font-size:13px;">Strateji Kuponu: <b>{bp}</b></span>
        </div>
      </div>
      <div style="margin-top:8px; font-size:15px;">
        <b>1:</b> %{res['p1']} &nbsp;|&nbsp; <b>0:</b> %{res['p0']} &nbsp;|&nbsp; <b>2:</b> %{res['p2']}
        &nbsp;&nbsp;<span style="color:#8b949e; font-size:12px;">(Hücum {sc['h_att']}-{sc['a_att']} • Savunma {sc['h_def']}-{sc['a_def']} • Form {sc['h_form']}-{sc['a_form']} • Saha {sc['h_venue']}-{sc['a_venue']})</span>
      </div>
      <div class="stat-sub">📌 {' • '.join(res['reasons'])}</div>
      <div>{alert_html}</div>
    </div>
    """, unsafe_allow_html=True)

    with st.expander(f"🔬 {i}. Maç Ham Veri & Kanıt Karnesi ({res['home']} - {res['away']})"):
        st.table(pd.DataFrame(list(res["evidence"].items()), columns=["Analiz Metriği", "Çekilen Gerçek Veri"]))

    rows.append({
        "No": i, "Maç": f"{res['home']} - {res['away']}",
        "1 (%)": res["p1"], "0 (%)": res["p0"], "2 (%)": res["p2"],
        "Durum": res["tag"], "Kupon": bp, "Uyarılar": " | ".join(res["alerts"]) or "-"
    })

st.subheader("🧾 Özet Kupon Tablosu & İndirme")
df_out = pd.DataFrame(rows)
st.dataframe(df_out, use_container_width=True, hide_index=True)
st.download_button("📥 Kuponu CSV / Excel Olarak İndir", data=df_out.to_csv(index=False).encode("utf-8-sig"), file_name="pusulatoto_kupon.csv", mime="text/csv")
