# Competitive Pokémon: 34.7 million Showdown battles

English | [日本語](README.ja.md)

What do 34.7 million public battles on [Pokémon Showdown](https://pokemonshowdown.com) tell us about
competitive Pokémon? How much does a rating gap matter, which Pokémon win more than their players' ratings
predict, whether the metagame is a ranking or rock-paper-scissors, how much of a battle the dice decide, and how
the metagame moves month by month. Formats: Smogon singles (OU and the other tiers, every generation),
Random Battles, Doubles OU, National Dex, and VGC including the 2026 Pokémon Champions regulations.

![Gen 9 OU: who beats whom](figures/matchups_gen9ou.png)

This project is not affiliated with Pokémon Showdown, Smogon, Nintendo, Game Freak or The Pokémon Company.
Thanks to the Showdown team for keeping replays public, and to
[HolidayOugi](https://huggingface.co/datasets/HolidayOugi/pokemon-showdown-replays) for collecting them.

## Findings

### 1. A rating gap is worth less than Elo says
![Rating calibration](figures/rating_calibration.png)

Fitting `P(win) = sigmoid(alpha + beta * (r1 - r2))` per format. Elo assumes 100 points = 64%.

| Format | 100 rating points = | beta / Elo slope |
|---|---|---|
| Gen 9 OU | 57% | 0.46 |
| VGC 2025 Reg I | 57% | 0.49 |
| Gen 9 Random Battle | 54% | 0.29 |
| Champions VGC 2026 Reg M-B | 55% | 0.38 |
| Gen 5 Random Battle | 51% | 0.10 |

Ratings are noisy estimates of skill, and noise in the predictor flattens the curve. As a rough estimate, with
K = 40 the stationary Elo noise is sigma^2 ~ K/(8c) with c = ln10/1600, about 60 points, so at matched ratings
the true skill gaps are small. The K-factor fitted from the rating changes is **50 below 1300 and 40 above** in
the Gen 9 formats (older ladders differ, e.g. Gen 5 Random Battle) ([elo_k.png](figures/elo_k.png)). Player 1 wins 49.6% to 50.2%: no seat bias in the saved replays.

### 2. Popular is not the same as strong
![VGC 2025 Reg I: usage vs strength](figures/species_gen9vgc2025regi.png)

Win-rate effect of having a species on the team, at equal ratings, against how often it is used. Model:
`logit P = alpha + beta*dr + sum_s theta_s (x1_s - x2_s)`, one theta per species, zero = the average team slot.

- **VGC 2025 Reg I:** the restricted legendaries are used a lot and strong (Calyrex-Ice and -Shadow, Kyogre,
  Lunala, Miraidon: about +5 points each). Zacian (+13) and Zamazenta (+10) are strong but rare. The most used
  Pokémon, **Incineroar (34% of teams), is −3.4 points**; Urshifu-Rapid-Strike −7.
- **Gen 9 OU** ([figure](figures/species_gen9ou.png)) is balanced: effects within about ±3 points. Iron Treads,
  Raging Bolt and Zamazenta are the strongest; Gliscor (−3.2) and Toxapex (−2.5) the weakest.
- **Champions VGC M-B** ([figure](figures/species_gen9championsvgc2026regmb.png)): once bots are removed the
  effects are small: Zoroark-Hisui +5, Camerupt +5 and Tsareena +4 among rarer picks, Floette-Eternal +3 at 10% usage;
  Dragapult, Meowscarada, Kangaskhan and Sceptile about −4; the 25% staples (Incineroar, Garchomp, Whimsicott) −2. With the bots in, Hatterene looked like
  −11 points: see [Bots](#bots-and-the-hatterene-lesson).

Only formats with team preview: without it, the loser reveals more of their team than the winner.

### 3. Ranking or rock-paper-scissors?
Pairwise matchups of the 30 most used species (figure at the top), corrected for ratings and individual
strength, split by a weighted Hodge decomposition into a ranking part (a gradient, `f_a − f_b`) and a cyclic part.
Under pure noise the cyclic part would be about (pairs − K + 1) in Fisher-weighted units; that is subtracted.

| Format | Ranking | Cycles | of which noise |
|---|---|---|---|
| Gen 9 OU | 76% | **24%** | 6% |
| Champions VGC M-B | 71% | 29% | 18% |
| VGC 2025 Reg I | 96% | 4% | 1% |

![Gen 9 OU disc game](figures/discgame_gen9ou.png)

The cyclic part as a *disc game* (Balduzzi et al., 2019): the real Schur form of the cyclic matrix gives each
species a point in the plane, and a beats b when b lies counter-clockwise from a, by the area of the triangle
with the centre. In Gen 9 OU this disc carries 30% of the cycles. Champions M-B has fewer battles per pair, so much of its cyclic part is noise. VGC discs:
[Reg I](figures/discgame_gen9vgc2025regi.png), [Champions M-B](figures/discgame_gen9championsvgc2026regmb.png).

### 4. Skill or dice?
![Win rate by net critical hits](figures/luck_crits.png)

One critical hit more than the opponent is worth about **+6 points** of win rate in Gen 9 OU and Random Battle,
+4 in VGC Reg I and +11 in Champions VGC. Across nine formats, crits, misses and full paralysis explain several
times more of the outcome than the rating gap does:

![Skill vs dice](figures/luck_vs_skill.png)

Caveats: matchmaking pairs similar ratings, so the rating gap is small by design; misses and paralysis also
reflect choices (inaccurate moves, paralysing the opponent); crits are the cleanest luck measure.

### 5. How the metagame moves
![Gen 9 OU month by month](figures/meta_gen9ou.png)

Share of teams per species and month, in order of arrival. Bans and new Pokémon are sharp edges (Roaring Moon's
ban in 2025). VGC across all Gen 9 regulations: [meta_vgc.png](figures/meta_vgc.png).

**Usage does not chase last month's win rate.** Fitting the replicator equation
`log(u_{t+1}/u_t) = eta * (w_t − 0.5) + month effect` gives eta = −0.07 ± 0.18 (Gen 9 OU), −0.04 ± 0.12
(National Dex), −0.20 ± 0.10 (Doubles OU) ([figure](figures/replicator.png)). Monthly win rates are noisy, which
pulls eta towards zero, so a small real response could hide; a large one would show.

## Bots and the Hatterene lesson
![Bot share by format](figures/bots_by_format.png)

The first version of this analysis had Hatterene at **−11 points** in Champions VGC M-B, with a raw win rate of 31%.
Eleven accounts of the same naming pattern played 20,128 of its 25,783 games: each 85 to 130 battles a day, always
with one of two teams, winning 11% to 37%, with ratings stuck at the 1000 floor. Elo cannot go below the floor,
so the rating correction treats them as ordinary 1000-rated players, and their losses were blamed on their team.

Bot-like accounts are flagged by volume: at least 500 battles and on average at least 50 per active day
(about 8 hours of VGC, every day). That is **2,755 of 6.85 million accounts, playing 4.4% of all battle sides**,
but 30% in Champions VGC M-B, 21% in Gen 4 OU (likely AI research agents on the old-generation ladders) and 17% in
Champions M-C. **All results here leave their battles out** (31.8M battles remain); set `POKEMON_KEEP_BOTS=1` to
keep them. Removing them changed Champions M-B a lot (two thirds of its rated battles involved a bot; Hatterene
dropped below the usage cut-off, and 100 rating points went from 61% to 55%) and the other formats very little.

## Data

| Source | What | Size |
|---|---|---|
| [HolidayOugi/pokemon-showdown-replays](https://huggingface.co/datasets/HolidayOugi/pokemon-showdown-replays) | 34.7M public Showdown replays, all formats, mostly July 2020 to December 2026 (full battle logs, ratings) | 73 GB parquet |
| [Smogon usage stats](https://www.smogon.com/stats/) | Monthly usage, sets, teammates, checks and counters, Nov 2014 to now | ~48 GB raw |
| metamon ([raw](https://huggingface.co/datasets/jakegrigsby/metamon-raw-replays), [parsed](https://huggingface.co/datasets/jakegrigsby/metamon-parsed-replays), usage stats, teams), [PokéChamp](https://huggingface.co/datasets/milkkarten/pokechamp) and its [merged set](https://huggingface.co/datasets/milkkarten/pokemon-showdown-replays-merged), [VGC battle logs](https://huggingface.co/datasets/cameronangliss/vgc-battle-logs) | Other replay collections and reinforcement-learning trajectories (downloaded, not yet used) | ~85 GB |

Selection bias: public replays are the battles players chose to save, plus a few forced public by a name prefix
(3.6% in Gen 9 OU). Forfeits end 25% to 47% of saved battles depending on format. The Smogon stats cover every
rated ladder battle and are the unbiased aggregate.

## Reproduce

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./fetch_hf_all.sh                       # all Hugging Face datasets (~230 GB); see the script to pick a subset
python3 download_smogon.py survey && python3 download_smogon.py fetch --workers 4   # Smogon stats (~a day)
./run_all.sh                            # battle tables (~30 min on 8 cores) and every analysis and figure
```

| File | What it does |
|---|---|
| `build.py` | Parses every battle log into `data/tables/battles/*.parquet`: players, ratings before and after, winner, how it ended, teams, Pokémon brought, leads, crits, misses, full paralysis |
| `analysis/accounts.py` | Flags bot-like accounts (volume per active day); all other analyses leave their battles out |
| `analysis/ratings.py` | Rating calibration, Elo K-factor, seat bias; `results/formats.csv` lists all 203 formats |
| `analysis/species.py` | Rating-corrected species strength vs usage |
| `analysis/matchups.py` | Matchup matrix, Hodge decomposition, disc games |
| `analysis/luck.py` | Crits, misses and full paralysis vs rating |
| `analysis/metagame.py` | Monthly usage heatmaps and the replicator test |
| `analysis/translate.py` | Redraws every figure in Japanese (`figures/ja/`); Pokémon names from PokeAPI (`names_ja.py`), other text from `text_ja.py` |

## License

Code: MIT. Figures in `figures/` and numbers in `results/`: CC BY 4.0, with a link back to this repository.
Pokémon and all related names are trademarks of Nintendo, Game Freak and Creatures.
