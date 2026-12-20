from ai import explainer
from ai.llm_client import LLMError
from tests.fakes import FakeLLM

REMAINING = {"calories": 500.0, "protein": 30.0, "carbs": 60.0, "fat": 20.0}
SINGLES = [
    {
        "food_name": "Paneer",
        "reason": "18 g protein (61% of your remaining 30 g) for 296 kcal in a 100 g serving",
    },
    {
        "food_name": "Soya chunks (dry)",
        "reason": "16 g protein (52% of your remaining 30 g) for 104 kcal in a 30 g serving",
    },
]
COMBOS = [
    {
        "reason": "Paneer + Spinach together give 20 g protein (66% of your remaining 30 g) for 320 kcal of your remaining 500 kcal"
    }
]


def explain(llm, singles=SINGLES, status=""):
    return explainer.explain_recommendations(
        llm, REMAINING, "protein", "vegetarian", singles, COMBOS, status
    )


def test_facts_contain_every_calculated_number_and_item():
    facts = explainer.recommendation_facts(REMAINING, "protein", "vegetarian", SINGLES, COMBOS)
    assert "500 kcal" in facts and "protein 30 g" in facts and "Dietary preference: vegetarian" in facts
    assert (
        "Food: Paneer" in facts
        and "Food: Soya chunks (dry)" in facts
        and "Combination: Paneer + Spinach" in facts
    )


def test_a_grounded_ai_explanation_is_used():
    llm = FakeLLM("Paneer gives 18 g of protein, which covers about 61% of what you still need.")
    text, used, notice = explain(llm)
    assert used and notice == "" and text.startswith("Paneer gives 18 g")
    assert "Paneer" in llm.calls[0]["prompt"] and "ONLY the foods and numbers" in llm.calls[0]["system"]


def test_an_explanation_with_new_numbers_is_replaced_by_the_template():
    text, used, notice = explain(FakeLLM("Paneer gives 45 g of protein."))
    assert not used and "discarded" in notice
    assert "45" not in text and "- Paneer:" in text and "All values are estimates." in text


def test_without_a_model_or_after_an_error_the_template_is_used():
    text, used, notice = explain(None, status="No Gemini API key was found.")
    assert not used and notice == "No Gemini API key was found." and "Soya chunks (dry)" in text
    text, used, notice = explain(FakeLLM(error=LLMError("quota", "The free-tier limit was reached.")))
    assert not used and notice == "The free-tier limit was reached." and "Paneer" in text


def test_nothing_to_explain_does_not_call_the_model():
    llm = FakeLLM("never used")
    text, used, notice = explain(llm, singles=[])
    assert not used and "No food in your database fits" in text and llm.calls == []
