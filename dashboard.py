import ast
import json
import re
import string
from os import getenv
from pathlib import Path
from typing import Any

import streamlit as st
from dotenv import load_dotenv

from Playstation_Trophies import get_title_progress_for_list
from Xbox_Achievemnts import get_achievement_progress_for_titles


load_dotenv()
ENV_PATH = Path(__file__).resolve().with_name(".env")


def _parse_env_list(var_name: str) -> list[str]:
    """Parse a list from env (supports Python-list string or comma-separated text)."""
    raw = getenv(var_name, "")
    if not raw.strip():
        return []

    try:
        parsed = ast.literal_eval(raw)
        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if str(item).strip()]
    except (ValueError, SyntaxError):
        pass

    return [item.strip() for item in raw.split(",") if item.strip()]


def _first_letter(text: str) -> str | None:
    for ch in text.strip():
        if ch.isalpha():
            return ch.upper()
    return None


def _to_percent(value: Any) -> int:
    try:
        pct = int(float(value))
    except (TypeError, ValueError):
        return 0
    return max(0, min(100, pct))


def _index_by_letter(titles: list[str]) -> dict[str, str]:
    """Map first letter -> title query (first title wins if duplicates exist)."""
    letter_map: dict[str, str] = {}
    for title in titles:
        letter = _first_letter(title)
        if letter and letter in string.ascii_uppercase and letter not in letter_map:
            letter_map[letter] = title
    return letter_map


def _parse_editor_list(text: str) -> list[str]:
    """Parse title entries from the editor (one per line, comma is also accepted)."""
    raw_items: list[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        raw_items.extend(part.strip() for part in line.split(","))
    return [item for item in raw_items if item]


def _serialize_env_list(values: list[str]) -> str:
    """Serialize list in a .env-safe Python list format."""
    return json.dumps(values, ensure_ascii=True)


def _upsert_env_key(lines: list[str], key: str, value: str) -> list[str]:
    pattern = re.compile(rf"^\s*{re.escape(key)}\s*=")
    replacement = f"{key} = {value}\n"

    updated_lines: list[str] = []
    found = False
    for line in lines:
        if pattern.match(line):
            updated_lines.append(replacement)
            found = True
        else:
            updated_lines.append(line)

    if not found:
        if updated_lines and updated_lines[-1].strip() != "":
            updated_lines.append("\n")
        updated_lines.append(replacement)

    return updated_lines


def _save_lists_to_env(marcus_titles: list[str], zach_titles: list[str]) -> None:
    if ENV_PATH.exists():
        lines = ENV_PATH.read_text(encoding="utf-8").splitlines(keepends=True)
    else:
        lines = []

    lines = _upsert_env_key(lines, "MARCUS_LIST", _serialize_env_list(marcus_titles))
    lines = _upsert_env_key(lines, "ZACH_LIST", _serialize_env_list(zach_titles))
    ENV_PATH.write_text("".join(lines), encoding="utf-8")

    load_dotenv(dotenv_path=ENV_PATH, override=True)


@st.cache_data(ttl=300)
def _load_data(marcus_titles: list[str], zach_titles: list[str], zach_online_id: str) -> tuple[
    dict[str, dict[str, Any] | None], dict[str, dict[str, Any] | None]
]:
    marcus_results = get_achievement_progress_for_titles(marcus_titles)
    zach_results = get_title_progress_for_list(target_online_id=zach_online_id, title_queries=zach_titles)
    return marcus_results, zach_results


st.set_page_config(page_title="A-Z Progress Dashboard", layout="wide")
st.title("Now I know my A-B-Cs: Marcus & Zach Game Progress")
st.caption("Track Xbox and PlayStation game progress for Marcus and Zach.")

zach_online_id = getenv("ZACH_ONLINE_ID", "ZachyWacky99")
marcus_titles = _parse_env_list("MARCUS_LIST")
zach_titles = _parse_env_list("ZACH_LIST")

with st.expander("Edit Title Lists", expanded=False):
    st.caption("Enter one game per line. You can also separate values with commas.")

    marcus_text = st.text_area(
        "MARCUS_LIST",
        value="\n".join(marcus_titles),
        height=180,
        key="marcus_list_editor",
    )
    zach_text = st.text_area(
        "ZACH_LIST",
        value="\n".join(zach_titles),
        height=180,
        key="zach_list_editor",
    )

    save_col, info_col = st.columns([1, 3])
    with save_col:
        if st.button("Save Lists to .env", type="primary"):
            new_marcus = _parse_editor_list(marcus_text)
            new_zach = _parse_editor_list(zach_text)
            _save_lists_to_env(new_marcus, new_zach)
            st.cache_data.clear()
            st.success("Saved to .env")
            st.rerun()
    with info_col:
        st.caption("Saving updates only MARCUS_LIST and ZACH_LIST. Other .env values are preserved.")

with st.spinner("Loading title progress..."):
    marcus_results, zach_results = _load_data(marcus_titles, zach_titles, zach_online_id)

marcus_by_letter = _index_by_letter(marcus_titles)
zach_by_letter = _index_by_letter(zach_titles)

col1, col2, col3 = st.columns(3)
col1.metric("Marcus Assigned", f"{len(marcus_by_letter)}/26")
col2.metric("Zach Assigned", f"{len(zach_by_letter)}/26")
col3.metric("Letters Remaining", f"{26 - len(set(marcus_by_letter) | set(zach_by_letter))}")

st.divider()

for letter in string.ascii_uppercase:
    left, mid, right = st.columns([1, 4, 4])
    mid_title_query = marcus_by_letter.get(letter)
    right_title_query = zach_by_letter.get(letter)

    left.markdown(f"### {letter}")

    with mid:
        st.markdown("**Marcus (Xbox)**")
        if not mid_title_query:
            st.caption("No game assigned yet")
        else:
            result = marcus_results.get(mid_title_query)
            if result is None:
                st.caption(f"Requested: {mid_title_query}")
                st.warning("No matching Xbox title found")
            else:
                pct = _to_percent(result.get("progress_percentage"))
                st.caption(f"Requested: {mid_title_query}")
                st.write(result.get("matched_title"))
                st.progress(pct / 100.0, text=f"{pct}%")

    with right:
        st.markdown("**Zach (PlayStation)**")
        if not right_title_query:
            st.caption("No game assigned yet")
        else:
            result = zach_results.get(right_title_query)
            if result is None:
                st.caption(f"Requested: {right_title_query}")
                st.warning("No matching PlayStation title found")
            else:
                pct = _to_percent(result.get("progress"))
                st.caption(f"Requested: {right_title_query}")
                st.write(result.get("matched_title"))
                st.progress(pct / 100.0, text=f"{pct}%")

    st.divider()
