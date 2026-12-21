"""Gemini client and user-facing provider errors."""

from ai.config import DEFAULT_GEMINI_MODEL, get_secret


class LLMError(Exception):
    """kind is one of: not_installed, no_key, auth, quota, model, unavailable, blocked, other"""

    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind
        self.message = message


USER_MESSAGES = {
    "not_installed": "The Gemini library is not installed. Run: pip install -r requirements.txt",
    "no_key": "No Gemini API key was found. Add GEMINI_API_KEY to your .env file (see .env.example).",
    "auth": "Gemini denied access. Check GEMINI_API_KEY, project permissions and access to the chosen model.",
    "quota": "Gemini quota reached. Check the project limits or try again later.",
    "model": "The Gemini model name was not found. Set GEMINI_MODEL in your .env file to a model your key can use.",
    "unavailable": "The Gemini service could not be reached. Check your internet connection and try again.",
    "blocked": "The model did not return an answer (it may have been blocked by safety filters). Try rephrasing.",
    "other": "The AI model returned an unexpected error.",
}


class LLMClient:
    model = "unknown"

    def generate(self, system_instruction, prompt):
        raise NotImplementedError("A client must implement generate()")


def translate_error(error):
    """Turn any error raised by the Gemini library into an LLMError with a helpful kind."""
    code = getattr(error, "code", None)
    text = str(error).lower()
    if "api key" in text and ("not valid" in text or "invalid" in text):
        kind = "auth"
    elif code == 429 or "resource_exhausted" in text or "quota" in text:
        kind = "quota"
    elif code in (401, 403) or "permission_denied" in text or "unauthenticated" in text:
        kind = "auth"
    elif code == 404 or "not found" in text:
        kind = "model"
    elif code in (500, 502, 503, 504) or any(
        word in text
        for word in (
            "timed out",
            "timeout",
            "connection",
            "unavailable",
            "name resolution",
            "getaddrinfo",
            "network",
        )
    ):
        kind = "unavailable"
    else:
        kind = "other"
    message = USER_MESSAGES[kind]
    return LLMError(kind, message)


class GeminiClient(LLMClient):
    def __init__(self, api_key, model=DEFAULT_GEMINI_MODEL):
        try:
            from google import genai
            from google.genai import types
        except ImportError as error:
            raise LLMError("not_installed", USER_MESSAGES["not_installed"]) from error
        self.model = model
        self._types = types
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=30000))

    def generate(self, system_instruction, prompt):
        """Send one prompt and return the answer text."""
        try:
            config = self._types.GenerateContentConfig(
                system_instruction=system_instruction, temperature=1.0
            )
            response = self._client.models.generate_content(
                model=self.model, contents=prompt, config=config
            )
        except Exception as error:
            raise translate_error(error) from error
        text = getattr(response, "text", None)
        if not text:
            raise LLMError("blocked", USER_MESSAGES["blocked"])
        return text.strip()

    def list_models(self):
        """Names of the models this API key can use (used by scripts/check_setup.py)."""
        try:
            return [model.name for model in self._client.models.list()]
        except Exception as error:
            raise translate_error(error) from error


def create_llm_client():
    """Return the configured Gemini client or an actionable setup error."""
    api_key = get_secret("GEMINI_API_KEY")
    if api_key == "":
        return None, USER_MESSAGES["no_key"]
    model = get_secret("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    try:
        return GeminiClient(api_key, model), ""
    except LLMError as error:
        return None, error.message
    except Exception as error:
        return None, translate_error(error).message
