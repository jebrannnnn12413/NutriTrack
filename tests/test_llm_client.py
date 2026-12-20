from ai import config, llm_client
from ai.llm_client import GeminiClient, LLMError, create_llm_client, translate_error


class ApiError(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def test_error_kinds_are_recognised():
    assert (
        translate_error(ApiError("429 RESOURCE_EXHAUSTED. You exceeded your current quota", 429)).kind
        == "quota"
    )
    assert (
        translate_error(
            ApiError("400 INVALID_ARGUMENT. API key not valid. Please pass a valid API key.", 400)
        ).kind
        == "auth"
    )
    assert translate_error(ApiError("403 PERMISSION_DENIED", 403)).kind == "auth"
    assert translate_error(ApiError("404 NOT_FOUND. models/foo is not found", 404)).kind == "model"
    assert (
        translate_error(ApiError("503 UNAVAILABLE. The model is overloaded", 503)).kind == "unavailable"
    )
    assert translate_error(ConnectionError("Connection error.")).kind == "unavailable"
    assert translate_error(TimeoutError("request timed out")).kind == "unavailable"
    unknown = translate_error(ValueError("something odd"))
    assert unknown.kind == "other" and "something odd" not in unknown.message


def test_every_kind_has_a_friendly_message():
    for kind in (
        "not_installed",
        "no_key",
        "auth",
        "quota",
        "model",
        "unavailable",
        "blocked",
        "other",
    ):
        message = llm_client.USER_MESSAGES[kind]
        assert len(message) > 30 and message[0].isupper()


def test_secrets_are_read_from_environment_then_env_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        '# a comment\nGEMINI_API_KEY="from-file"\nGEMINI_MODEL = file-model\n\nBROKEN LINE\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "ENV_FILE", str(env_file))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert config.get_secret("GEMINI_API_KEY") == "from-file"
    assert config.get_secret("GEMINI_MODEL") == "file-model"
    monkeypatch.setenv("GEMINI_API_KEY", "from-environment")
    assert config.get_secret("GEMINI_API_KEY") == "from-environment"
    assert config.get_secret("NOT_SET_ANYWHERE", "fallback") == "fallback"


def test_missing_key_gives_no_client_and_a_clear_message(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ENV_FILE", str(tmp_path / "missing.env"))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client, message = create_llm_client()
    assert client is None and "GEMINI_API_KEY" in message


def test_the_source_code_contains_no_api_key():
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for folder, _, files in os.walk(root):
        if any(skip in folder for skip in (".git", "venv", "__pycache__")):
            continue
        for name in files:
            if name.endswith((".py", ".md", ".toml", ".example", ".txt")):
                with open(os.path.join(folder, name), encoding="utf-8") as file:
                    text = file.read()
                assert ("AI" + "za") not in text, name


class FakeTypes:
    class GenerateContentConfig:
        def __init__(self, system_instruction=None, temperature=None):
            self.system_instruction = system_instruction
            self.temperature = temperature


class FakeModels:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def generate_content(self, model, contents, config):
        self.calls.append({"model": model, "contents": contents, "config": config})
        if self.error is not None:
            raise self.error
        return self.response


class Response:
    def __init__(self, text):
        self.text = text


def make_client(models):
    client = GeminiClient.__new__(GeminiClient)
    client.model, client._types = "test-model", FakeTypes
    client._client = type("FakeSdk", (), {"models": models})()
    return client


def test_generate_sends_the_prompt_and_returns_clean_text():
    models = FakeModels(Response("  Hello there  "))
    reply = make_client(models).generate("be helpful", "What is protein?")
    assert reply == "Hello there"
    call = models.calls[0]
    assert call["model"] == "test-model" and call["contents"] == "What is protein?"
    assert call["config"].system_instruction == "be helpful"


def test_generate_turns_library_errors_into_llm_errors_and_empty_answers_into_blocked():
    try:
        make_client(FakeModels(error=ApiError("429 quota exceeded", 429))).generate("s", "p")
        assert False, "an error was expected"
    except LLMError as error:
        assert error.kind == "quota"
    try:
        make_client(FakeModels(Response(None))).generate("s", "p")
        assert False, "an error was expected"
    except LLMError as error:
        assert error.kind == "blocked"
