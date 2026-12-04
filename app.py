import streamlit as st
import pandas as pd
import json
import random
import math
import os

st.set_page_config(page_title="Ordnem – Norsk ordforrådstest", page_icon="📚", layout="centered")

ORDBANK_FIL = "ordbank_ferdig.json"
SAERE_FIL = "sjeldne_med_sjeldne_def.csv"

# ==========================================
# LAST INN DATA
# ==========================================
@st.cache_data
def last_ordbank():
    with open(ORDBANK_FIL, "r", encoding="utf-8") as f:
        data = json.load(f)
    storrelser = {int(k): v for k, v in data["nivaa_storrelser"].items()}
    return data["ord"], storrelser

@st.cache_data
def last_saere_ord():
    if not os.path.exists(SAERE_FIL):
        return []
    df = pd.read_csv(SAERE_FIL)
    df = df.dropna(subset=["ord", "definisjon"]).drop_duplicates(subset=["ord"])
    return df.to_dict("records")

# ==========================================
# HJELPEFUNKSJONER FOR SPØRSMÅL
# ==========================================
def lag_standard_test(alle_ord, ord_per_nivaa):
    sporsmal = []
    for nivaa in range(1, 6):
        nivaa_ord = [o for o in alle_ord if o["nivaa"] == nivaa]
        random.shuffle(nivaa_ord)
        funnet = 0

        for o in nivaa_ord:
            if funnet >= ord_per_nivaa:
                break
            samme_klasse = list(set(
                d["definisjon"] for d in nivaa_ord
                if d["ordklasse"] == o["ordklasse"]
                and d["ord"] != o["ord"]
                and d["definisjon"] != o["definisjon"]
            ))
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

def trekk_streak_sporsmal(saere_ord, brukte_ord):
    ledige = [o for o in saere_ord if o["ord"] not in brukte_ord]
    if not ledige:
        # Nullstill brukte ord hvis spilleren har klart absolutt alle!
        brukte_ord.clear()
        ledige = saere_ord

    valgt = random.choice(ledige)
    brukte_ord.add(valgt["ord"])

    # Foretrekk distraktorer fra samme ordklasse, men fall tilbake på andre sære ord ved behov
    samme_klasse = list(set(
        o["definisjon"] for o in saere_ord
        if o.get("ordklasse") == valgt.get("ordklasse")
        and o["ord"] != valgt["ord"]
        and o["definisjon"] != valgt["definisjon"]
    ))
    if len(samme_klasse) >= 3:
        distraktorer = random.sample(samme_klasse, 3)
    else:
        alle_andre = list(set(
            o["definisjon"] for o in saere_ord
            if o["ord"] != valgt["ord"] and o["definisjon"] != valgt["definisjon"]
        ))
        distraktorer = random.sample(alle_andre, min(3, len(alle_andre)))

    alternativer = distraktorer + [valgt["definisjon"]]
    random.shuffle(alternativer)

    return {
        "ord": valgt["ord"],
        "ordklasse": valgt.get("ordklasse", ""),
        "rang": valgt.get("rang", ""),
        "alternativer": alternativer,
        "riktig": valgt["definisjon"]
    }

def gaa_til_forsiden():
    st.session_state.modus = None
    for nokkel in ["sporsmal", "indeks", "resultater", "historikk",
                   "streak", "streak_spm", "streak_ferdig", "streak_feil",
                   "streak_brukte", "streak_historikk", "streak_sist_riktig"]:
        st.session_state.pop(nokkel, None)

# ==========================================
# OPPSTART AV SESSION STATE
# ==========================================
if "modus" not in st.session_state:
    st.session_state.modus = None
if "beste_streak" not in st.session_state:
    st.session_state.beste_streak = 0

alle_ord, nivaa_storrelser = last_ordbank()
saere_ord = last_saere_ord()

st.title("📚 Ordnem")

# ==========================================
# FORSIDE (VELG MODUS)
# ==========================================
if st.session_state.modus is None:
    st.write(
        "Test hvor stort ordforråd du har. Basert på hele **Norsk ordbank**, "
        "frekvensdata fra **NoWaC** og definisjoner fra **Bokmålsordboka**."
    )

    tab1, tab2 = st.tabs(["📊 Ordforrådstest", "🔥 Obskøne ord"])

    with tab1:
        st.subheader("Mål ordforrådet ditt")
        antall = st.radio(
            "Velg lengde på testen:",
            [5, 10],
            index=1,
            format_func=lambda x: f"{x * 5} ord ({x} per nivå)"
        )
        if st.button("Start ordforrådstest", type="primary", use_container_width=True):
            st.session_state.modus = "standard"
            st.session_state.sporsmal = lag_standard_test(alle_ord, antall)
            st.session_state.indeks = 0
            st.session_state.resultater = {n: {"riktig": 0, "feil": 0, "vet_ikke": 0} for n in range(1, 6)}
            st.session_state.historikk = []
            st.rerun()

    with tab2:
        st.subheader("Hvor mange sære ord klarer du på rad?")
        if len(saere_ord) >= 4:
            st.write(
                f"Her møter du kun de vanskeligste ordene i databasen (**{len(saere_ord)}** filtrerte ord). "
                "Disse er ord fra vanskelighetsgrad 5/5 hvor tre eller flere av ordene i definisjonen av ordet også hører til i samme klasse."
            )
            if st.session_state.beste_streak > 0:
                st.info(f"🏆 Din rekord i denne økten: **{st.session_state.beste_streak} på rad**")

            if st.button("Start Streak-modus 🔥", type="primary", use_container_width=True):
                st.session_state.modus = "streak"
                st.session_state.streak = 0
                st.session_state.streak_ferdig = False
                st.session_state.streak_feil = None
                st.session_state.streak_brukte = set()
                st.session_state.streak_historikk = []
                st.session_state.streak_sist_riktig = None
                st.session_state.streak_spm = trekk_streak_sporsmal(saere_ord, st.session_state.streak_brukte)
                st.rerun()
        else:
            st.warning(
                f"Fant ikke `{SAERE_FIL}` (eller filen har færre enn 4 ord). "
                "Last opp filen til GitHub-repositoriet for å aktivere Streak-modus."
            )

# ==========================================
# MODUS 1: STANDARD ORDFORRÅDSTEST
# ==========================================
elif st.session_state.modus == "standard":
    sporsmal = st.session_state.sporsmal
    idx = st.session_state.indeks

    if idx < len(sporsmal):
        spm = sporsmal[idx]
        st.progress(idx / len(sporsmal), text=f"Spørsmål {idx + 1} av {len(sporsmal)}")
        st.caption(f"Nivå {spm['nivaa']} · {spm['ordklasse']}")
        st.subheader(f"Hva betyr «{spm['ord']}»?")

        def registrer_standard_svar(valgt):
            n = spm["nivaa"]
            if valgt is None:
                st.session_state.resultater[n]["vet_ikke"] += 1
                status = "Vet ikke"
            elif valgt == spm["riktig"]:
                st.session_state.resultater[n]["riktig"] += 1
                status = "Riktig"
            else:
                st.session_state.resultater[n]["feil"] += 1
                status = "Feil"

            st.session_state.historikk.append({
                "ord": spm["ord"],
                "ordklasse": spm["ordklasse"],
                "nivaa": n,
                "status": status,
                "ditt_svar": valgt if valgt is not None else "Vet ikke",
                "riktig_def": spm["riktig"]
            })
            st.session_state.indeks += 1

        for i, alt in enumerate(spm["alternativer"]):
            st.button(alt, key=f"std_{idx}_{i}", use_container_width=True, on_click=registrer_standard_svar, args=(alt,))

        st.button("Vet ikke (0 trekk)", key=f"std_skip_{idx}", use_container_width=True, on_click=registrer_standard_svar, args=(None,))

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

        # --- FASIT OG GJENNOMGANG ---
        st.divider()
        st.subheader("📖 Fasit og gjennomgang")
        filter_valg = st.radio(
            "Vis:",
            ["Kun feil og «Vet ikke»", "Alle ord"],
            horizontal=True
        )

        hist = st.session_state.historikk
        if filter_valg == "Kun feil og «Vet ikke»":
            vist = [h for h in hist if h["status"] != "Riktig"]
        else:
            vist = hist

        if not vist:
            st.balloons()
            st.write("Ingen feil å vise – du svarte riktig på alt!")
        else:
            for h in vist:
                ikon = "✅" if h["status"] == "Riktig" else ("❌" if h["status"] == "Feil" else "⏭️")
                with st.expander(f"{ikon} **{h['ord']}** ({h['ordklasse']}, nivå {h['nivaa']})"):
                    st.markdown(f"**Riktig definisjon:** {h['riktig_def']}")
                    if h["status"] == "Feil":
                        st.markdown(f"**Du svarte:** :red[{h['ditt_svar']}]")
                    elif h["status"] == "Vet ikke":
                        st.caption("Du valgte «Vet ikke».")

        st.divider()
        st.button("Tilbake til forsiden", type="primary", on_click=gaa_til_forsiden, use_container_width=True)

# ==========================================
# MODUS 2: EKSTRA SÆR STREAK-MODUS
# ==========================================
elif st.session_state.modus == "streak":
    col1, col2 = st.columns(2)
    col1.metric("🔥 Nåværende streak", st.session_state.streak)
    col2.metric("🏆 Beste streak (økt)", st.session_state.beste_streak)

    if not st.session_state.streak_ferdig:
        if st.session_state.streak_sist_riktig:
            st.success(f"Riktig! **{st.session_state.streak_sist_riktig}**")

        spm = st.session_state.streak_spm
        st.caption(f"Ekstra sær · {spm['ordklasse']}")
        st.subheader(f"Hva betyr «{spm['ord']}»?")

        def registrer_streak_svar(valgt):
            if valgt == spm["riktig"]:
                st.session_state.streak += 1
                if st.session_state.streak > st.session_state.beste_streak:
                    st.session_state.beste_streak = st.session_state.streak
                st.session_state.streak_historikk.append({
                    "ord": spm["ord"],
                    "riktig_def": spm["riktig"]
                })
                st.session_state.streak_sist_riktig = spm["ord"]
                st.session_state.streak_spm = trekk_streak_sporsmal(saere_ord, st.session_state.streak_brukte)
            else:
                st.session_state.streak_ferdig = True
                st.session_state.streak_feil = {
                    "ord": spm["ord"],
                    "ordklasse": spm["ordklasse"],
                    "ditt_svar": valgt,
                    "riktig_def": spm["riktig"]
                }

        for i, alt in enumerate(spm["alternativer"]):
            st.button(
                alt,
                key=f"strk_{st.session_state.streak}_{i}",
                use_container_width=True,
                on_click=registrer_streak_svar,
                args=(alt,)
            )

        st.divider()
        st.button("Avslutt og gå til forsiden", on_click=gaa_til_forsiden)

    else:
        feil = st.session_state.streak_feil
        st.error(f"Runden er over! Du klarte **{st.session_state.streak}** på rad.")

        st.markdown(f"### Ordet du røk på: «{feil['ord']}» ({feil['ordklasse']})")
        st.markdown(f"❌ **Du svarte:** :red[{feil['ditt_svar']}]")
        st.markdown(f"✅ **Riktig definisjon:** :green[{feil['riktig_def']}]")

        if st.session_state.streak_historikk:
            st.divider()
            with st.expander(f"Se de {len(st.session_state.streak_historikk)} ordene du klarte før du røk"):
                for h in reversed(st.session_state.streak_historikk):
                    st.markdown(f"- **{h['ord']}**: {h['riktig_def']}")

        st.divider()
        k1, k2 = st.columns(2)
        if k1.button("Prøv igjen 🔥", type="primary", use_container_width=True):
            st.session_state.streak = 0
            st.session_state.streak_ferdig = False
            st.session_state.streak_feil = None
            st.session_state.streak_brukte = set()
            st.session_state.streak_historikk = []
            st.session_state.streak_sist_riktig = None
            st.session_state.streak_spm = trekk_streak_sporsmal(saere_ord, st.session_state.streak_brukte)
            st.rerun()

        k2.button("Tilbake til forsiden", on_click=gaa_til_forsiden, use_container_width=True)
