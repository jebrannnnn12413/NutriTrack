"""Route nutrition questions to diary tools and reference lookup."""

import re

from ai import nutrition_tools as tools
from ai import prompts
from ai.embeddings import EmbeddingUnavailable
from ai.llm_client import LLMError
from recommendations import recommendation_engine

NUTRITION_WORDS = re.compile(
    r"\b(nutrition|nutritional|nutrient|nutrients|calorie|calories|kcal|protein|proteins|carb|carbs|carbohydrate|"
    r"carbohydrates|fat|fats|fibre|fiber|vitamin|vitamins|mineral|minerals|iron|calcium|sodium|salt|sugar|sugars|"
    r"hydration|hydrated|water|diet|dietary|food|foods|eat|eating|ate|eaten|meal|meals|breakfast|lunch|dinner|snack|"
    r"snacks|vegetarian|vegan|healthy|weight|macro|macros|micronutrient|micronutrients|portion|portions|serving|"
    r"dal|roti|rice|paneer|oats|egg|eggs|milk|curd|fruit|fruits|vegetable|vegetables|cholesterol|bmr|tdee|glycemic|"
    r"supplement|supplements|cook|cooked|raw|processed|nutritious)\b",
    re.IGNORECASE,
)
DATA_WORDS = re.compile(
    r"\b(log|logged|target|targets|goal|goals|progress|today|yesterday|week|weekly|month|monthly|average|remaining|left|"
    r"missing|consumed|consume|intake|history|entries|entry|tracked)\b",
    re.IGNORECASE,
)
PERSONAL_WORDS = re.compile(r"\b(my|mine|i|i'm|i've|i'd)\b", re.IGNORECASE)
ADVICE_WORDS = re.compile(
    r"\b(how (can|do|to|should)|improve|increase|reduce|decrease|lower|why|difference|benefit|benefits|sources|tips|"
    r"advice|recommend|suggest|which foods?|what foods?|what should|should i|ideas|options|best|good)\b",
    re.IGNORECASE,
)
GREETING = re.compile(
    r"^(hi|hello|hey|namaste|good morning|good afternoon|good evening|thanks|thank you)\b",
    re.IGNORECASE,
)
MEDICAL_WORDS = re.compile(
    r"\b(diabet\w*|kidney|liver|heart|cholesterol|blood pressure|hypertension|thyroid|pregnan\w*|breastfeed\w*|"
    r"allerg\w*|intoleran\w*|eating disorder|anorexi\w*|bulimi\w*|medicine|medicines|medication|medications|tablets?|"
    r"disease|cancer|ulcer|pcos)\b",
    re.IGNORECASE,
)

TOOL_PATTERNS = [
    ("yesterday", r"\byesterday\b"),
    ("today", r"\b(today|so far|tonight|this morning)\b"),
    ("week", r"\b(week|weekly|7 days|seven days)\b"),
    ("month", r"\b(month|monthly)\b"),
    ("average", r"\b(average|on average|typical|usually)\b"),
    (
        "frequent",
        r"\b(most often|most frequent|most common|frequently|favou?rite|often eat|eat most|eat the most)\b",
    ),
    (
        "recent",
        r"\b(recent|recently|last meal|latest|what did i (eat|have)|what have i (eaten|had)|my meals)\b",
    ),
    ("targets", r"\b(target|targets|goal|goals|limit|limits)\b"),
    (
        "comparison",
        r"\b(remaining|left|missing|short|still need|need to eat|below|under|how much more|behind|"
        r"how much do i need)\b",
    ),
    ("week_comparison", r"\b(compare|compared|versus|vs|last week|previous week|than last)\b"),
    (
        "suggest_foods",
        r"\b(which foods?|what foods?|what should i eat|what can i eat|suggest|recommend|ideas|options)\b",
    ),
]
ANALYSE_PATTERN = re.compile(
    r"\b(analy[sz]e|analysis|progress|explain my|how am i doing|how am i)\b", re.IGNORECASE
)
FOCUS_WORDS = {
    "protein": r"\bprotein\b",
    "carbs": r"\b(carb|carbs|carbohydrate|carbohydrates)\b",
    "fat": r"\b(fat|fats)\b",
}


def classify_question(question):
    """
    Decide how to answer. Returns a dictionary:
    route (greeting / offtopic / personal / general / both), personal, general, tools, focus.
    """
    text = question.strip()
    plan = {"route": "offtopic", "personal": False, "general": False, "tools": [], "focus": ""}
    has_nutrition = NUTRITION_WORDS.search(text) is not None
    has_data = DATA_WORDS.search(text) is not None

    if len(text.split()) <= 4 and GREETING.match(text) and not has_nutrition:
        plan["route"] = "greeting"
        return plan

    personal = PERSONAL_WORDS.search(text) is not None and (has_nutrition or has_data)
    advice = ADVICE_WORDS.search(text) is not None
    general = (not personal and has_nutrition) or (personal and advice)
    if not personal and not general:
        return plan

    plan["personal"] = personal
    plan["general"] = general
    plan["route"] = "both" if (personal and general) else ("personal" if personal else "general")

    if personal:
        names = []
        for name, pattern in TOOL_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                names.append(name)
        if ANALYSE_PATTERN.search(text):
            names.extend(["today", "comparison", "week"])
        if advice and "suggest_foods" not in names:
            names.extend(["today", "comparison"])
        if "suggest_foods" in names:
            names.extend(["today", "comparison"])
        if not any(
            name in names
            for name in (
                "today",
                "yesterday",
                "week",
                "month",
                "average",
                "frequent",
                "recent",
                "targets",
                "comparison",
                "week_comparison",
            )
        ):
            names.append("today")
        unique = []
        for name in names:
            if name not in unique:
                unique.append(name)
        plan["tools"] = unique

    for nutrient in FOCUS_WORDS:
        if re.search(FOCUS_WORDS[nutrient], text, re.IGNORECASE):
            plan["focus"] = nutrient
            break
    return plan


def collect_facts(plan, context, history):
    """Run the tools the plan asks for. `context` has log_df, settings, foods, diet_type and today."""
    df, today = context["log_df"], context["today"]
    names = plan["tools"]
    targets = tools.get_targets(context["settings"])
    facts = {"targets": targets}

    if "today" in names:
        facts["today"] = tools.today_totals(df, today)
    if "yesterday" in names:
        facts["yesterday"] = tools.yesterday_totals(df, today)
    if "week" in names:
        facts["week"] = tools.weekly_totals(df, today)
    if "month" in names:
        facts["month"] = tools.monthly_totals(df, today)
    if "average" in names:
        facts["average"] = tools.average_daily_intake(df, today.replace(day=1), today)
    if "frequent" in names:
        facts["frequent_foods"] = tools.most_frequent_foods(df, 5)
    if "recent" in names:
        facts["recent"] = tools.recent_entries(df, 5)
    if "week_comparison" in names:
        facts["week_comparison"] = tools.compare_weeks(df, today)

    if "comparison" in names:
        label = "today"
        if "yesterday" in names or (
            "today" not in names and _last_user_mentioned(history, "yesterday")
        ):
            label = "yesterday"
        totals = (
            tools.yesterday_totals(df, today) if label == "yesterday" else tools.today_totals(df, today)
        )
        facts["comparison"] = tools.compare_with_targets(totals, targets)
        facts["comparison_label"] = label

    if "suggest_foods" in names:
        today_totals = tools.today_totals(df, today)
        remaining = tools.remaining_nutrients(today_totals, targets)
        focus = plan["focus"] or _most_needed(today_totals, targets)
        facts["suggested_foods"] = recommendation_engine.rank_foods_for_remaining(
            context["foods"], remaining, context["diet_type"], focus, 4
        )
    return facts


def _last_user_mentioned(history, word):
    for message in reversed(history):
        if message["role"] == "user":
            return word in message["content"].lower()
    return False


def _most_needed(totals, targets):
    """The macro (protein, carbs or fat) that is furthest below its target."""
    best, lowest = "protein", 999.0
    for key in ("protein", "carbs", "fat"):
        percent = totals[key] / targets[key] * 100 if targets[key] > 0 else 100.0
        if percent < lowest:
            best, lowest = key, percent
    return best


def clean_citations(reply, passage_count):
    """Remove source labels the model invented (e.g. [S9] when only 3 passages exist). Returns (text, cited_numbers)."""
    cited = []

    def replace(match):
        number = int(match.group(1))
        if 1 <= number <= passage_count:
            if number not in cited:
                cited.append(number)
            return match.group(0)
        return ""

    return re.sub(r"\s?\[S(\d+)\]", replace, reply), cited


def source_list(passages, cited_numbers):
    """The sources shown under an answer: the passages the answer cited, or all retrieved passages if none were cited."""
    numbers = cited_numbers if len(cited_numbers) > 0 else list(range(1, len(passages) + 1))
    sources = []
    for number in numbers:
        passage = passages[number - 1]
        sources.append(
            {
                "label": "S" + str(number),
                "title": passage["title"],
                "organization": passage["organization"],
                "url": passage["url"],
                "score": passage["score"],
                "excerpt": passage["text"][:260],
            }
        )
    return sources


def fallback_text(plan, facts, passages):
    """The answer shown when the language model cannot be used: real facts and real passages only."""
    parts = []
    if plan["personal"]:
        hide = () if "targets" in plan["tools"] else ("targets",)
        parts.append("Here is what your food log shows:\n" + tools.facts_to_text(facts, hide=hide))
    if plan["general"] and len(passages) > 0:
        lines = ["Here are the most relevant passages from my nutrition knowledge base:"]
        for number in range(min(2, len(passages))):
            lines.append(
                "- "
                + passages[number]["title"]
                + " ("
                + passages[number]["organization"]
                + "): "
                + passages[number]["text"]
            )
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def answer_question(question, history, context, llm, knowledge_base):
    """
    Answer one question. Returns a dictionary:
    text, route, sources, facts, used_llm, notice
    context: log_df, settings, foods, diet_type, today, llm_status
    """
    result = {
        "text": "",
        "route": "offtopic",
        "sources": [],
        "facts": {},
        "used_llm": False,
        "notice": "",
    }
    question = question.strip()
    plan = classify_question(question)
    result["route"] = plan["route"]

    if question == "":
        result["text"] = "Please type a question."
        return result
    if plan["route"] == "greeting":
        result["text"] = prompts.GREETING_REPLY
        return result
    if plan["route"] == "offtopic":
        result["text"] = prompts.OFF_TOPIC_REPLY
        return result

    facts_text = ""
    if plan["personal"]:
        result["facts"] = collect_facts(plan, context, history)
        facts_text = tools.facts_to_text(result["facts"])

    passages = []
    kb_problem = ""
    if plan["general"]:
        if knowledge_base is None:
            kb_problem = "The nutrition knowledge base is not available."
        else:
            try:
                passages = knowledge_base.search(question)
            except (EmbeddingUnavailable, ValueError, OSError) as error:
                kb_problem = str(error)
    if plan["general"] and len(passages) == 0 and not plan["personal"]:
        result["text"] = prompts.NOT_IN_KNOWLEDGE_BASE
        result["notice"] = kb_problem
        return result
    if kb_problem != "":
        result["notice"] = kb_problem
    elif plan["general"] and len(passages) == 0:
        result["notice"] = (
            "The knowledge base had nothing relevant for the general part of your question."
        )

    text = ""
    cited = []
    if llm is None:
        result["notice"] = (result["notice"] + " " + context.get("llm_status", "")).strip()
    else:
        try:
            prompt = prompts.build_prompt(question, history, facts_text, passages)
            reply = llm.generate(prompts.SYSTEM_INSTRUCTION, prompt)
            reply, cited = clean_citations(reply, len(passages))
            # Numbers repeated from a question or an old chat turn are not evidence.
            # Keep numerical results in the deterministic block below.
            if plan["personal"] and tools.numbers_in(reply):
                result["notice"] = (
                    "AI wording with numbers was discarded. Showing the calculated values."
                )
            else:
                text = reply
                if plan["personal"]:
                    summary = fallback_text(plan, result["facts"], [])
                    text = summary.replace("\n", "  \n") + "\n\n**Explanation**  \n" + reply
                result["used_llm"] = True
        except LLMError as error:
            result["notice"] = (result["notice"] + " " + error.message).strip()

    if text == "":
        text = fallback_text(plan, result["facts"], passages)
        cited = []
    if plan["general"] and len(passages) > 0:
        result["sources"] = source_list(passages, cited)
    if MEDICAL_WORDS.search(question):
        text = text + "\n\n" + prompts.MEDICAL_NOTE
    result["text"] = text
    return result
