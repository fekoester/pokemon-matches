"""Japanese Pokémon names for Showdown species names, from the PokeAPI tables in data/ref/pokeapi.

Download once:
    for f in pokemon_species_names pokemon_form_names pokemon_forms pokemon pokemon_species; do
      curl -sSfL -o data/ref/pokeapi/$f.csv https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/$f.csv
    done
"""
import csv
import os
import re
import unicodedata

from common import DATA

REF = os.path.join(DATA, "ref", "pokeapi")
JA = "1"  # ja-Hrkt: katakana names as printed in the Japanese games


def _rows(name):
    with open(os.path.join(REF, f"{name}.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _ident(name):
    """Showdown display name -> PokeAPI identifier ('Iron Treads' -> 'iron-treads', 'Farfetch’d' -> 'farfetchd')."""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = s.lower().replace(" ", "-")
    return re.sub(r"[^a-z0-9-]", "", s)


# forms whose PokeAPI Japanese name does not tell them apart
SPECIAL = {"Tauros-Paldea-Combat": "ケンタロス(パルデア・コンバット種)",
           "Tauros-Paldea-Blaze": "ケンタロス(パルデア・ブレイズ種)",
           "Tauros-Paldea-Aqua": "ケンタロス(パルデア・ウォーター種)",
           # short names players use; the official ones (バドレックス(はくばじょうのすがた)) crowd the charts
           "Calyrex-Ice": "白バドレックス", "Calyrex-Shadow": "黒バドレックス"}


def load():
    species = {r["pokemon_species_id"]: r["name"] for r in _rows("pokemon_species_names") if r["local_language_id"] == JA}
    ident_species = {r["identifier"]: r["id"] for r in _rows("pokemon_species")}
    forms = {r["identifier"]: r for r in _rows("pokemon_forms")}
    form_names = {r["pokemon_form_id"]: r for r in _rows("pokemon_form_names") if r["local_language_id"] == JA}
    poke_species = {r["id"]: r["species_id"] for r in _rows("pokemon")}

    def form_ja(fid, pokemon_id):
        base = species[poke_species[pokemon_id]]
        r = form_names.get(fid)
        if r is None:
            return base
        if r["pokemon_name"]:
            return r["pokemon_name"]
        fn = r["form_name"]
        if not fn:
            return base
        if base in fn:  # 'ウォッシュロトム', 'メガリザードンＹ'
            return fn
        return f"{base}({fn})"

    cache = {}

    def ja(name):
        if name in cache:
            return cache[name]
        if name in SPECIAL:
            return SPECIAL[name]
        out = None
        i = _ident(name)
        if i in ident_species:
            out = species[ident_species[i]]
        else:
            cands = [i, re.sub(r"-(mane|wings)$", "", i), i + "-mask", i + "-breed", i + "-standard",
                     re.sub(r"-f$", "-female", i), re.sub(r"-m$", "-male", i)]
            for c in cands:
                if c in forms:
                    out = form_ja(forms[c]["id"], forms[c]["pokemon_id"])
                    break
            if out is None:  # unknown form: base species name + the English suffix
                head, _, tail = name.partition("-")
                if _ident(head) in ident_species:
                    out = species[ident_species[_ident(head)]] + (f"({tail})" if tail else "")
        cache[name] = out
        return out

    return ja


if __name__ == "__main__":
    ja = load()
    for n in ["Iron Treads", "Great Tusk", "Urshifu-Rapid-Strike", "Floette-Eternal", "Ogerpon-Wellspring",
              "Calyrex-Ice", "Ursaluna-Bloodmoon", "Zoroark-Hisui", "Rotom-Wash", "Deoxys-Speed", "Indeedee-F",
              "Tauros-Paldea-Aqua", "Kommo-o", "Farfetch’d", "Flutter Mane", "Hatterene", "Mr. Mime", "Tapu Koko",
              "Charizard-Mega-Y", "Landorus-Therian", "Necrozma-Dusk-Mane", "Sinistcha"]:
        print(n, "->", ja(n))
