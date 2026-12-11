import math
from data_engine import normalize_name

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

def calc_real_form(form_str, recent_scores):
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

def rec_to_ppg(rec_str, fallback_ppg):
    parts = str(rec_str or "").split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        w, d, l = int(parts[0]), int(parts[1]), int(parts[2])
        if w + d + l > 0:
            return round((w * 3 + d) / (w + d + l), 2)
    return fallback_ppg

def ml_to_prob_and_dec(ml):
    try:
        v = float(ml)
        if v == 0:
            return None, None
        return (100.0 / (v + 100.0), round(1.0 + (v / 100.0), 2)) if v > 0 else (abs(v) / (abs(v) + 100.0), round(1.0 + (100.0 / abs(v)), 2))
    except Exception:
        return None, None

def motivation_factor(rank, total_teams):
    if rank <= 4:
        return 1.06, "Şampiyonluk / Avrupa Hattı"
    if total_teams >= 14 and rank >= total_teams - 3:
        return 1.05, "Küme Düşme Hattı Direnci"
    return 1.00, "Orta Sıra"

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

def apply_mkt_and_mode(p1, p0, p2, mkt, mkt_w, mode):
    mkt_note, dec_odds_str, value_flag = "Piyasa oranı bu karşılaşma için henüz açılmamış", "-", None
    if mkt:
        mh, dh = ml_to_prob_and_dec(mkt.get("h_ml"))
        md, dd = ml_to_prob_and_dec(mkt.get("d_ml"))
        ma, da = ml_to_prob_and_dec(mkt.get("a_ml"))
        if mh and md and ma:
            s_m = mh + md + ma
            mp1, mp0, mp2 = round((mh / s_m) * 100), round((md / s_m) * 100), round((ma / s_m) * 100)
            dec_odds_str = f"1: {dh} | 0: {dd} | 2: {da}"
            mkt_note = f"{mkt.get('provider')} ({dec_odds_str}) → Örtük: 1:%{mp1} | 0:%{mp0} | 2:%{mp2}"
            if p1 - mp1 >= 7:
                value_flag = f"💎 VALUE (1): Model piyasadan +%{p1 - mp1} önde (Oran: {dh})"
            elif p2 - mp2 >= 7:
                value_flag = f"💎 VALUE (2): Model piyasadan +%{p2 - mp2} önde (Oran: {da})"
            elif p0 - mp0 >= 7:
                value_flag = f"💎 VALUE (0): Beraberlik +%{p0 - mp0} değer taşıyor (Oran: {dd})"
            elif mp1 - p1 >= 9:
                value_flag = f"🪤 TUZAK FAVORİ (1): Piyasa +%{mp1 - p1} şişirilmiş (Oran: {dh})"
            elif mp2 - p2 >= 9:
                value_flag = f"🪤 TUZAK FAVORİ (2): Piyasa +%{mp2 - p2} şişirilmiş (Oran: {da})"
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
    return p1, p0, p2, mkt_note, dec_odds_str, value_flag
