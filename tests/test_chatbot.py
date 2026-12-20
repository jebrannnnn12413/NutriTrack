from datetime import date

from ai import chatbot, prompts
from ai.embeddings import EmbeddingUnavailable
from ai.llm_client import LLMError
from modules import analytics
from modules.food_data import get_default_foods
from tests.fakes import FakeKnowledgeBase, FakeLLM

TODAY = date(2026, 12, 10)
SETTINGS = {
    "calorie_goal": 2000,
    "protein_goal": 100,
    "carbs_goal": 250,
    "fat_goal": 65,
    "display_name": "Test",
}


def entry(entry_id, day, food, calories, protein, carbs, fat, time="12:00"):
    return {
        "entry_id": entry_id,
        "date": day,
        "time": time,
        "food_name": food,
        "category": "Test",
        "quantity": 100.0,
        "calories": calories,
        "protein": protein,
        "carbs": carbs,
        "fat": fat,
        "fibre": None,
        "source": "manual",
    }


ENTRIES = [
    entry(1, "2026-12-10", "Oats", 389.0, 16.9, 66.3, 6.9, "08:00"),
    entry(2, "2026-12-10", "Milk", 124.0, 6.4, 9.6, 6.6, "09:00"),
    entry(3, "2026-12-09", "Dal", 236.0, 13.0, 32.0, 6.0, "13:00"),
    entry(4, "2026-12-09", "Rice", 234.0, 4.9, 50.4, 0.5, "14:00"),
]
PASSAGES = [
    {
        "chunk_id": "vps#1",
        "doc_id": "vps",
        "title": "Vegetarian protein sources",
        "organization": "Test Org",
        "url": "https://example.org/vps",
        "text": "Pulses such as dal and rajma, paneer and soya chunks are good vegetarian protein sources.",
        "score": 0.61,
    },
    {
        "chunk_id": "protein#1",
        "doc_id": "protein",
        "title": "Protein",
        "organization": "WHO / FAO",
        "url": "",
        "text": "Healthy adults need about 0.8 grams of protein per kilogram of body weight per day.",
        "score": 0.48,
    },
]


def context(entries=ENTRIES, foods=None, diet="vegetarian", llm_status="No Gemini API key was found."):
    return {
        "log_df": analytics.log_to_dataframe(entries),
        "settings": SETTINGS,
        "foods": foods or [],
        "diet_type": diet,
        "today": TODAY,
        "llm_status": llm_status,
    }


def ask(question, llm=None, kb=None, history=None, ctx=None):
    return chatbot.answer_question(question, history or [], ctx or context(), llm, kb)


def test_the_example_questions_are_routed_correctly():
    expected = [
        ("How much protein did I consume yesterday?", "personal", "yesterday"),
        ("What is my daily target?", "personal", "targets"),
        ("How much am I missing?", "personal", "comparison"),
        ("Which foods should I eat?", "both", "suggest_foods"),
        ("What are good vegetarian protein sources?", "general", None),
        ("How can I increase my daily protein intake?", "both", "comparison"),
        ("What is the difference between carbohydrates and fats?", "general", None),
        ("Explain my nutritional progress.", "personal", "week"),
        ("Analyse my food consumption today.", "personal", "today"),
        ("How can I improve my diet?", "both", "today"),
        ("How much protein should someone consume?", "general", None),
        ("Tell me about protein", "general", None),
        ("hello", "greeting", None),
        ("What is the capital of France?", "offtopic", None),
        ("What's my name?", "offtopic", None),
    ]
    for question, route, tool in expected:
        plan = chatbot.classify_question(question)
        assert plan["route"] == route, (question, plan)
        if tool is not None:
            assert tool in plan["tools"], (question, plan)
        if route == "general":
            assert plan["tools"] == [] and not plan["personal"]
    assert (
        chatbot.classify_question("How can I increase my daily protein intake?")["focus"] == "protein"
    )


def test_personal_answers_use_numbers_calculated_by_python():
    llm = FakeLLM("Yesterday your logged protein was below your target.")
    result = ask("How much protein did I consume yesterday?", llm)
    assert result["route"] == "personal" and result["used_llm"] and result["sources"] == []
    assert (
        result["facts"]["yesterday"]["protein"] == 17.9
        and result["facts"]["yesterday"]["calories"] == 470.0
    )
    assert "17.9" in llm.calls[0]["prompt"] and "PERSONAL FACTS" in llm.calls[0]["prompt"]
    assert "KNOWLEDGE BASE PASSAGES: none" in llm.calls[0]["prompt"]
    assert "Never invent" in llm.calls[0]["system"] and "ONLY those numbers" in llm.calls[0]["system"]


def test_an_answer_with_invented_numbers_is_discarded():
    llm = FakeLLM("Yesterday you ate 150 g of protein, great job!")
    result = ask("How much protein did I consume yesterday?", llm)
    assert not result["used_llm"] and "discarded" in result["notice"]
    assert (
        "Here is what your food log shows" in result["text"]
        and "17.9 g" in result["text"]
        and "150" not in result["text"]
    )


def test_without_a_language_model_personal_questions_are_still_answered_from_the_data():
    result = ask("How much protein did I consume yesterday?", llm=None)
    assert not result["used_llm"] and "No Gemini API key" in result["notice"]
    assert "17.9 g" in result["text"] and "Daily targets" not in result["text"]
    assert "Daily targets: calories 2000 kcal" in ask("What is my daily target?", llm=None)["text"]
    assert "nothing was logged" in ask("What did I eat yesterday?", None, ctx=context([]))["text"]


def test_llm_errors_fall_back_to_facts_and_explain_why():
    llm = FakeLLM(error=LLMError("quota", "The Gemini free-tier limit was reached."))
    result = ask("Analyse my food consumption today.", llm)
    assert (
        not result["used_llm"]
        and "free-tier limit" in result["notice"]
        and "Here is what your food log shows" in result["text"]
    )
    assert result["facts"]["today"]["calories"] == 513.0


def test_general_answers_cite_only_real_sources():
    llm = FakeLLM("Pulses like dal are good protein sources [S1]. Soya is another [S9].")
    kb = FakeKnowledgeBase(PASSAGES)
    result = ask("What are good vegetarian protein sources?", llm, kb)
    assert result["used_llm"] and "[S9]" not in result["text"] and "[S1]" in result["text"]
    assert [s["label"] for s in result["sources"]] == ["S1"] and result["sources"][0][
        "url"
    ] == "https://example.org/vps"
    prompt = llm.calls[0]["prompt"]
    assert (
        "[S1] (Vegetarian protein sources - Test Org)" in prompt
        and "[S2]" in prompt
        and "USER QUESTION: What are good" in prompt
    )
    assert kb.questions == ["What are good vegetarian protein sources?"]


def test_without_citations_all_retrieved_passages_are_shown_as_sources():
    result = ask(
        "What is protein?", FakeLLM("Protein builds and repairs tissue."), FakeKnowledgeBase(PASSAGES)
    )
    assert [s["label"] for s in result["sources"]] == ["S1", "S2"]
    assert result["sources"][1]["organization"] == "WHO / FAO" and result["sources"][1]["score"] == 0.48


def test_general_question_the_knowledge_base_cannot_answer_does_not_call_the_model():
    llm = FakeLLM("should never be used")
    result = ask("What is dietary fibre?", llm, FakeKnowledgeBase([]))
    assert (
        result["text"] == prompts.NOT_IN_KNOWLEDGE_BASE and result["sources"] == [] and llm.calls == []
    )


def test_unavailable_knowledge_base_is_reported():
    broken = FakeKnowledgeBase(error=EmbeddingUnavailable("The embedding model could not be loaded."))
    result = ask("What is dietary fibre?", FakeLLM(), broken)
    assert result["text"] == prompts.NOT_IN_KNOWLEDGE_BASE and "could not be loaded" in result["notice"]
    assert "not available" in ask("What is dietary fibre?", FakeLLM(), None)["notice"]


def test_without_a_model_general_answers_show_the_best_passages():
    result = ask("What are good vegetarian protein sources?", None, FakeKnowledgeBase(PASSAGES))
    assert not result["used_llm"] and "Here are the most relevant passages" in result["text"]
    assert "Pulses such as dal and rajma" in result["text"] and len(result["sources"]) == 2


def test_questions_needing_both_sources_use_facts_and_passages():
    llm = FakeLLM("Dal and paneer are protein sources [S1].")
    result = ask("How can I increase my daily protein intake?", llm, FakeKnowledgeBase(PASSAGES))
    assert result["route"] == "both" and result["used_llm"]
    prompt = llm.calls[0]["prompt"]
    assert "23.3" in prompt and "[S1]" in prompt and "Protein today: 23.3 of 100" in prompt
    assert (
        "today" in result["facts"] and "comparison" in result["facts"] and len(result["sources"]) == 1
    )


def test_both_questions_still_answer_the_personal_part_when_nothing_relevant_is_found():
    result = ask("How can I improve my diet?", None, FakeKnowledgeBase([]))
    assert (
        "Here is what your food log shows" in result["text"] and "nothing relevant" in result["notice"]
    )


def test_greetings_and_off_topic_questions_never_reach_the_model():
    llm = FakeLLM("never")
    assert ask("hello", llm)["text"] == prompts.GREETING_REPLY
    assert ask("What is the capital of France?", llm)["text"] == prompts.OFF_TOPIC_REPLY
    assert ask("   ", llm)["text"] == "Please type a question." and llm.calls == []


def test_medical_questions_get_a_safety_note():
    result = ask(
        "I have diabetes, how can I eat more fibre?",
        FakeLLM("Eat more pulses [S1]."),
        FakeKnowledgeBase(PASSAGES),
    )
    assert result["text"].endswith(prompts.MEDICAL_NOTE)
    assert (
        prompts.MEDICAL_NOTE
        not in ask(
            "What are good vegetarian protein sources?",
            FakeLLM("Dal [S1]."),
            FakeKnowledgeBase(PASSAGES),
        )["text"]
    )


def test_follow_up_questions_keep_the_date_of_the_conversation():
    history = [
        {"role": "user", "content": "How much protein did I consume yesterday?"},
        {"role": "assistant", "content": "Yesterday you ate 17.9 g of protein."},
    ]
    follow_up = ask("How much am I missing?", None, history=history)
    assert follow_up["facts"]["comparison_label"] == "yesterday"
    protein = [row for row in follow_up["facts"]["comparison"] if row["nutrient"] == "protein"][0]
    assert (
        protein["consumed"] == 17.9
        and protein["remaining"] == 82.1
        and "remaining 82.1" in follow_up["text"]
    )
    assert ask("How much am I missing?", None)["facts"]["comparison_label"] == "today"


def test_food_suggestions_come_from_python_and_respect_the_diet():
    foods = get_default_foods()
    result = ask(
        "Which foods should I eat to get more protein?",
        FakeLLM("Try paneer."),
        ctx=context(foods=foods, diet="vegetarian"),
    )
    suggestions = result["facts"]["suggested_foods"]
    assert len(suggestions) > 0
    for item in suggestions:
        assert item["food_name"] not in (
            "Chicken breast (cooked)",
            "Chicken breast (raw)",
            "Rohu fish (raw)",
            "Salmon (cooked)",
            "Egg (boiled)",
        )
        assert "% of your remaining" in item["reason"]
    assert "Suggested food:" in chatbot.tools.facts_to_text(result["facts"])
    non_veg = ask(
        "Which foods should I eat to get more protein?",
        None,
        ctx=context(foods=foods, diet="non_vegetarian"),
    )
    assert "Chicken breast (cooked)" in [s["food_name"] for s in non_veg["facts"]["suggested_foods"]]


def test_only_the_recent_conversation_is_sent_to_the_model():
    history = []
    for number in range(10):
        history.append(
            {
                "role": "user" if number % 2 == 0 else "assistant",
                "content": "message number " + str(number),
            }
        )
    llm = FakeLLM("Fine.")
    ask("What is protein?", llm, FakeKnowledgeBase(PASSAGES), history=history)
    prompt = llm.calls[0]["prompt"]
    assert (
        "message number 9" in prompt
        and "message number 4" in prompt
        and "message number 3" not in prompt
    )


def test_citation_cleaning_and_source_list_helpers():
    text, cited = chatbot.clean_citations("One [S2]. Two [S1] [S2]. Fake [S7] [S0].", 2)
    assert cited == [2, 1] and "[S7]" not in text and "[S0]" not in text and "[S2]" in text
    assert chatbot.clean_citations("No citations here.", 3) == ("No citations here.", [])
    assert [s["label"] for s in chatbot.source_list(PASSAGES, [2])] == ["S2"]
    assert len(chatbot.source_list(PASSAGES, [])[0]["excerpt"]) <= 260


def test_most_needed_macro():
    targets = {"protein": 100, "carbs": 250, "fat": 65}
    assert chatbot._most_needed({"protein": 20, "carbs": 200, "fat": 60}, targets) == "protein"
    assert chatbot._most_needed({"protein": 90, "carbs": 50, "fat": 60}, targets) == "carbs"
