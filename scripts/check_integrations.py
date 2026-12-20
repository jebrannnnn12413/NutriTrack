"""Explicit live checks. No accounts or real food logs are read."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai.config import get_secret


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usda", action="store_true", help="Search USDA for apple")
    parser.add_argument("--gemini", action="store_true", help="Send a short test prompt to Gemini")
    parser.add_argument(
        "--rag", action="store_true", help="Build a temporary index and run semantic search"
    )
    parser.add_argument("--photo", type=Path, help="Run inference on a local food image")
    args = parser.parse_args()
    if not any(vars(args).values()):
        parser.print_help()
        return 0
    errors = []
    if args.usda:
        from services.nutrition_api import SearchError, search_foods

        try:
            foods = search_foods("apple", get_secret("USDA_API_KEY"))
            if not foods:
                raise SearchError("No matches for apple")
            print("USDA returned", len(foods), "usable records")
        except SearchError as exc:
            errors.append(str(exc))
    if args.gemini:
        from ai.llm_client import LLMError, create_llm_client

        client, status = create_llm_client()
        if not client:
            errors.append(status)
        else:
            try:
                client.generate("Connection test", "Reply with OK.")
                print("Received a Gemini response from", client.model)
            except LLMError as exc:
                errors.append(exc.message)
    if args.rag:
        from ai.search import note_count, retrieve

        hits, mode = retrieve("What are good vegetarian protein sources?", deep=True)
        print(note_count(), "nutrition notes.", mode)
        if "Hybrid" not in mode or not hits or "vegetarian" not in hits[0]["title"].lower():
            errors.append("Check your semantic model and the top vegetarian protein result.")
        else:
            print(hits[0]["title"], hits[0]["score"])
    if args.photo:
        from vision import scanner
        from vision.food_recognition import PhotoError

        try:
            result = scanner.identify(args.photo.read_bytes())
            print(result["status"], result["choices"], result["message"])
            if result["status"] == "single":
                errors.append("The second model was unavailable.")
        except (OSError, PhotoError) as exc:
            errors.append(str(exc))
    for message in errors:
        print("FAILED", message)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
