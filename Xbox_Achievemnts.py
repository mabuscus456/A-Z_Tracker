from os import getenv
from typing import Any

from dotenv import load_dotenv

from xbl_api import XblClient

load_dotenv()

api_key = getenv("XBL_API_KEY")
if not api_key:
    raise SystemExit("Set XBL_API_KEY in your .env or environment before running this script.")

client = XblClient(api_key=api_key, language="en-US")


def _normalize(text: str) -> str:
    """Normalize text for case-insensitive fuzzy matching."""
    return "".join(ch.lower() if ch.isalnum() else " " for ch in text)


def _best_title_match(all_titles: list[dict[str, Any]], query: str) -> dict[str, Any] | None:
    """Return the best matching Xbox title object for a query."""
    normalized_query = _normalize(query)
    typo_aliases = {
        "fry": "far",
    }
    query_tokens = [typo_aliases.get(token, token) for token in normalized_query.split() if token]
    if not query_tokens:
        return None

    best_match: dict[str, Any] | None = None
    best_score = -1

    for title in all_titles:
        title_name = str(title.get("name") or "")
        normalized_name = _normalize(title_name)
        score = sum(1 for token in query_tokens if token in normalized_name)

        if score > best_score:
            best_score = score
            best_match = title

    if best_score != len(query_tokens):
        return None
    return best_match


def get_achievement_progress_for_titles(title_queries: list[str]) -> dict[str, dict[str, Any] | None]:
    """Return a mapping of requested title query -> Xbox achievement progress details."""
    data = client.achievements_v2()
    all_titles = data.get("titles", []) if isinstance(data, dict) else []

    progress_by_query: dict[str, dict[str, Any] | None] = {}
    for query in title_queries:
        matched_title = _best_title_match(all_titles, query)
        if matched_title is None:
            progress_by_query[query] = None
            continue

        achievement = matched_title.get("achievement") or {}
        progress_by_query[query] = {
            "matched_title": matched_title.get("name"),
            "title_id": matched_title.get("titleId"),
            "service_config_id": matched_title.get("serviceConfigId"),
            "progress_percentage": achievement.get("progressPercentage"),
            "current_achievements": achievement.get("currentAchievements"),
            "total_achievements": achievement.get("totalAchievements"),
            "current_gamerscore": achievement.get("currentGamerscore"),
            "total_gamerscore": achievement.get("totalGamerscore"),
        }

    return progress_by_query


def print_progress_results(results: dict[str, dict[str, Any] | None]) -> None:
    """Render human-readable Xbox achievement progress results."""
    for query, result in results.items():
        print(f"\nRequested title: {query}")
        if result is None:
            print("No matching title found.")
            continue

        print(f"Matched title: {result['matched_title']}")
        print(f"Title ID: {result['title_id']}")
        print(f"Service Config ID: {result['service_config_id']}")
        print(f"Progress: {result['progress_percentage']}%")
        print(
            f"Achievements: {result['current_achievements']}/{result['total_achievements']}"
        )
        print(f"Gamerscore: {result['current_gamerscore']}/{result['total_gamerscore']}")


if __name__ == "__main__":
    target_titles = ["Fry Cry 6", "Destiny 2"]
    results = get_achievement_progress_for_titles(target_titles)
    print_progress_results(results)