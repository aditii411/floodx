from floodx.llm import providers as P


def test_openai_and_ollama_registered(monkeypatch):
    monkeypatch.setattr(P, "OPENAI_API_KEY", "k")
    p = P.make_provider("openai")
    assert p._inner.name == "openai" and p._inner.available()


def test_ollama_is_opt_in(monkeypatch):
    monkeypatch.setattr(P, "OLLAMA_MODEL", "")
    assert not P._ollama().available()
    monkeypatch.setattr(P, "OLLAMA_MODEL", "llama3.1")
    assert P._ollama().available()


def test_auto_uses_ollama_only_when_nothing_else_keyed(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "GOOGLE_GENAI_API_KEY", "GROQ_API_KEY", "GITHUB_MODELS_TOKEN", "OPENROUTER_API_KEY", "OPENAI_API_KEY",
              "OPENAI_COMPAT_API_KEY", "NVIDIA_API_KEY", "NVIDIA_MINIMAX_API_KEY"):
        monkeypatch.setattr(P, k, "", raising=False)
    monkeypatch.setattr(P, "OLLAMA_MODEL", "llama3.1")
    assert P.make_provider("auto")._inner.name == "ollama"
