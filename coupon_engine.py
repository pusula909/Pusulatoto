def _build_single_coupon(results, max_columns, ranked):
    choices = [[r["pick"].split("-")[0]] for r in results]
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

def build_dual_coupons(results, max_columns, mode="Dengeli VIP Mod"):
    if mode == "Sürpriz Avcısı Modu":
        rank_main = sorted(range(len(results)), key=lambda i: (0 if results[i]["alerts"] else 1, results[i]["conf"]))
    elif mode == "Garantici Banko Mod":
        rank_main = sorted(range(len(results)), key=lambda i: results[i]["conf"])
    else:
        rank_main = sorted(range(len(results)), key=lambda i: results[i]["conf"] - (6 if results[i]["alerts"] else 0))

    rank_guard = sorted(range(len(results)), key=lambda i: (0 if results[i]["alerts"] else 1, -results[i]["p0"], results[i]["conf"]))
    main_cp = _build_single_coupon(results, max_columns, rank_main)
    guard_cp = _build_single_coupon(results, max_columns, rank_guard)
    return main_cp, guard_cp
