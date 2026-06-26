from os import getenv
from typing import Any

from dotenv import load_dotenv

from psnawp_api import PSNAWP

load_dotenv()


psnawp = PSNAWP(getenv("NPSSO_CODE", "NPSSO_CODE"))


def _normalize(text: str) -> str:
    """Normalize a game title for case-insensitive fuzzy matching."""
    return "".join(ch.lower() if ch.isalnum() else " " for ch in text)


def _best_title_match(all_titles: list[Any], query: str) -> Any | None:
    """Return the best matching trophy title object for the given query."""
    normalized_query = _normalize(query)
    typo_aliases = {
        "fry": "far",
    }
    query_tokens = [typo_aliases.get(token, token) for token in normalized_query.split() if token]
    if not query_tokens:
        return None

    best_match = None
    best_score = -1

    for title in all_titles:
        title_name = title.title_name or ""
        normalized_name = _normalize(title_name)
        score = sum(1 for token in query_tokens if token in normalized_name)

        if score > best_score:
            best_score = score
            best_match = title

    # Require all query tokens to match to avoid bad matches.
    if best_score != len(query_tokens):
        return None
    return best_match


def get_title_progress_for_list(target_online_id: str, title_queries: list[str]) -> dict[str, dict[str, Any] | None]:
    """Return a mapping of requested title query -> trophy progress details."""
    user = psnawp.user(online_id=target_online_id)
    all_titles = list(user.trophy_titles(limit=500))

    progress_by_query: dict[str, dict[str, Any] | None] = {}
    for query in title_queries:
        matched_title = _best_title_match(all_titles, query)
        if matched_title is None:
            progress_by_query[query] = None
            continue

        progress_by_query[query] = {
            "matched_title": matched_title.title_name,
            "np_communication_id": matched_title.np_communication_id,
            "progress": matched_title.progress,
            "earned_trophies": matched_title.earned_trophies,
            "defined_trophies": matched_title.defined_trophies,
        }

    return progress_by_query


def print_progress_results(target_online_id: str, results: dict[str, dict[str, Any] | None]) -> None:
    """Render human-readable progress results."""
    print(f"User: {target_online_id}")
    for query, result in results.items():
        print(f"\nRequested title: {query}")
        if result is None:
            print("No matching title found.")
            continue

        print(f"Matched title: {result['matched_title']}")
        print(f"NP Communication ID: {result['np_communication_id']}")
        print(f"Progress: {result['progress']}%")
        print(f"Earned: {result['earned_trophies']}")
        print(f"Total: {result['defined_trophies']}")


if __name__ == "__main__":
    target_online_id = "ZachyWacky99"
    target_titles = ["Fry Cry 3", "Horizon Zero Dawn Remastered"]

    results = get_title_progress_for_list(target_online_id=target_online_id, title_queries=target_titles)
    print_progress_results(target_online_id=target_online_id, results=results)