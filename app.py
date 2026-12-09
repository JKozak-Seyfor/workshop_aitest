import os
import time
import re
from decimal import Decimal
import streamlit as st
from token_demo import DemoError, MODELS, MAX_PROMPT, normalize, run

# Public API Standard rates, USD / 1 million tokens, 2026-12-09.
# OpenAI short-context rates: https://developers.openai.com/api/docs/pricing
# Anthropic: https://platform.claude.com/docs/en/about-claude/pricing
# Tuple: ordinary input, output, cache read, Claude 5-minute cache write.
RATES = {
    "gpt-6.2-sol": ("2", "10", "0.10", None),
    "gpt-6.2-astra": ("8", "40", "0.40", None),
    "claude-sonnet-5-5": ("2", "10", "0.10", "2.50"),
    "claude-opus-5-5": ("4", "20", "0.20", "5"),
}

def estimated_usd(result):
    model = result.get("model", "")
    base = re.sub(r"-(?:[0-9]{8}|[0-9]{4}-[0-9]{2}-[0-9]{2})$", "", model)
    rates = RATES.get(base)
    if rates is None:
        return None
    ordinary, output, read = map(Decimal, rates[:3])
    cached, written = result.get("cache_read") or 0, result.get("cache_write") or 0
    inp = result["input"] - cached - written
    if inp < 0 or (written and rates[3] is None):
        return None
    # Current Make export does not forward GPT cache-write usage. For GPT the
    # estimate assumes no extra cache-write charge, noted explicitly in the UI.
    cost = inp * ordinary + result["output"] * output + cached * read
    if written:
        cost += written * Decimal(rates[3])
    return cost / 1_000_000

def format_usd(amount):
    if 0 < amount < Decimal("0.000001"):
        return "< 0,000001 USD"
    return f"{amount:.6f}".replace(".", ",") + " USD"

st.set_page_config(page_title="Dva modely, stejný prompt", layout="wide")
st.title("Dva modely, stejný prompt")
st.caption("Workshop Content týmu. Používej jen fiktivní nebo schválené podklady.")
st.caption("Verze: USD + diagnostika webhooku")

def config(key):
    try:
        value = os.environ.get(key)
        if value is None:
            value = st.secrets.get(key)
    except FileNotFoundError:
        value = None
    except Exception as exc:
        raise DemoError(f"Nelze načíst Streamlit Secrets ({type(exc).__name__}). Zkontroluj formát TOML.") from None
    if not isinstance(value, str) or not value.strip():
        raise DemoError(f"Ve Streamlit Secrets chybí vyplněné {key}.")
    return value.strip()

def reset_comparison():
    st.session_state.pop("comparison", None)

comparison = st.session_state.get("comparison")
if comparison is None:
    form_area = st.empty()
    with form_area.container():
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
        if not prompt.strip() or first == second:
            st.warning("Vlož prompt a vyber dva různé modely.")
        else:
            form_area.empty()
            results = []
            for i, key in enumerate((first, second)):
                provider, name = MODELS[key]
                start = time.monotonic()
                stage = "příprava ukázky" if sample else "načítání Streamlit Secrets"
                try:
                    if sample:
                        result = normalize({"provider":provider, "model":name,
                            "text":"Ilustrační odpověď. Model nebyl spuštěn.",
                            "usage":{"input_tokens":210 + i*11,"output_tokens":130 + i*17}}, key)
                    else:
                        url, api_key = config("MAKE_WEBHOOK_URL"), config("MAKE_WEBHOOK_KEY")
                        stage = "volání webhooku"
                        with st.spinner(f"Čekám na Make pro výsledek {'AB'[i]}…"):
                            result = run(url, api_key, key, prompt)
                    result["seconds"] = time.monotonic() - start
                    results.append(result)
                except DemoError as exc:
                    results.append({"error": f"{stage}: {exc}"})
                    break
                except Exception as exc:
                    # Do not expose a URL, credentials or prompt through exception details.
                    results.append({"error": f"{stage}: neočekávaná chyba ({type(exc).__name__})."})
                    break
            comparison = (sample, reveal, results)
            st.session_state["comparison"] = comparison

if comparison is not None:
    st.button("Nové porovnání", on_click=reset_comparison)
    mock, initially_reveal, results = comparison
    st.caption("Simulovaná čísla, bez API volání." if mock else
               "Měřeno přes Make/API. Výsledek neukazuje spotřebu v ChatGPT Work ani v Claude Chatu.")
    show = st.checkbox("Odhalit modely a tokeny", value=initially_reveal)
    prices = [
        estimated_usd(r) if show and not mock and "error" not in r else None
        for r in results
    ]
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
                    price = prices[i]
                    if price is not None:
                        st.metric("Odhad ceny API", format_usd(price))
                    else:
                        st.caption("Pro vrácený model nebo údaje o tokenech nelze cenu odhadnout.")
                    st.caption(f"Odezva přes Make: {r['seconds']:.1f} s")
                if r["cache_read"] is not None or r["cache_write"] is not None:
                    st.caption(f"Cache (již ve vstupu): čtení {r['cache_read'] if r['cache_read'] is not None else 'neuvedeno'}, zápis {r['cache_write'] if r['cache_write'] is not None else 'neuvedeno'}")
    if show and not mock and any(p is not None for p in prices):
        if len(prices) == 2 and all(p is not None for p in prices):
            st.metric("Odhad za obě volání", format_usd(sum(prices)))
        st.caption(
            "Odhad podle veřejného ceníku API (Standard, 9. 12. 2026), "
            "bez firemních slev a nákladů Make. Čtení z cache se počítá zvlášť. "
            "Zápis do cache u GPT Make nepředává; u Claude je případný zápis oceněn sazbou na 5 minut."
        )
