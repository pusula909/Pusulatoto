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
