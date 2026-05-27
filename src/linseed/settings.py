from linseed.config import get_llm_config, get_providers, ensure_api_key


def get_llm(temperature: float = 0.3):
    config = get_llm_config()
    provider = config.get("provider", "groq")
    model = config.get("model", "llama-3.1-8b-instant")
    api_key = ensure_api_key(provider)

    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(model=model, api_key=api_key, temperature=temperature)

    elif provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model, api_key=api_key, temperature=temperature)

    elif provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, api_key=api_key, temperature=temperature)

    elif provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=model, google_api_key=api_key, temperature=temperature
        )
    elif provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=model, temperature=temperature
        )

    else:
        raise ValueError(
            f"Unknown provider: '{provider}'. "
            f"Add it to {get_providers()} or install the required langchain package."
        )
    
