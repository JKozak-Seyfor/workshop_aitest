# Streamlit: dva modely, stejný prompt

Soukromá pomůcka na workshop. Ve výchozím **ukázkovém režimu** nic neposílá. V živém režimu udělá dva samostatné POST požadavky na jeden scénář Make. V každém požadavku se má spustit právě jeden model. Žádné volání poskytovatelů přímo ze Streamlitu.

## Spuštění na Windows

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
```

Otevři lokální stránku a nejprve zkus ukázkový režim. Fiktivní čísla nejsou měření.

## Make: nejmenší živá verze (začni dvěma větvemi Claude)

1. **Webhooks → Custom webhook.** Přidej ověření API klíčem. Vstup má dvě textová pole: `model_key` a `prompt`. Ukázka:
   `{"model_key":"claude-sonnet","prompt":"Zkrať tento fiktivní perex na jednu větu."}`
2. **Router.** Vytvoř dvě větve s přesnou podmínkou `model_key = claude-sonnet` a `model_key = claude-opus`. Na obou zkontroluj, že prompt není prázdný a má nejvýš 8 000 znaků. Nastav model napevno v modulu podle toho, co umožňuje vaše API připojení. Nepřijímej libovolné ID modelu z požadavku. Pro zbylé požadavky přidej fallback s HTTP 400, který model vůbec nevolá. Pokud budeš potřebovat GPT, stejným způsobem doplň `openai-sol` a `openai-astra`.
3. **Volání modelu.** Použij běžné textové volání bez paměti, webu, souborů a nástrojů. Nastav shodný přiměřený strop výstupu, který oba modely přijmou. Pro GPT použij OpenAI → Generate a response. Pro Claude použij modul pro textovou odpověď, který vrací usage. Udělej Run once s krátkým syntetickým promptem a prohlédni **výstupní bundle**. Pokud nativní modul čísla nezpřístupní pro mapování, použij API Call nebo ověřené HTTP připojení na Responses/Messages; mapuj přímo JSON odpověď. Nečti čísla z historie běhů za běhu.
4. **JSON → Create JSON → Webhook response** na konci každé větve. Nastav HTTP 200 a Content-Type application/json. Použij Create JSON místo ručního vkládání textu modelu do JSON šablony. Odpověď má vždy tento tvar:

```json
{
  "provider": "anthropic",
  "model": "skutecne-id-modelu-z-odpovedi",
  "text": "Odpověď modelu",
  "usage": {
    "input_tokens": 200,
    "output_tokens": 120,
    "cache_read_input_tokens": 0,
    "cache_creation_input_tokens": 0
  }
}
```

Všechna pole s počty musí být v JSON **čísla**, ne řetězce. U Claude mapuj textové bloky `content[]` typu `text`, nikoli bloky s interním uvažováním. U GPT nastav `provider: openai`; použij text odpovědi (v raw Responses API jsou textové části uvnitř `output[]`) a počty `usage.input_tokens` a `usage.output_tokens`. Pokud je dostupný údaj o cache u GPT, mapuj `usage.input_tokens_details.cached_tokens` jako vnořený objekt. Je-li odpověď neúplná, nebo byl dosažen limit, takový běh neprezentuj jako hotový výsledek. U chyb nech Make vrátit 4xx/5xx s obecnou hláškou, ne interní výpis ani tajné údaje.

## Připojení k Make

V adresáři aplikace vytvoř místní `.streamlit/secrets.toml`. Nikam ho necommituj a webhook neposílej do chatu.

```toml
MAKE_WEBHOOK_URL = "https://hook.eu2.make.com/DOPLN_URL"
MAKE_WEBHOOK_KEY = "DOPLN_SAMOSTATNY_KLIC_WEBHOOKU"
```

Tohle není klíč OpenAI ani Anthropic. Ty patří výhradně do připojení v Make. Spusť samostatný scénář a vypni ukázkový režim. Nezveřejňuj aplikaci bez přístupu omezeného na oprávněné osoby a ochrany rozpočtu. Pro živou generálku stačí dva malé fiktivní běhy. Po timeoutu ověř historii, než pokus zopakuješ.

## Jak číst výsledky

- **OpenAI:** vstup již zahrnuje cache; výstup zahrnuje vykázané reasoning tokeny. Nic z toho nepřičítej podruhé.
- **Anthropic:** celkový vstup je nezacachovaný vstup + čtení cache + vytvoření cache. Při generálce bez explicitní cache konfigurace zkontroluj hodnoty proti bundle.
- Tokeny nejsou peníze ani kredity ve firemním rozhraní. Srovnáváš tato dvě API volání; nevydávej je za spotřebu ChatGPT Work či Claude Chatu. Nejdřív nech tým zhodnotit odpovědi, pak odhal modely a počty.

Dokumentace: [Make Webhooks](https://apps.make.com/gateway?hl=en), [OpenAI usage](https://developers.openai.com/api/docs/guides/agents-api/observability), [Claude prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).
