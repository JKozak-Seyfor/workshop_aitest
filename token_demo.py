"""Contract and transport for the private Make token demo."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_PROMPT = 8000
MODELS = {
    "openai-sol": ("openai", "GPT Sol"),
    "openai-astra": ("openai", "GPT Astra"),
    "claude-sonnet": ("anthropic", "Claude Sonnet"),
    "claude-opus": ("anthropic", "Claude Opus"),
}

class DemoError(Exception):
    pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def normalize(data, chosen):
    expected = MODELS[chosen][0]
    if not isinstance(data, dict) or data.get("provider") != expected:
        raise DemoError("Make nevrátil očekávaného poskytovatele.")
    model, answer, usage = (data.get(k) for k in ("model", "text", "usage"))
    if not isinstance(model, str) or not model.strip() or not isinstance(answer, str) or not isinstance(usage, dict):
        raise DemoError("V odpovědi Make chybí model, text nebo usage.")
    def count(k, data=usage, optional=False):
        value = data.get(k)
        if value is None and optional:
            return None
        if type(value) is not int or value < 0:
            raise DemoError("Make nevrátil číselný údaj: " + k)
        return value
    input_tokens, output_tokens = count("input_tokens"), count("output_tokens")
    cache, writes = None, None
    if expected == "anthropic":
        cache, writes = count("cache_read_input_tokens", optional=True), count("cache_creation_input_tokens", optional=True)
        input_tokens += (cache or 0) + (writes or 0)
    elif isinstance(usage.get("input_tokens_details"), dict):
        cache = count("cached_tokens", usage["input_tokens_details"], optional=True)
    latency = data.get("elapsed_seconds")
    return {"model": model, "text": answer, "input": input_tokens, "output": output_tokens,
            "total": input_tokens + output_tokens, "cache_read": cache, "cache_write": writes,
            "elapsed_seconds": latency}

def run(url, api_key, model, prompt, opener=None):
    if model not in MODELS or not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= MAX_PROMPT:
        raise DemoError("Vyber model a zadej prompt do 8 000 znaků.")
    target = urlsplit(url)
    if (target.scheme != "https" or not target.hostname or target.username or target.password
            or not (target.hostname == "hook.make.com" or
                    (target.hostname.startswith("hook.") and target.hostname.endswith(".make.com")))
            or not target.path.strip("/") or not api_key.strip()):
        raise DemoError("Doplň HTTPS URL webhooku Make a jeho samostatný klíč.")
    body = json.dumps({"model_key": model, "prompt": prompt}, ensure_ascii=False).encode("utf-8")
    request = Request(url, data=body, method="POST",
                      headers={"Content-Type": "application/json", "Accept": "application/json", "x-make-apikey": api_key})
    try:
        with (opener or build_opener(NoRedirect())).open(request, timeout=120) as response:
            if response.status != 200:
                raise DemoError("Make nevrátil hotový výsledek. Zkontroluj průběh v Make.")
            raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise DemoError("Odpověď Make je příliš velká.")
        return normalize(json.loads(raw), model)
    except HTTPError as e:
        raise DemoError(f"Make vrátil HTTP {e.code}. Zkontroluj historii scénáře.") from None
    except (TimeoutError, URLError):
        raise DemoError("Spojení selhalo nebo vypršel limit. Běh v Make může pokračovat; nejdřív zkontroluj historii.") from None
    except (ValueError, UnicodeError):
        raise DemoError("Make nevrátil platný JSON. Zkontroluj modul Webhook response.") from None
