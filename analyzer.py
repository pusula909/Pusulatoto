from data_engine import fetch_team_deep_metrics
from match_stats_engine import fetch_team_pressure_stats, run_monte_carlo_poisson
from analyzer_helpers import (
    match_team, match_odds, calc_real_form, rec_to_ppg,
    motivation_factor, apply_mkt_and_mode
)

def full_match_analysis(home_name, away_name, db, odds_map, mode="Dengeli VIP Mod"):
    h_st, a_st = match_team(home_name, db), match_team(away_name, db)
    if h_st and a_st:
        h_deep = fetch_team_deep_metrics(h_st["id"], h_st["code"], a_st["id"])
        a_deep = fetch_team_deep_metrics(a_st["id"], a_st["code"], h_st["id"])
        h_prs = fetch_team_pressure_stats(h_st["id"], h_st["code"], h_deep.get("recent_event_ids", []))
        a_prs = fetch_team_pressure_stats(a_st["id"], a_st["code"], a_deep.get("recent_event_ids", []))

        hf, af = calc_real_form(h_st["form"], h_deep["recent_scores"]), calc_real_form(a_st["form"], a_deep["recent_scores"])
        h_rec_str = h_st["home_rec"] if h_st["home_rec"] != "-" else (h_deep.get("calc_home_rec") or "-")
        a_rec_str = a_st["away_rec"] if a_st["away_rec"] != "-" else (a_deep.get("calc_away_rec") or "-")
        h_home_ppg, a_away_ppg = rec_to_ppg(h_rec_str, h_st["home_ppg"]), rec_to_ppg(a_rec_str, a_st["away_ppg"])

        h_mot, h_mot_lbl = motivation_factor(h_st["rank"], h_st.get("total_teams", 18))
        a_mot, a_mot_lbl = motivation_factor(a_st["rank"], a_st.get("total_teams", 18))

        h_pen, a_pen, alerts = 0.0, 0.0, []
        if h_deep["fatigue_days"] is not None and h_deep["fatigue_days"] <= 3:
            h_pen += 0.08; alerts.append(f"⚠️ {home_name} son {h_deep['fatigue_days']} gün içinde maç oynadı")
        if a_deep["fatigue_days"] is not None and a_deep["fatigue_days"] <= 3:
            a_pen += 0.08; alerts.append(f"⚠️ {away_name} son {a_deep['fatigue_days']} gün içinde maç oynadı")
        if h_deep.get("injuries_cnt", 0) >= 2:
            h_pen += min(0.10, h_deep["injuries_cnt"] * 0.02); alerts.append(f"🏥 {home_name} kadrosunda {h_deep['injuries_cnt']} eksik/sakat")
        if a_deep.get("injuries_cnt", 0) >= 2:
            a_pen += min(0.10, a_deep["injuries_cnt"] * 0.02); alerts.append(f"🏥 {away_name} kadrosunda {a_deep['injuries_cnt']} eksik/sakat")

        # Oyun Baskısı (İsabetli Şut & Korner) Analizi
        h_dom, a_dom = h_prs["dominance"], a_prs["dominance"]
        if h_dom >= 72 and hf <= 0.45:
            alerts.append(f"🔥 Gizli Baskı ({home_name}): Yüksek şut/korner baskısı ({h_dom}/100), patlama adayı")
        elif h_dom <= 38 and hf >= 0.65:
            alerts.append(f"⚠️ Şans Serisi ({home_name}): Düşük şut/korner baskısı ({h_dom}/100), riskli favori")
        if a_dom >= 72 and af <= 0.45:
            alerts.append(f"🔥 Gizli Baskı ({away_name}): Deplasmanda yüksek şut/korner baskısı ({a_dom}/100)")

        h2h_w, h2h_d, h2h_l = h_deep["h2h_w"], h_deep["h2h_d"], h_deep["h2h_l"]
        h2h_str = ", ".join(h_deep["h2h_list"]) if h_deep["h2h_list"] else "Bu sezon ilk randevu"
        if h2h_l > h2h_w:
            alerts.append(f"⚔️ H2H Uyarısı: {away_name} ikili rekabette üstün ({h2h_l}G-{h2h_d}B-{h2h_w}M)")
        elif h2h_w > h2h_l:
            alerts.append(f"⚔️ H2H Avantajı: {home_name} ikili rekabette üstün ({h2h_w}G-{h2h_d}B-{h2h_l}M)")

        h_att = min(100, max(20, round((h_st["gf_pg"] / 2.6) * 65 + hf * 15 + h_dom * 0.20)))
        a_att = min(100, max(20, round((a_st["gf_pg"] / 2.6) * 65 + af * 15 + a_dom * 0.20)))
        h_def = min(100, max(20, round(max(0, (2.2 - h_st["ga_pg"]) / 2.2) * 75 + (h_deep["clean_sheets"] / 5.0) * 25)))
        a_def = min(100, max(20, round(max(0, (2.2 - a_st["ga_pg"]) / 2.2) * 75 + (a_deep["clean_sheets"] / 5.0) * 25)))
        h_venue, a_venue = min(100, max(20, round((h_home_ppg / 3.0) * 100))), min(100, max(20, round((a_away_ppg / 3.0) * 100)))

        if mode == "Sürpriz Avcısı Modu": v_pow, f_pow, mkt_w = 0.35, 0.30, 0.05
        elif mode == "Garantici Banko Mod": v_pow, f_pow, mkt_w = 0.22, 0.38, 0.40
        else: v_pow, f_pow, mkt_w = 0.28, 0.42, 0.25

        dom_mult_h = 1.0 + ((h_dom - 50) / 500.0)
        dom_mult_a = 1.0 + ((a_dom - 50) / 500.0)
        v_mult_h = (1.0 + (h_home_ppg - 1.35) * v_pow) * h_mot * dom_mult_h
        v_mult_a = (1.0 + (a_away_ppg - 1.15) * v_pow) * a_mot * dom_mult_a
        f_mult_h = 1.0 + (hf - 0.50) * f_pow + (0.04 if h2h_w > h2h_l else (-0.04 if h2h_l > h2h_w else 0.0))
        f_mult_a = 1.0 + (af - 0.50) * f_pow + (0.04 if h2h_l > h2h_w else (-0.04 if h2h_w > h2h_l else 0.0))

        lam_h = max(0.35, min(3.4, ((h_st["gf_pg"] + a_st["ga_pg"]) / 2.0) * v_mult_h * f_mult_h * (1.0 - h_pen)))
        lam_a = max(0.25, min(3.0, ((a_st["gf_pg"] + h_st["ga_pg"]) / 2.0) * v_mult_a * f_mult_a * (1.0 - a_pen)))
        p1, p0, p2, top_score = run_monte_carlo_poisson(lam_h, lam_a)
        mkt = match_odds(home_name, away_name, h_st, a_st, odds_map)
        p1, p0, p2, mkt_note, dec_odds_str, value_flag = apply_mkt_and_mode(p1, p0, p2, mkt, mkt_w, mode)

        reasons = [f"{h_st['league']} (#{h_st['rank']} vs #{a_st['rank']})", f"İç/Dış Puan: {h_home_ppg} ({h_rec_str}) vs {a_away_ppg} ({a_rec_str})", f"xG (10K Sim): {lam_h:.2f}-{lam_a:.2f} (Skor: {top_score})", f"Baskı Endeksi: {h_dom} vs {a_dom}"]
        if dec_odds_str != "-": reasons.append(f"Oran: {dec_odds_str}")
        if value_flag: alerts.insert(0, value_flag)

        h_prs_txt = f"İsabetli Şut: {h_prs['sot_pg'] or '-'} | Şut: {h_prs['shots_pg'] or '-'} | Korner: {h_prs['corners_pg'] or '-'} (Baskı: {h_dom}/100)"
        a_prs_txt = f"İsabetli Şut: {a_prs['sot_pg'] or '-'} | Şut: {a_prs['shots_pg'] or '-'} | Korner: {a_prs['corners_pg'] or '-'} (Baskı: {a_dom}/100)"
        evidence = {
            "Lig & Sıralama": f"{h_st['league']} ({h_st['rank']}. sıra vs {a_st['rank']}. sıra)",
            "Motivasyon Durumu": f"Ev: {h_mot_lbl} | Dep: {a_mot_lbl}",
            "İkili Rekabet (H2H)": h2h_str,
            "İç/Dış Saha Serisi": f"Ev: {h_rec_str} ({h_home_ppg} puan/maç) | Dep: {a_rec_str} ({a_away_ppg} puan/maç)",
            "Oyun Baskısı (Ev)": h_prs_txt,
            "Oyun Baskısı (Dep)": a_prs_txt,
            "Son 5 Maç (Ev)": ", ".join(h_deep["recent_scores"]) or "-",
            "Son 5 Maç (Dep)": ", ".join(a_deep["recent_scores"]) or "-",
            "Savunma / Yenilmezlik": f"Ev CS:{h_deep['clean_sheets']}/5 (Yenilmez:{h_deep['unbeaten_5']}/5) | Dep CS:{a_deep['clean_sheets']}/5 (Yenilmez:{a_deep['unbeaten_5']}/5)",
            "Dinlenme & Sakatlık": f"Ev: {h_deep['fatigue_days'] if h_deep['fatigue_days'] is not None else 'Normal'} gün ({h_deep.get('injuries_cnt', 0)} eksik) | Dep: {a_deep['fatigue_days'] if a_deep['fatigue_days'] is not None else 'Normal'} gün ({a_deep.get('injuries_cnt', 0)} eksik)",
            "Piyasa Oran Analizi": mkt_note,
        }
        scores = {"h_att": h_att, "a_att": a_att, "h_def": h_def, "a_def": a_def, "h_form": round(hf * 100), "a_form": round(af * 100), "h_venue": h_venue, "a_venue": a_venue, "h_dom": h_dom, "a_dom": a_dom}
        super_ok = (p1 >= 58 and h_deep["unbeaten_5"] >= 2 and h_st["ga_pg"] <= 1.50 and h2h_l == 0 and h_pen == 0) or (p2 >= 58 and a_deep["unbeaten_5"] >= 2 and a_st["ga_pg"] <= 1.50 and h2h_w == 0 and a_pen == 0)
    else:
        p1, p0, p2 = 42, 28, 30
        reasons, alerts, evidence = ["Canlı lig eşleşmesi sınırlı"], [], {"Durum": "Eşleşme bulunamadı"}
        scores = {"h_att": 50, "a_att": 50, "h_def": 50, "a_def": 50, "h_form": 50, "a_form": 50, "h_venue": 55, "a_venue": 45, "h_dom": 50, "a_dom": 50}
        super_ok = False

    probs = sorted([("1", p1), ("0", p0), ("2", p2)], key=lambda x: x[1], reverse=True)
    t1_k, t1_v = probs[0]; t2_k, t2_v = probs[1]
    trust_score = min(98, max(35, round(t1_v + (t1_v - t2_v) * 0.45)))
    banko_limit = 50 if mode == "Garantici Banko Mod" else (60 if mode == "Sürpriz Avcısı Modu" else 55)

    if super_ok and t1_v >= banko_limit:
        pick, tag, badge = t1_k, f"💎 SÜPER BANKO (%{trust_score})", "badge-super"
    elif t1_v >= banko_limit:
        pick, tag, badge = t1_k, f"BANKO (%{trust_score})", "badge-banko"
    elif t1_v + t2_v >= 75:
        pick, tag, badge = "-".join(sorted([t1_k, t2_k], key=lambda x: ["1", "0", "2"].index(x))), "ÇİFTE ŞANS", "badge-cifte"
    else:
        pick, tag, badge = "1-0-2", "RİSKLİ / KAPALI", "badge-risk"
    return {"home": home_name, "away": away_name, "p1": p1, "p0": p0, "p2": p2, "pick": pick, "tag": tag, "badge": badge, "reasons": reasons, "alerts": alerts, "evidence": evidence, "scores": scores, "conf": t1_v - t2_v, "trust": trust_score, "is_super": "SÜPER" in tag}

def build_strategy_coupon(results, max_columns, mode="Dengeli VIP Mod"):
    choices = [[r["pick"].split("-")[0]] for r in results]
    if mode == "Sürpriz Avcısı Modu": ranked = sorted(range(len(results)), key=lambda i: (0 if results[i]["alerts"] else 1, results[i]["conf"]))
    elif mode == "Garantici Banko Mod": ranked = sorted(range(len(results)), key=lambda i: results[i]["conf"])
    else: ranked = sorted(range(len(results)), key=lambda i: results[i]["conf"] - (6 if results[i]["alerts"] else 0))
    def calc(ch):
        t = 1
        for c in ch: t *= len(c)
        return t
    for idx in ranked:
        r = results[idx]
        if r.get("is_super") and max_columns <= 64:
            continue
        ord_k = [x[0] for x in sorted([("1", r["p1"]), ("0", r["p0"]), ("2", r["p2"])], key=lambda x: x[1], reverse=True)]
        if len(choices[idx]) == 1:
            test = [list(c) for c in choices]; test[idx] = sorted([ord_k[0], ord_k[1]], key=lambda x: ["1", "0", "2"].index(x))
            if calc(test) <= max_columns: choices = test
    for idx in ranked:
        if len(choices[idx]) == 2:
            test = [list(c) for c in choices]; test[idx] = ["1", "0", "2"]
            if calc(test) <= max_columns: choices = test
    return ["-".join(c) for c in choices]
