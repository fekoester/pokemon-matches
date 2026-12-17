# 3,180万試合で見るポケモン対戦

[English](README.md) | **日本語**

ポケモン対戦の勝敗を決めるのは、プレイヤーの腕か、チームか、運か。[Pokémon Showdown](https://pokemonshowdown.com) で
公開された2020〜2026年のすべての対戦リプレイを使って調べました。

![VGC2025 レギュレーションI:よく使われる ≠ 強い](figures/ja/species_gen9vgc2025regi.png)

## データ

**Pokémon Showdown** は、ファンが作った無料のブラウザ用対戦シミュレーターです。各世代の本編ゲームのバトルのルールを
再現していて、育成なしですぐに対戦できます。Switch などの本編ゲーム内の対戦ではありませんが、同じルールで戦われた対戦です。

| 世代 | 再現している本編ゲーム | 試合数 |
|---|---|---|
| 第1〜5世代 | 赤・緑 〜 ブラック2・ホワイト2 | 223万 |
| 第6世代 | X・Y、オメガルビー・アルファサファイア | 702万 |
| 第7世代 | サン・ムーン、ウルトラサン・ウルトラムーン | 729万 |
| 第8世代 | ソード・シールド | 184万 |
| 第9世代 | スカーレット・バイオレット | 1,269万 |
| ポケモンチャンピオンズ | 2026年からの公式大会(VGC)用ゲーム | 76万 |

主なルール:**OU** などのシングル階級(英語圏の対戦コミュニティ Smogon が決めるルール)、**ランダムバトル**
(チームが自動で配られ、腕だけの勝負)、**ダブルOU**、そして公式大会のダブルバトルルール **VGC**。

ダウンロードしたリプレイは3,470万件。ボット(下記)を除くと3,180万試合です。

## 5つの発見

**1. レート差は思ったほど効かない。** レートの仕組みは「100点上なら64%勝つ」と想定していますが、実際は54〜57%でした。

![レート差と勝率](figures/ja/rating_calibration.png)

**2. よく使われる ≠ 強い。** 同じレート同士で比べると、VGC レギュレーションI のザシアンは勝率を13ポイント上げるのに
採用率はわずか2%。採用率34%のガオガエンは逆に3ポイント下げます。(一番上の図)

**3. シングルには本物の「じゃんけん」がある。VGC にはほとんどない。** 第9世代 OU では相性構造の24%が
循環(AはBに、BはCに、CはAに勝つ)ですが、VGC レギュレーションI では4%だけです。

![第9世代 OU:相性表](figures/ja/matchups_gen9ou.png)

**4. 勝敗はレートより運でよく説明できる。** 急所を相手より1回多く出すと、第9世代 OU では勝率が約6ポイント上がります。
調べた9ルールすべてで、急所・技の外れ・まひの方がレート差より勝敗をよく説明しました。

![運と実力](figures/ja/luck_vs_skill.png)

**5. プレイヤーは先月の勝ち組を追いかけない。** 今月よく勝ったポケモンが、翌月に増えるわけではありません。
環境はルール変更や禁止で動きます。

![VGC の月ごとの環境](figures/ja/meta_vgc.png)

## ボット

最初の分析では、ポケモンチャンピオンズでブリムオンがとても弱く見えました(−11ポイント)。原因は、ブリムオン入りのチームで
1日85〜130戦して負け続ける11のボットアカウントでした。上の結果はすべて、通算500戦以上かつ1日平均50戦以上のアカウント
(2,755件、全対戦の4.4%)を除いています([図](figures/ja/bots_by_format.png))。

## ほかの図

| テーマ | 図 |
|---|---|
| 強さと採用率 | [第9世代 OU](figures/ja/species_gen9ou.png)、[VGC レギュレーションI](figures/ja/species_gen9vgc2025regi.png)、[チャンピオンズ M-B](figures/ja/species_gen9championsvgc2026regmb.png) |
| 相性表 | [第9世代 OU](figures/ja/matchups_gen9ou.png)、[VGC レギュレーションI](figures/ja/matchups_gen9vgc2025regi.png)、[チャンピオンズ M-B](figures/ja/matchups_gen9championsvgc2026regmb.png) |
| じゃんけんの地図 | [第9世代 OU](figures/ja/discgame_gen9ou.png)、[VGC レギュレーションI](figures/ja/discgame_gen9vgc2025regi.png)、[チャンピオンズ M-B](figures/ja/discgame_gen9championsvgc2026regmb.png) |
| レート | [レート差と勝率](figures/ja/rating_calibration.png)、[K値](figures/ja/elo_k.png) |
| 運 | [急所](figures/ja/luck_crits.png)、[運と実力](figures/ja/luck_vs_skill.png) |
| 環境 | [第9世代 OU の月ごとの推移](figures/ja/meta_gen9ou.png)、[VGC の月ごとの推移](figures/ja/meta_vgc.png)、[採用率と勝率](figures/ja/replicator.png) |

英語版の図:[`figures/`](figures)。数値:[`results/`](results)。

<details>
<summary><b>方法(数式)</b></summary>

- **レート。** ルールごとに `P(勝ち) = σ(α + β Δr)` を当てはめます。イロレーティングは `β = ln10/400` を想定しますが、
  推定値はその0.3〜0.5倍。レートは実力の推定値なので揺れがあり、K = 40 なら定常状態の揺れは `σ² ≈ K/(8c)`、
  `c = ln10/1600` で約60点。説明変数のノイズが傾きを小さくします。推定K値は1300未満で50、それ以上で40。
- **ポケモンの強さ。** `logit P = α + β Δr/100 + Σ_s θ_s (x₁ₛ − x₂ₛ)`(L2正則化)。チームの匹数は一定なので差だけが決まり、
  θ は採用率で重み付けした平均的な1枠を0とします。見せ合いのあるルールのみ。
- **序列とじゃんけん。** 採用率上位30匹の対面効果 `A_ab = θ_a − θ_b + γ_ab` を、Fisher 情報で重み付けした Hodge 分解で
  勾配成分 `f_a − f_b`(序列)と循環成分に分けます。純粋なノイズで生じる循環成分 `(ペア数 − K + 1)` は別に示します
  (第9世代 OU 6%、VGC I 1%、チャンピオンズ M-B 18%)。循環成分の実 Schur 分解から「じゃんけんの地図」を描きます
  (Balduzzi ほか 2019 の disc game)。
- **運。** レート差だけのモデルと、急所・技の外れ・まひを加えたモデルの McFadden 疑似 R² を比べます。運は対戦の後、
  レートは対戦の前に分かる量なので、比べているのは情報量で、因果ではありません。
- **環境の反応。** レプリケーター方程式 `log(u_{t+1}/u_t) = η (w_t − 0.5) + 月の効果`:η = −0.07 ± 0.18(第9世代 OU)、
  −0.04 ± 0.12(全国図鑑 OU)、−0.20 ± 0.10(ダブルOU)。
- **偏り。** 公開リプレイはプレイヤーが保存を選んだ試合で、25〜47%は降参で終わっています。

</details>

<details>
<summary><b>データの出典と再現方法</b></summary>

| 出典 | 内容 |
|---|---|
| [HolidayOugi/pokemon-showdown-replays](https://huggingface.co/datasets/HolidayOugi/pokemon-showdown-replays) | Showdown のリプレイ3,470万件(全ログとレート付き、73 GB) |
| [Smogon 使用率統計](https://www.smogon.com/stats/) | 2014年からの月ごとの使用率(約48 GB、ダウンロード済み・未使用) |
| [metamon](https://huggingface.co/datasets/jakegrigsby/metamon-raw-replays)、[PokéChamp](https://huggingface.co/datasets/milkkarten/pokechamp)、[VGC battle logs](https://huggingface.co/datasets/cameronangliss/vgc-battle-logs) | ほかのリプレイ集(ダウンロード済み・未使用) |
| [PokeAPI](https://github.com/PokeAPI/pokeapi) | 日本語版の図のポケモン名 |

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./fetch_hf_all.sh        # Hugging Face のデータ(約230 GB)
./run_all.sh             # 対戦表、すべての分析、英語と日本語の図
```

`build.py` は対戦ログ1件を表の1行にします。`analysis/` にはテーマごとのスクリプト(`accounts`、`ratings`、`species`、
`matchups`、`luck`、`metagame`)と、日本語の図を作る `translate.py` があります。

</details>

## ライセンス

コードは MIT、図と結果は CC BY 4.0。Pokémon Showdown、Smogon、任天堂、ゲームフリーク、株式会社ポケモンとは関係ありません。
リプレイを公開している Showdown チームと、それを集めた HolidayOugi に感謝します。
