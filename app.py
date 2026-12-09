import os
import time
import streamlit as st
from token_demo import DemoError, MODELS, MAX_PROMPT, normalize, run

st.set_page_config(page_title="Dva modely, stejný prompt", layout="wide")
st.title("Dva modely, stejný prompt")
st.caption("Workshop Content týmu. Používej jen fiktivní nebo schválené podklady.")
def config(key):
    if key in os.environ:
        return os.environ[key]
    try:
        return str(st.secrets.get(key, ""))
    except FileNotFoundError:
        return ""

submit = False
if "comparison" not in st.session_state:
    sample = st.toggle("Ukázkový režim bez Make", value=True)
    with st.form("compare"):
        prompt = st.text_area("Prompt pro oba modely", height=200, max_chars=MAX_PROMPT)
        a, b = st.columns(2)
        keys = list(MODELS)
        with a:
            first = st.selectbox("Model A", keys, index=2, format_func=lambda k: MODELS[k][1])
        with b:
            second = st.selectbox("Model B", keys, index=3, format_func=lambda k: MODELS[k][1])
        reveal = st.checkbox("Ukázat názvy modelů a čísla ihned", value=False)
        submit = st.form_submit_button("Spustit porovnání")

if submit:
    st.session_state.pop("comparison", None)
    if not prompt.strip() or first == second:
        st.warning("Vlož prompt a vyber dva různé modely.")
    else:
        results = []
        for i, key in enumerate((first, second)):
            provider, name = MODELS[key]
            start = time.monotonic()
            try:
                with st.spinner(f"Čekám na výsledek {'AB'[i]}…"):
                    if sample:
                        result = normalize({"provider":provider, "model": name,
                            "text": "Ilustrační odpověď. Model nebyl spuštěn.",
                            "usage":{"input_tokens":210 + i*11,"output_tokens":130 + i*17}}, key)
                    else:
                        result = run(config("MAKE_WEBHOOK_URL"),config("MAKE_WEBHOOK_KEY"),key,prompt)
                result["seconds"] = time.monotonic() - start
                results.append(result)
            except DemoError as e:
                results.append({"error": str(e)})
                # A transport error may leave the first run active. Do not send a second request.
                break
        st.session_state.comparison = (sample, reveal, results)
        st.rerun()

if "comparison" in st.session_state:
    if st.button("Nové porovnání"):
        del st.session_state.comparison
        st.rerun()
    mock, initially_reveal, results = st.session_state.comparison
    st.caption("Simulovaná čísla, bez API volání." if mock else
               "Měřeno přes Make/API. Výsledek neukazuje spotřebu v ChatGPT Work ani v Claude Chatu.")
    show = st.checkbox("Odhalit modely a tokeny", value=initially_reveal)
    for i, col in enumerate(st.columns(2)):
        with col:
            st.subheader(f"Výsledek {'AB'[i]}")
            if i >= len(results):
                st.info("Nespouštěno po chybě předchozího běhu.")
                continue
            r = results[i]
            if "error" in r:
                st.error(r["error"])
                continue
            st.text(r["text"] or "(Model nevrátil text.)")
            if show:
                st.write(r["model"])
                for c,k,label in zip(st.columns(3),("input","output","total"),("Vstup","Výstup","Celkem")):
                    c.metric(label, str(r[k]))
                if not mock:
                    st.caption(f"Odezva přes Make: {r['seconds']:.1f} s")
                if r["cache_read"] is not None or r["cache_write"] is not None:
                    st.caption(f"Cache (již ve vstupu): čtení {r['cache_read'] if r['cache_read'] is not None else 'neuvedeno'}, zápis {r['cache_write'] if r['cache_write'] is not None else 'neuvedeno'}")
