import math
from data_engine import normalize_name, fetch_team_deep_metrics

def match_team(team_name, db):
    norm = normalize_name(team_name)
    if norm in db:
        return db[norm]
    first_word = norm.split(" ")[0] if norm else ""
    for k, v in db.items():
        if norm and len(norm) >= 4 and (norm in k or k in norm):
            return v
        if first_word and len(first_word) >= 5 and first_word == k.split(" ")[0]:
            return v
    return None

def match_odds(h_name, a_name, h_st, a_st, odds_map):
    if h_st and a_st:
        by_id = odds_map.get((h_st["id"], a_st["id"])) or odds_map.get((normalize_name(h_st["name"]), normalize_name(a_st["name"])))
        if by_id:
            return by_id
    nh, na = normalize_name(h_name), normalize_name(a_name)
    if (nh, na) in odds_map:
        return odds_map[(nh, na)]
    for (kh, ka), val in odds_map.items():
        if nh and na and len(nh) >= 4 and len(na) >= 4 and (nh in kh or kh in nh) and (na in ka or ka in na):
            return val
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
                pts += 3 if mg > og else (1 if mg == og else 0); cnt += 1
        if cnt > 0:
            return pts / (cnt * 3)
    return 0.5

def _rec_to_ppg(rec_str, fallback_ppg):
    parts = str(rec_str or "").split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        w, d, l = int(parts[0]), int(parts[1]), int(parts[2])
        if w + d + l > 0:
            return round((w * 3 + d) / (w + d + l), 2)
    return fallback_ppg

def _ml_to_prob_and_dec(ml):
    try:
        v = float(ml)
        if v == 0:
            return None, None
        return (100.0 / (v + 100.0), round(1.0 + (v / 100.0), 2)) if v > 0 else (abs(v) / (abs(v) + 100.0), round(1.0 + (100.0 / abs(v)), 2))
    except Exception:
        return None, None

def _motivation_factor(rank, total_teams):
    if rank <= 4:
        return 1.06, "Şampiyonluk / Avrupa Hattı"
    if total_teams >= 14 and rank >= total_teams - 3:
        return 1.05, "Küme Düşme Hattı Direnci"
    return 1.00, "Orta Sıra"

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
    def full_match_analysis(home_name, away_name, db, odds_map, mode="Dengeli VIP Mod"):
    h_st, a_st = match_team(home_name, db), match_team(away_name, db)
    if h_st and a_st:
        h_deep = fetch_team_deep_metrics(h_st["id"], h_st["code"], a_st["id"])
        a_deep = fetch_team_deep_metrics(a_st["id"], a_st["code"], h_st["id"])
        hf, af = _calc_real_form(h_st["form"], h_deep["recent_scores"]), _calc_real_form(a_st["form"], a_deep["recent_scores"])
        h_rec_str = h_st["home_rec"] if h_st["home_rec"] != "-" else (h_deep.get("calc_home_rec") or "-")
        a_rec_str = a_st["away_rec"] if a_st["away_rec"] != "-" else (a_deep.get("calc_away_rec") or "-")
        h_home_ppg, a_away_ppg = _rec_to_ppg(h_rec_str, h_st["home_ppg"]), _rec_to_ppg(a_rec_str, a_st["away_ppg"])

        h_mot, h_mot_lbl = _motivation_factor(h_st["rank"], h_st.get("total_teams", 18))
        a_mot, a_mot_lbl = _motivation_factor(a_st["rank"], a_st.get("total_teams", 18))

        h_pen, a_pen, alerts = 0.0, 0.0, []
        if h_deep["fatigue_days"] is not None and h_deep["fatigue_days"] <= 3:
            h_pen += 0.08; alerts.append(f"⚠️ {home_name} son {h_deep['fatigue_days']} gün içinde maç oynadı")
        if a_deep["fatigue_days"] is not None and a_deep["fatigue_days"] <= 3:
            a_pen += 0.08; alerts.append(f"⚠️ {away_name} son {a_deep['fatigue_days']} gün içinde maç oynadı")

        h2h_w, h2h_d, h2h_l = h_deep["h2h_w"], h_deep["h2h_d"], h_deep["h2h_l"]
        h2h_str = ", ".join(h_deep["h2h_list"]) if h_deep["h2h_list"] else "Bu sezon ilk randevu"
        if h2h_l > h2h_w:
            alerts.append(f"⚔️ H2H Uyarısı: {away_name} ikili rekabette üstün ({h2h_l}G-{h2h_d}B-{h2h_w}M)")
        elif h2h_w > h2h_l:
            alerts.append(f"⚔️ H2H Avantajı: {home_name} ikili rekabette üstün ({h2h_w}G-{h2h_d}B-{h2h_l}M)")

        h_att = min(100, max(20, round((h_st["gf_pg"] / 2.6) * 80 + hf * 20)))
        a_att = min(100, max(20, round((a_st["gf_pg"] / 2.6) * 80 + af * 20)))
        h_def = min(100, max(20, round(max(0, (2.2 - h_st["ga_pg"]) / 2.2) * 75 + (h_deep["clean_sheets"] / 5.0) * 25)))
        a_def = min(100, max(20, round(max(0, (2.2 - a_st["ga_pg"]) / 2.2) * 75 + (a_deep["clean_sheets"] / 5.0) * 25)))
        h_venue, a_venue = min(100, max(20, round((h_home_ppg / 3.0) * 100))), min(100, max(20, round((a_away_ppg / 3.0) * 100)))

        if mode == "Sürpriz Avcısı Modu":
            v_pow, f_pow, mkt_w = 0.35, 0.30, 0.05
        elif mode == "Garantici Banko Mod":
            v_pow, f_pow, mkt_w = 0.22, 0.38, 0.40
        else:
            v_pow, f_pow, mkt_w = 0.28, 0.42, 0.25

        v_mult_h = (1.0 + (h_home_ppg - 1.35) * v_pow) * h_mot
        v_mult_a = (1.0 + (a_away_ppg - 1.15) * v_pow) * a_mot
        f_mult_h = 1.0 + (hf - 0.50) * f_pow + (0.04 if h2h_w > h2h_l else (-0.04 if h2h_l > h2h_w else 0.0))
        f_mult_a = 1.0 + (af - 0.50) * f_pow + (0.04 if h2h_l > h2h_w else (-0.04 if h2h_w > h2h_l else 0.0))

        lam_h = max(0.35, min(3.4, ((h_st["gf_pg"] + a_st["ga_pg"]) / 2.0) * v_mult_h * f_mult_h * (1.0 - h_pen)))
        lam_a = max(0.25, min(3.0, ((a_st["gf_pg"] + h_st["ga_pg"]) / 2.0) * v_mult_a * f_mult_a * (1.0 - a_pen)))
        p1, p0, p2, top_score = _poisson_probs(lam_h, lam_a)
        mkt = match_odds(home_name, away_name, h_st, a_st, odds_map)
        mkt_note, dec_odds_str, value_flag = "Piyasa oranı bu karşılaşma için henüz açılmamış", "-", None
        if mkt:
            mh, dh = _ml_to_prob_and_dec(mkt.get("h_ml"))
            md, dd = _ml_to_prob_and_dec(mkt.get("d_ml"))
            ma, da = _ml_to_prob_and_dec(mkt.get("a_ml"))
            if mh and md and ma:
                s_m = mh + md + ma
                mp1, mp0, mp2 = round((mh / s_m) * 100), round((md / s_m) * 100), round((ma / s_m) * 100)
                dec_odds_str = f"1: {dh} | 0: {dd} | 2: {da}"
                mkt_note = f"{mkt.get('provider')} ({dec_odds_str}) → Örtük: 1:%{mp1} | 0:%{mp0} | 2:%{mp2}"
                if p1 - mp1 >= 7: value_flag = f"💎 VALUE (1): Model piyasadan +%{p1 - mp1} önde (Oran: {dh})"
                elif p2 - mp2 >= 7: value_flag = f"💎 VALUE (2): Model piyasadan +%{p2 - mp2} önde (Oran: {da})"
                elif p0 - mp0 >= 7: value_flag = f"💎 VALUE (0): Beraberlik +%{p0 - mp0} değer taşıyor (Oran: {dd})"
                elif mp1 - p1 >= 9: value_flag = f"🪤 TUZAK FAVORİ (1): Piyasa +%{mp1 - p1} şişirilmiş (Oran: {dh})"
                elif mp2 - p2 >= 9: value_flag = f"🪤 TUZAK FAVORİ (2): Piyasa +%{mp2 - p2} şişirilmiş (Oran: {da})"
                p1 = round(p1 * (1.0 - mkt_w) + mp1 * mkt_w)
                p0 = round(p0 * (1.0 - mkt_w) + mp0 * mkt_w)
                p2 = max(1, 100 - p1 - p0)

        if mode == "Sürpriz Avcısı Modu":
            if p1 > p2:
                shift = round((p1 - p2) * 0.25)
                p1 = max(15, p1 - shift); p0 = min(45, p0 + round(shift * 0.55)); p2 = max(10, 100 - p1 - p0)
            elif p2 > p1:
                shift = round((p2 - p1) * 0.25)
                p2 = max(15, p2 - shift); p0 = min(45, p0 + round(shift * 0.55)); p1 = max(10, 100 - p2 - p0)
        elif mode == "Garantici Banko Mod":
            if p1 > p2:
                boost = round((100 - p1) * 0.18)
                p1 = min(82, p1 + boost); p0 = max(10, p0 - round(boost * 0.5)); p2 = max(5, 100 - p1 - p0)
            elif p2 > p1:
                boost = round((100 - p2) * 0.18)
                p2 = min(82, p2 + boost); p0 = max(10, p0 - round(boost * 0.5)); p1 = max(5, 100 - p2 - p0)

        reasons = [f"{h_st['league']} (#{h_st['rank']} vs #{a_st['rank']})", f"İç/Dış Puan: {h_home_ppg} ({h_rec_str}) vs {a_away_ppg} ({a_rec_str})", f"xG: {lam_h:.2f}-{lam_a:.2f} (Skor: {top_score})", f"Yenilmezlik (Son 5): {h_deep['unbeaten_5']}/5 vs {a_deep['unbeaten_5']}/5"]
        if dec_odds_str != "-": reasons.append(f"Oran: {dec_odds_str}")
        if value_flag: alerts.insert(0, value_flag)

        evidence = {
            "Lig & Sıralama": f"{h_st['league']} ({h_st['rank']}. sıra vs {a_st['rank']}. sıra)",
            "Motivasyon Durumu": f"Ev: {h_mot_lbl} | Dep: {a_mot_lbl}",
            "İkili Rekabet (H2H)": h2h_str,
            "İç/Dış Saha Serisi": f"Ev: {h_rec_str} ({h_home_ppg} puan/maç) | Dep: {a_rec_str} ({a_away_ppg} puan/maç)",
            "Son 5 Maç (Ev)": ", ".join(h_deep["recent_scores"]) or "-",
            "Son 5 Maç (Dep)": ", ".join(a_deep["recent_scores"]) or "-",
            "Savunma / Yenilmezlik": f"Ev CS:{h_deep['clean_sheets']}/5 (Yenilmez:{h_deep['unbeaten_5']}/5) | Dep CS:{a_deep['clean_sheets']}/5 (Yenilmez:{a_deep['unbeaten_5']}/5)",
            "Dinlenme Süresi": f"Ev: {h_deep['fatigue_days'] if h_deep['fatigue_days'] is not None else 'Normal'} gün | Dep: {a_deep['fatigue_days'] if a_deep['fatigue_days'] is not None else 'Normal'} gün",
            "Piyasa Oran Analizi": mkt_note,
        }
        scores = {"h_att": h_att, "a_att": a_att, "h_def": h_def, "a_def": a_def, "h_form": round(hf * 100), "a_form": round(af * 100), "h_venue": h_venue, "a_venue": a_venue}
        super_ok = (p1 >= 60 and h_deep["unbeaten_5"] >= 3 and h_st["ga_pg"] <= 1.25 and h2h_l == 0 and h_pen == 0) or (p2 >= 60 and a_deep["unbeaten_5"] >= 3 and a_st["ga_pg"] <= 1.25 and h2h_w == 0 and a_pen == 0)
    else:
        p1, p0, p2 = 42, 28, 30
        reasons, alerts, evidence = ["Canlı lig eşleşmesi sınırlı"], [], {"Durum": "Eşleşme bulunamadı"}
        scores = {"h_att": 50, "a_att": 50, "h_def": 50, "a_def": 50, "h_form": 50, "a_form": 50, "h_venue": 55, "a_venue": 45}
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
    if mode == "Sürpriz Avcısı Modu":
        ranked = sorted(range(len(results)), key=lambda i: (0 if results[i]["alerts"] else 1, results[i]["conf"]))
    elif mode == "Garantici Banko Mod":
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
        if r.get("is_super") and max_columns <= 64:
            continue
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
