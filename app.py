import math
from data_engine import normalize_name, fetch_team_deep_metrics

def match_team(team_name, db):
    norm = normalize_name(team_name)
    if norm in db:
        return db[norm]
    for k, v in db.items():
        if norm and len(norm) >= 4 and (norm in k or k in norm):
            return v
    return None

def match_odds(h_name, a_name, h_st, a_st, odds_map):
    if h_st and a_st:
        by_id = odds_map.get((h_st["id"], a_st["id"]))
        if by_id:
            return by_id
        by_db_name = odds_map.get((normalize_name(h_st["name"]), normalize_name(a_st["name"])))
        if by_db_name:
            return by_db_name
    nh, na = normalize_name(h_name), normalize_name(a_name)
    if (nh, na) in odds_map:
        return odds_map[(nh, na)]
    for (kh, ka), val in odds_map.items():
        if nh and na and len(nh) >= 4 and len(na) >= 4:
            if (nh in kh or kh in nh) and (na in ka or ka in na):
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
                pts += 3 if mg > og else (1 if mg == og else 0)
                cnt += 1
        if cnt > 0:
            return pts / (cnt * 3)
    return 0.5

def _rec_to_ppg(rec_str, fallback_ppg):
    if not rec_str or "-" not in str(rec_str):
        return fallback_ppg
    parts = str(rec_str).split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        w, d, l = int(parts[0]), int(parts[1]), int(parts[2])
        gp = w + d + l
        if gp > 0:
            return round((w * 3 + d) / gp, 2)
    return fallback_ppg

def _ml_to_prob_and_dec(ml):
    if ml is None:
        return None, None
    try:
        v = float(ml)
        if v == 0:
            return None, None
        if v > 0:
            dec = round(1.0 + (v / 100.0), 2)
            prob = 100.0 / (v + 100.0)
        else:
            dec = round(1.0 + (100.0 / abs(v)), 2)
            prob = abs(v) / (abs(v) + 100.0)
        return prob, dec
    except Exception:
        return None, None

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
