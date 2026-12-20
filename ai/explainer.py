"""Generate optional explanations of computed suggestions."""

from ai import nutrition_tools as tools
from ai.llm_client import LLMError

EXPLAIN_SYSTEM = """You are the NutriTrack Nutrition Assistant. Explain food suggestions that NutriTrack has already
calculated. Use ONLY the foods and numbers in the FACTS block: never add other foods and never change, invent or
recalculate a number. Write in friendly plain English, under 120 words, as a short paragraph or 3 bullets.
Mention that values are estimates. Do not give medical advice."""


def recommendation_facts(remaining, focus, diet_type, singles, combinations):
    """The facts block: what is still needed and the calculated suggestions."""
    lines = [
        "Remaining today: "
        + str(round(remaining["calories"]))
        + " kcal, protein "
        + str(round(remaining["protein"]))
        + " g, carbohydrates "
        + str(round(remaining["carbs"]))
        + " g, fat "
        + str(round(remaining["fat"]))
        + " g. Main focus: "
        + focus
        + ". Dietary preference: "
        + diet_type.replace("_", "-")
        + "."
    ]
    for item in singles:
        lines.append("Food: " + item["food_name"] + " - " + item["reason"] + ".")
    for combo in combinations:
        lines.append("Combination: " + combo["reason"] + ".")
    return "\n".join(lines)


def template_explanation(facts_text, singles, combinations):
    """A plain explanation built only from the calculated facts (used when no model is available)."""
    if len(singles) == 0:
        return (
            "No food in your database fits your remaining calories and dietary preference right now. "
            "Try adjusting your focus, adding foods to your database, or check your remaining calories."
        )
    lines = [
        "Based on what you still need today, these foods fit your remaining calories and dietary preference:"
    ]
    for item in singles:
        lines.append("- " + item["food_name"] + ": " + item["reason"] + ".")
    if len(combinations) > 0:
        lines.append("A combination that works well: " + combinations[0]["reason"] + ".")
    lines.append("All values are estimates.")
    return "\n".join(lines)


def explain_recommendations(llm, remaining, focus, diet_type, singles, combinations, llm_status=""):
    """Returns (text, used_llm, notice)."""
    facts_text = recommendation_facts(remaining, focus, diet_type, singles, combinations)
    fallback = template_explanation(facts_text, singles, combinations)
    if len(singles) == 0:
        return fallback, False, ""
    if llm is None:
        return fallback, False, llm_status
    try:
        reply = llm.generate(
            EXPLAIN_SYSTEM, "FACTS:\n" + facts_text + "\n\nExplain these suggestions to the user."
        )
    except LLMError as error:
        return fallback, False, error.message
    if not tools.numbers_are_grounded(reply, [facts_text]):
        return (
            fallback,
            False,
            "The AI's wording was discarded because it used numbers that were not calculated by NutriTrack.",
        )
    return reply, True, ""
