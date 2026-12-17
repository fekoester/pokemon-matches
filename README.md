# Competitive Pokémon in 31.8 million battles

**English** | [日本語](README.ja.md)

What decides a Pokémon battle: the player's skill, the team, or luck? This repository answers that with every
public battle replay from [Pokémon Showdown](https://pokemonshowdown.com), 2020 to 2026.

![VGC 2025 Reg I: popular is not the same as strong](figures/species_gen9vgc2025regi.png)

## The data

**Pokémon Showdown** is a free, fan-made battle simulator in the browser. It copies the battle rules of the
official games of each generation, so players can battle without training Pokémon. These battles are on
Showdown, not inside the Nintendo games, but they follow the same rules.

| Generation | Games it simulates | Battles |
|---|---|---|
| Gen 1–5 | Red/Blue to Black 2/White 2 | 2.2M |
| Gen 6 | X/Y, Omega Ruby/Alpha Sapphire | 7.0M |
| Gen 7 | Sun/Moon, Ultra Sun/Ultra Moon | 7.3M |
| Gen 8 | Sword/Shield | 1.8M |
| Gen 9 | Scarlet/Violet | 12.7M |
| Pokémon Champions | the official VGC game from 2026 | 0.8M |

Main kinds of battle: **OU** and other singles tiers (rules set by the Smogon community), **Random Battle**
(random teams, so only play skill counts), **Doubles OU**, and **VGC**, the official tournament doubles rules.

34.7 million replays were downloaded; 31.8 million remain after removing bots (see below).

## Five findings

**1. A rating lead is worth less than you think.** The rating system assumes a 100-point lead wins 64% of
the time. In practice it wins 54–57%.

![Ratings vs win rate](figures/rating_calibration.png)

**2. Popular is not the same as strong.** At equal ratings, Zacian adds 13 points of win rate in VGC Reg I but
is on only 2% of teams. Incineroar is on 34% of teams and costs 3 points. *(Figure at the top.)*

**3. Singles has real rock-paper-scissors, VGC barely does.** In Gen 9 OU, 24% of the matchup structure is
cyclic (A beats B beats C beats A); in VGC Reg I only 4%.

![Gen 9 OU: who beats whom](figures/matchups_gen9ou.png)

**4. Luck explains more of the result than ratings do.** One extra critical hit raises the win rate by about 6
points in Gen 9 OU. In all nine formats tested, critical hits, misses and full paralysis explain more of who won than the
rating gap does.

![Luck vs skill](figures/luck_vs_skill.png)

**5. Players don't follow last month's winners.** Pokémon that won more this month are not used more next
month. The metagame changes through new rules and bans:

![VGC month by month](figures/meta_vgc.png)

## Bots

In the first version, Hatterene looked very weak in Pokémon Champions (−11 points). The cause was 11 bot
accounts that played 85–130 battles a day with a Hatterene team and kept losing. All results above leave out
accounts that play 500+ battles at 50+ a day on average: 2,755 accounts, 4.4% of all battles
([figure](figures/bots_by_format.png)).

## More figures

| Topic | Figures |
|---|---|
| Strong vs popular | [Gen 9 OU](figures/species_gen9ou.png), [VGC Reg I](figures/species_gen9vgc2025regi.png), [Champions M-B](figures/species_gen9championsvgc2026regmb.png) |
| Who beats whom | [Gen 9 OU](figures/matchups_gen9ou.png), [VGC Reg I](figures/matchups_gen9vgc2025regi.png), [Champions M-B](figures/matchups_gen9championsvgc2026regmb.png) |
| Rock-paper-scissors maps | [Gen 9 OU](figures/discgame_gen9ou.png), [VGC Reg I](figures/discgame_gen9vgc2025regi.png), [Champions M-B](figures/discgame_gen9championsvgc2026regmb.png) |
| Ratings | [win rate vs rating gap](figures/rating_calibration.png), [Elo K-factor](figures/elo_k.png) |
| Luck | [critical hits](figures/luck_crits.png), [luck vs skill](figures/luck_vs_skill.png) |
| Metagame | [Gen 9 OU by month](figures/meta_gen9ou.png), [VGC by month](figures/meta_vgc.png), [usage vs win rate](figures/replicator.png) |

All figures in Japanese: [`figures/ja/`](figures/ja). Numbers behind them: [`results/`](results).

<details>
<summary><b>Methods (the math)</b></summary>

- **Ratings.** Per format, `P(win) = σ(α + β Δr)`. Elo assumes `β = ln10/400`; the fitted β is 0.3–0.5 of that.
  Ratings are noisy estimates of skill: with K = 40 the stationary Elo noise is `σ² ≈ K/(8c)`, `c = ln10/1600`,
  about 60 points, and noise in the predictor flattens the curve. Fitted K: 50 below 1300, 40 above.
- **Species strength.** `logit P = α + β Δr/100 + Σ_s θ_s (x₁ₛ − x₂ₛ)`, L2-penalised, θ centred on the
  usage-weighted average team slot (only differences are identified, teams have fixed size). Formats with team
  preview only.
- **Ranking vs cycles.** Pairwise effects `A_ab = θ_a − θ_b + γ_ab` for the 30 most used species, split by a
  Fisher-weighted Hodge decomposition into a gradient `f_a − f_b` and a cyclic part. The cyclic share expected
  from pure noise, `(pairs − K + 1)` in Fisher units, is reported separately (Gen 9 OU 6%, VGC I 1%, Champions
  M-B 18%). The cyclic part's real Schur form gives the *disc game* maps (Balduzzi et al., 2019).
- **Luck.** McFadden pseudo-R² of the rating gap alone vs rating gap + crits, misses and full paralysis. Luck is
  measured after the battle and ratings before it, so this compares information, not causes.
- **Metagame response.** Replicator test `log(u_{t+1}/u_t) = η (w_t − 0.5) + month effect`: η = −0.07 ± 0.18
  (Gen 9 OU), −0.04 ± 0.12 (National Dex), −0.20 ± 0.10 (Doubles OU).
- **Bias.** Public replays are battles players chose to save; 25–47% end in a forfeit.

</details>

<details>
<summary><b>Sources and how to reproduce</b></summary>

| Source | What |
|---|---|
| [HolidayOugi/pokemon-showdown-replays](https://huggingface.co/datasets/HolidayOugi/pokemon-showdown-replays) | 34.7M Showdown replays with full logs and ratings (73 GB) |
| [Smogon usage stats](https://www.smogon.com/stats/) | Monthly usage since 2014 (~48 GB, downloaded, not yet used) |
| [metamon](https://huggingface.co/datasets/jakegrigsby/metamon-raw-replays), [PokéChamp](https://huggingface.co/datasets/milkkarten/pokechamp), [VGC battle logs](https://huggingface.co/datasets/cameronangliss/vgc-battle-logs) | Other replay sets (downloaded, not yet used) |
| [PokeAPI](https://github.com/PokeAPI/pokeapi) | Japanese Pokémon names for the Japanese figures |

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./fetch_hf_all.sh        # Hugging Face datasets (~230 GB)
./run_all.sh             # battle tables, every analysis, English and Japanese figures
```

`build.py` turns each battle log into one table row. `analysis/` has one script per topic (`accounts`,
`ratings`, `species`, `matchups`, `luck`, `metagame`) and `translate.py` for the Japanese figures.

</details>

## License

Code: MIT. Figures and results: CC BY 4.0. Not affiliated with Pokémon Showdown, Smogon, Nintendo, Game Freak or
The Pokémon Company. Thanks to the Showdown team for keeping replays public and to HolidayOugi for collecting them.
