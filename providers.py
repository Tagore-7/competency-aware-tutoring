import os, random, time

class EmptyResponse(Exception):
    pass

_OPENAI_TOKEN_PARAM = {}


def _mock(prompt):
    r = random.Random(hash(prompt) & 0xffffffff)
    rating = r.choice([1, 2, 2, 3, 3, 3, 4, 4, 5])
    return f"Rating: {rating}\nExplanation: [mock] consistent with a {rating}."


def _anthropic(model_id, prompt, key_env, max_tokens):
    import anthropic
    client = anthropic.Anthropic(api_key=os.environ[key_env])
    msg = client.messages.create(
        model=model_id, max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    if not text.strip():
        raise EmptyResponse(f"empty content (stop_reason={getattr(msg,'stop_reason',None)})")
    return text


def _extract(resp):
    choice = resp.choices[0]
    msg = choice.message
    text = (getattr(msg, "content", None) or "").strip()
    if text:
        return text
    for attr in ("reasoning_content", "reasoning"):
        alt = getattr(msg, attr, None)
        if isinstance(alt, str) and alt.strip():
            return alt.strip()
    raise EmptyResponse(f"empty content (finish_reason={getattr(choice,'finish_reason',None)})")


def _openai_compatible(model_id, prompt, key_env, base_url, max_tokens, provider):
    from openai import OpenAI
    api_key = os.environ.get(key_env, "ollama")
    client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)

    kwargs = {"model": model_id, "messages": [{"role": "user", "content": prompt}]}

    if provider == "ollama":
        kwargs["extra_body"] = {"think": False}
        kwargs["max_tokens"] = max_tokens
        try:
            return _extract(client.chat.completions.create(**kwargs))
        except EmptyResponse:
            raise
        except Exception:
            kwargs.pop("extra_body", None)
            return _extract(client.chat.completions.create(**kwargs))

    param = _OPENAI_TOKEN_PARAM.get(model_id)
    order = [param] if param else ["max_tokens", "max_completion_tokens"]
    last = None
    for p in order:
        try:
            call = dict(kwargs)
            call[p] = max_tokens
            out = _extract(client.chat.completions.create(**call))
            _OPENAI_TOKEN_PARAM[model_id] = p
            return out
        except EmptyResponse:
            raise
        except Exception as e:
            last = e
            if "max_tokens" not in str(e) and "max_completion_tokens" not in str(e):
                raise
    raise last


def call_model(model_cfg, prompt, max_tokens=256, retries=3):
    provider = model_cfg["provider"]
    max_tokens = model_cfg.get("max_tokens", max_tokens)
    suffix = model_cfg.get("prompt_suffix")
    if suffix:
        prompt = f"{prompt}\n{suffix}"
    last_err = None
    for attempt in range(retries):
        try:
            if provider == "mock":
                return _mock(prompt)
            if provider == "anthropic":
                return _anthropic(model_cfg["model_id"], prompt,
                                  model_cfg["key_env"], max_tokens)
            if provider in ("openai", "deepseek", "ollama"):
                return _openai_compatible(
                    model_cfg["model_id"], prompt,
                    model_cfg.get("key_env", "OLLAMA_KEY"),
                    model_cfg.get("base_url"), max_tokens, provider,
                )
            raise ValueError(f"Unknown provider: {provider}")
        except Exception as e:
            last_err = e
            time.sleep(2 ** attempt)
    raise RuntimeError(f"call_model failed after {retries} tries: {last_err}")
