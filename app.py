import streamlit as st
import pandas as pd
import json
import random
import math

st.set_page_config(page_title="Ordnem – Norsk ordforrådstest", page_icon="📚", layout="centered")

@st.cache_data
def last_ordbank():
    with open("ordbank_ferdig.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    storrelser = {int(k): v for k, v in data["nivaa_storrelser"].items()}
    return data["ord"], storrelser

def lag_test(alle_ord, ord_per_nivaa):
    sporsmal = []
    for nivaa in range(1, 6):
        nivaa_ord = [o for o in alle_ord if o["nivaa"] == nivaa]
        random.shuffle(nivaa_ord)
        funnet = 0

        for o in nivaa_ord:
            if funnet >= ord_per_nivaa:
                break
            # Finn 3 distraktorer fra samme nivå og samme ordklasse
            samme_klasse = [
                d["definisjon"] for d in nivaa_ord
                if d["ordklasse"] == o["ordklasse"]
                and d["ord"] != o["ord"]
                and d["definisjon"] != o["definisjon"]
            ]
            # Unike distraktorer
            samme_klasse = list(set(samme_klasse))
            if len(samme_klasse) < 3:
                continue

            distraktorer = random.sample(samme_klasse, 3)
            alternativer = distraktorer + [o["definisjon"]]
            random.shuffle(alternativer)

            sporsmal.append({
                "nivaa": nivaa,
                "ord": o["ord"],
                "ordklasse": o["ordklasse"],
                "alternativer": alternativer,
                "riktig": o["definisjon"]
            })
            funnet += 1

    random.shuffle(sporsmal)
    return sporsmal

# ==========================================
# BRUKERGRENSESNITT
# ==========================================
alle_ord, nivaa_storrelser = last_ordbank()

st.title("📚 Ordnem – Norsk ordforrådstest")

if "sporsmal" not in st.session_state:
    st.write(
        "Test hvor stort norsk ordforråd du har, basert på hele **Norsk ordbank** "
        "og frekvensdata fra **NoWaC**. Definisjoner er hentet fra Bokmålsordboka."
    )
    antall = st.radio(
        "Velg lengde på testen:",
        [5, 10],
        index=1,
        format_func=lambda x: f"{x * 5} ord ({x} per nivå)"
    )
    if st.button("Start testen", type="primary"):
        st.session_state.sporsmal = lag_test(alle_ord, antall)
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
