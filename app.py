import streamlit as st
import pandas as pd
import requests
import random
import math
import re

st.set_page_config(page_title="Norsk Ordforrådstest", page_icon="📚", layout="centered")

ORD_PER_NIVAA = 10  # 10 per nivå = 50 ord totalt
FILNAVN = "norsk_ordforraad_nivaaer.csv"

ORDKLASSE_TIL_API = {
    "subst": "NOUN", "verb": "VERB", "adj": "ADJ", "adv": "ADV"
}

@st.cache_data
def last_ordliste():
    df = pd.read_csv(FILNAVN)
    storrelser = df["nivaa"].value_counts().sort_index().to_dict()
    test_df = df[df["ordklasse"].isin(["subst", "verb", "adj", "adv"])].copy()
    return test_df, storrelser

def bygg_tekst(content, items):
    if not items:
        return content
    resultat = content
    for item in items:
        tekst = ""
        if "text" in item:
            tekst = item["text"]
        elif "lemmas" in item and len(item["lemmas"]) > 0:
            tekst = item["lemmas"][0].get("lemma", "")
        elif "id" in item:
            tekst = item["id"]
        resultat = resultat.replace("$", tekst, 1)
    return resultat

def finn_forste_forklaring(elementer):
    for el in elementer:
        if el.get("type_") == "explanation":
            tekst = bygg_tekst(el.get("content", ""), el.get("items", []))
            tekst = re.sub(r"\s+", " ", tekst).strip()
            if len(tekst) >= 8:
                return tekst
        if "elements" in el:
            funnet = finn_forste_forklaring(el["elements"])
            if funnet:
                return funnet
    return None

def hent_definisjon(ordet, ordklasse):
    wc = ORDKLASSE_TIL_API.get(ordklasse, "")
    url = f"https://ord.uib.no/api/articles?w={ordet}&dict=bm&scope=e&wc={wc}"
    try:
        r = requests.get(url, timeout=5)
        if r.status_code != 200:
            return None
        artikler = r.json().get("articles", {}).get("bm", [])
        if not artikler:
            return None
        r_art = requests.get(f"https://ord.uib.no/bm/article/{artikler[0]}.json", timeout=5)
        if r_art.status_code != 200:
            return None
        defs = r_art.json().get("body", {}).get("definitions", [])
        definisjon = finn_forste_forklaring(defs)
        if definisjon and ordet.lower() not in definisjon.lower().split():
            return definisjon
    except Exception:
        return None
    return None

def lag_test(test_df, ord_per_nivaa):
    sporsmal = []
    fremdrift = st.progress(0, text="Henter ord og definisjoner fra Bokmålsordboka...")
    totalt = ord_per_nivaa * 5

    for nivaa in range(1, 6):
        nivaa_df = test_df[test_df["nivaa"] == nivaa]
        kandidater = nivaa_df.sample(frac=1).to_dict("records")
        funnet = 0
        brukte = set()

        for rad in kandidater:
            if funnet >= ord_per_nivaa:
                break
            ordet, klasse = rad["lemma_ren"], rad["ordklasse"]
            if ordet in brukte:
                continue
            riktig_def = hent_definisjon(ordet, klasse)
            if not riktig_def:
                continue

            samme = nivaa_df[(nivaa_df["ordklasse"] == klasse) & (nivaa_df["lemma_ren"] != ordet)]
            if len(samme) < 10:
                continue

            distraktorer = []
            for d_rad in samme.sample(min(20, len(samme))).to_dict("records"):
                if len(distraktorer) == 3:
                    break
                d_def = hent_definisjon(d_rad["lemma_ren"], klasse)
                if d_def and d_def != riktig_def and d_def not in distraktorer:
                    distraktorer.append(d_def)

            if len(distraktorer) == 3:
                alternativer = distraktorer + [riktig_def]
                random.shuffle(alternativer)
                sporsmal.append({
                    "nivaa": nivaa, "ord": ordet, "ordklasse": klasse,
                    "alternativer": alternativer, "riktig": riktig_def
                })
                brukte.add(ordet)
                funnet += 1
                fremdrift.progress(len(sporsmal) / totalt, text=f"Laster spørsmål {len(sporsmal)} av {totalt}...")

    fremdrift.empty()
    random.shuffle(sporsmal)
    return sporsmal

# ==========================================
# BRUKERGRENSESNITT
# ==========================================
test_df, nivaa_storrelser = last_ordliste()

st.title("📚 Norsk ordforrådstest")

if "sporsmal" not in st.session_state:
    st.write(
        "Test hvor stort norsk ordforråd du har, basert på hele **Norsk ordbank** "
        "og frekvensdata fra **NoWaC**. Definisjoner hentes direkte fra Bokmålsordboka."
    )
    antall = st.radio("Velg lengde på testen:", [5, 10], index=1, format_func=lambda x: f"{x * 5} ord ({x} per nivå)")
    if st.button("Start testen", type="primary"):
        st.session_state.sporsmal = lag_test(test_df, antall)
        st.session_state.indeks = 0
        st.session_state.resultater = {n: {"riktig": 0, "feil": 0, "vet_ikke": 0} for n in range(1, 6)}
        st.rerun()

else:
    sporsmal = st.session_state.sporsmal
    idx = st.session_state.indeks

    if idx < len(sporsmal):
        spm = sporsmal[idx]
        st.progress(idx / len(sporsmal), text=f"Spørsmål {idx + 1} av {len(sporsmal)}")
        st.caption(f"Nivå {spm['nivaa']} · {spm['ordklasse']}")
        st.subheader(f"Hva betyr «{spm['ord']}»?")

        def registrer_svar(valgt):
            n = spm["nivaa"]
            if valgt is None:
                st.session_state.resultater[n]["vet_ikke"] += 1
            elif valgt == spm["riktig"]:
                st.session_state.resultater[n]["riktig"] += 1
            else:
                st.session_state.resultater[n]["feil"] += 1
            st.session_state.indeks += 1

        for i, alt in enumerate(spm["alternativer"]):
            st.button(alt, key=f"btn_{idx}_{i}", use_container_width=True, on_click=registrer_svar, args=(alt,))

        st.button("Vet ikke (0 trekk)", key=f"skip_{idx}", use_container_width=True, on_click=registrer_svar, args=(None,))

    else:
        st.success("Testen er fullført!")
        total_estimat = 0.0
        total_varians = 0.0
        rader = []

        for n in range(1, 6):
            res = st.session_state.resultater[n]
            r, f, v = res["riktig"], res["feil"], res["vet_ikke"]
            k = r + f + v
            B_i = nivaa_storrelser.get(n, 0)
            p_i = max(0.0, (r - (f / 3.0)) / k) if k > 0 else 0.0
            bidrag = B_i * p_i
            se_i = B_i * math.sqrt((p_i * (1.0 - p_i)) / k) if k > 0 else 0.0
            total_estimat += bidrag
            total_varians += se_i ** 2
            rader.append({
                "Nivå": n, "Ord i nivået": B_i, "Riktig": r, "Feil": f, "Vet ikke": v,
                "Justert %": f"{p_i*100:.1f} %", "Bidrag": int(bidrag)
            })

        se_total = math.sqrt(total_varians)
        lav = max(0, int(total_estimat - 1.96 * se_total))
        hoy = int(total_estimat + 1.96 * se_total)

        st.metric("Estimert norsk ordforråd", f"{int(total_estimat):,} ord".replace(",", " "))
        st.caption(f"95 % konfidensintervall: {lav:,} – {hoy:,} ord".replace(",", " "))
        st.dataframe(pd.DataFrame(rader), hide_index=True, use_container_width=True)

        if st.button("Ta testen på nytt", type="primary"):
            del st.session_state.sporsmal
            st.rerun()
