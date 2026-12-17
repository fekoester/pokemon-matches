"""Japanese text for the figures (used by translate.py). Pokémon names come from names_ja.py."""
import re

# --- format names -----------------------------------------------------------------------------------------------
TIER = {"OU": "OU", "Random Battle": "ランダムバトル", "Doubles OU": "ダブルOU", "National Dex": "全国図鑑OU",
        "Ubers": "Ubers", "UU": "UU", "RU": "RU", "NU": "NU", "PU": "PU", "1v1": "1vs1", "Monotype": "モノタイプ"}


def fmt_ja(s):
    """Display name of a format, e.g. 'Gen 9 OU', 'VGC 2025 Reg I', 'Champions VGC Reg M-B'."""
    if s == "VGC, all Gen 9 regulations":
        return "VGC(第9世代の全レギュレーション)"
    m = re.fullmatch(r"Champions VGC (?:Reg )?(M-\w)", s)
    if m:
        return f"ポケモンチャンピオンズ VGC レギュレーション{m[1]}"
    m = re.fullmatch(r"VGC (\d{4}) Reg (\w)", s)
    if m:
        return f"VGC{m[1]} レギュレーション{m[2]}"
    m = re.fullmatch(r"Gen (\d) (.+)", s)
    if m:
        return f"第{m[1]}世代 {TIER.get(m[2], m[2])}"
    return s


FORMAT_ID = [  # Showdown format ids as they appear in the bots chart (longest first)
    ("championsvgc2026reg", lambda r: f"チャンピオンズVGC {r.upper()[0]}-{r.upper()[1:]}"),
    ("randomdoublesbattle", "ランダムダブル"), ("randombattle", "ランダムバトル"), ("nationaldex", "全国図鑑OU"),
    ("doublesou", "ダブルOU"), ("monotype", "モノタイプ"), ("ubers", "Ubers"), ("1v1", "1vs1"),
    ("vgc", lambda r: f"VGC{r}"), ("ou", "OU"), ("uu", "UU"), ("ru", "RU"), ("nu", "NU"), ("pu", "PU"), ("lc", "LC"),
]


def fmtid_ja(fid):
    m = re.fullmatch(r"gen(\d)(.+)", fid)
    if not m:
        return None
    gen, rest = m[1], m[2]
    for key, rep in FORMAT_ID:
        if rest.startswith(key):
            tail = rest[len(key):]
            if callable(rep):
                return f"第{gen}世代 {rep(tail)}"
            if not tail:
                return f"第{gen}世代 {rep}"
    return None


# --- whole strings ----------------------------------------------------------------------------------------------
EXACT = {
    # bots
    "Bots are concentrated in a few formats": "ボットは一部のルールに集中している",
    "Bot-like: at least 500 battles and on average at least 50 per active day. Formats with at least 200k sides.":
        "ボット判定:通算500戦以上、かつ活動した日に平均50戦以上。延べ参加数20万以上のルールのみ。",
    "share of battle sides played by bot-like accounts (%)": "ボットらしきアカウントによる対戦参加の割合(%)",
    # species
    "usage: share of teams with this species (log scale)": "採用率:そのポケモンを入れたチームの割合(対数目盛)",
    "win-rate effect at equal ratings (percentage points)": "同じレート同士での勝率への効果(ポイント)",
    "different from average (95%)": "平均と有意に異なる(95%)",
    "not distinguishable from average (95%)": "平均と区別できない(95%)",
    # matchups
    "opponent has …": "相手のチームに…",
    "team has …": "自分のチームに…",
    "win-rate edge of the row species (percentage points)": "行のポケモン側の勝率の上乗せ(ポイント)",
    "beats": "に勝つ",
    "Each species beats those counter-clockwise from it (within 180°); edge = area of the triangle with the centre.":
        "各ポケモンは反時計回り180°以内にいる相手に勝つ。有利の大きさ=中心と2匹が作る三角形の面積。",
    # ratings
    "Showdown ratings are less predictive than Elo assumes": "Showdownのレートは、イロレーティングの想定ほど勝敗を当てない",
    "Elo expectation": "イロレーティングの期待値",
    "rating difference (own − opponent), Elo points": "レート差(自分 − 相手)",
    "win rate (%)": "勝率(%)",
    "Elo K-factor implied by the rating changes": "レートの増減から逆算したK値",
    "fitted K (gain = K·(S − E))": "推定K値(増減 = K·(S − E))",
    "rating before the battle": "対戦前のレート",
    # luck
    "One extra critical hit is worth a lot": "急所が1回多いだけで勝率は大きく動く",
    "critical hits landed minus received in the battle": "その対戦で当てた急所の数 − 受けた急所の数",
    "The dice explain more than the ratings": "勝敗はレートより運でよく説明できる",
    "share of outcome information explained (McFadden pseudo-R²)": "勝敗の説明力(McFaddenの疑似決定係数 R²)",
    "rating difference": "レート差のみ",
    "+ crits, misses, full paralysis": "+ 急所・技の外れ・まひで動けず",
    # metagame
    "share of teams (%)": "採用率(%)",
    "Usage does not chase last month’s win rate": "採用率は先月の勝率を追いかけない",
    "Each point: one twelfth of species-months; usage ≥ 1% in both months; month effects removed.":
        "各点:ポケモン×月の組を12等分した区間の平均。両月とも採用率1%以上。月ごとの効果は除去済み。",
    "rating-adjusted win-rate edge this month (points, relative to the month's average)":
        "今月のレート補正済み勝率(その月の平均との差、ポイント)",
    "usage growth next month (% change, log)": "翌月の採用率の伸び(変化率%、対数目盛)",
}

NUM = r"([\d,.]+)"
PATTERNS = [
    (r"(.+): popular is not the same as strong", lambda m: f"{fmt_ja(m[1])}：よく使われる ≠ 強い"),
    (NUM + r" rated battles, last 12 months; species on at least 1% of teams; bars: 95% CI",
     lambda m: f"レート戦 {m[1]} 試合(直近12か月)。採用率1%以上のポケモン。エラーバーは95%信頼区間"),
    (r"(.+): who beats whom \((\d+)% ranking, (\d+)% cycles\)",
     lambda m: f"{fmt_ja(m[1])}：相性表(強さの序列 {m[2]}%、じゃんけん構造 {m[3]}%)"),
    (r"30 most used species, sorted by transitive strength; rating-corrected; " + NUM + " battles",
     lambda m: f"採用率上位30匹を総合的な強さの順に並べた。レート補正済み。{m[1]} 試合"),
    (r"(.+): the strongest rock-paper-scissors cycle", lambda m: f"{fmt_ja(m[1])}：最も強いじゃんけん構造"),
    (r"Ranking removed; shows the cyclic part only\. This disc carries (\d+)% of it\.",
     lambda m: f"強さの序列を取り除き、じゃんけん構造だけを表示。この平面がその{m[1]}%を占める。"),
    (r"(.+): 100 pts = (\d+)%", lambda m: f"{fmt_ja(m[1])}：100点差 = {m[2]}%"),
    (r"(.+): the metagame month by month", lambda m: f"{fmt_ja(m[1])}：月ごとの環境の移り変わり"),
    (r"35 most used species, in order of arrival \(usage-weighted mean month\); months with at least 500 replays"
     r"(; letters: most played regulation)?",
     lambda m: "採用率上位35匹を登場順に並べた(採用率で重み付けした平均の月)。リプレイ500件以上の月のみ"
               + ("。英字:その月に最も遊ばれたレギュレーション" if m[1] else "")),
    (r"(.+): η = (.+)", lambda m: f"{fmt_ja(m[1])}：η = {m[2]}"),
    (r"[A-Z] '\d\d", r"\g<0>"),  # VGC regulation labels stay as they are
    (r"gen\d\w+", lambda m: fmtid_ja(m[0]) or m[0]),
]

# short labels: format names in legends
WORDS = {s: fmt_ja(s) for s in ["Gen 9 OU", "Gen 9 Random Battle", "VGC 2025 Reg I", "Champions VGC M-B",
                                "Gen 1 OU", "Gen 3 OU", "Gen 7 Random Battle", "Gen 9 Doubles OU", "Gen 9 National Dex"]}
WORDS["Champions VGC M-B"] = "チャンピオンズ VGC M-B"
