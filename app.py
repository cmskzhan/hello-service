import json
import os
import re
import tempfile
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import streamlit as st
from mega.errors import RequestError, ValidationError
from rapidfuzz import fuzz

from dataStorage2megaNZ import MegaNotLoggedInError, MegaNZClient

# Matches YYYY-MM-DD, YYYY_MM_DD, or YYYYMMDD inside a filename.
DATE_IN_FILENAME_RE = re.compile(r"(?<!\d)(\d{4})[-_]?(\d{2})[-_]?(\d{2})(?!\d)")
DATAMUSE_API_URL = "https://api.datamuse.com/words"
MAX_DATAMUSE_TERMS = 10
FUZZY_MATCH_SCORE = 80


def parse_date_from_filename(filename: str) -> date | None:
    for match in DATE_IN_FILENAME_RE.finditer(filename):
        year, month, day = map(int, match.groups())
        try:
            return date(year, month, day)
        except ValueError:
            continue
    return None


def get_mega_credentials() -> tuple[str, str]:
    email = os.getenv("MEGA_EMAIL")
    password = os.getenv("MEGA_PASSWORD")
    if email and password:
        return email, password

    raise ValueError(
        "MEGA credentials not found. Set MEGA_EMAIL and MEGA_PASSWORD environment "
        "variables (for example in .env and run with `uv run --env-file .env`)."
    )


@st.cache_resource(show_spinner="Connecting to MEGA...")
def get_mega_client() -> MegaNZClient:
    email, password = get_mega_credentials()
    client = MegaNZClient(email, password)
    client.login()
    return client


@st.cache_data(ttl=300, show_spinner="Listing markdown files from MEGA...")
def list_markdown_files() -> list[dict]:
    client = get_mega_client()
    raw_files = client.m.get_files()
    md_files = []

    for file_id, file_info in raw_files.items():
        if file_info.get("t") == 1:  # Skip folders
            continue
        file_name = file_info.get("a", {}).get("n")
        if not file_name or not file_name.lower().endswith(".md"):
            continue
        file_date = parse_date_from_filename(file_name)
        if file_date is not None:
            md_files.append(
                {
                    "id": file_id,
                    "name": file_name,
                    "date": file_date,
                }
            )

    md_files.sort(key=lambda item: (item["date"], item["name"]), reverse=True)
    return md_files


@st.cache_data(ttl=300, show_spinner=False)
def download_markdown_content(file_id: str, file_name: str) -> str:
    client = get_mega_client()
    raw_files = client.m.get_files()
    file_info = raw_files.get(file_id)
    if not file_info:
        return ""

    with tempfile.TemporaryDirectory() as tmp_dir:
        downloaded_path = client.m.download((file_id, file_info), dest_path=tmp_dir)
        return Path(downloaded_path).read_text(encoding="utf-8", errors="replace")


@st.cache_data(ttl=86400, show_spinner=False)
def get_datamuse_terms(keyword: str) -> tuple[str, ...]:
    needle = keyword.strip().casefold()
    if not needle:
        return ()

    query = urlencode({"ml": needle, "max": MAX_DATAMUSE_TERMS * 2})
    try:
        with urlopen(f"{DATAMUSE_API_URL}?{query}", timeout=5) as response:
            results = json.loads(response.read())
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Datamuse request failed: {exc}") from exc

    if not isinstance(results, list):
        raise TypeError("Datamuse returned an invalid response.")

    terms = []
    for result in results:
        if not isinstance(result, dict) or not isinstance(result.get("word"), str):
            raise TypeError("Datamuse returned an invalid word entry.")
        term = result["word"].strip().casefold()
        if len(term) < 4 or term == needle or term in terms:
            continue
        terms.append(term)
        if len(terms) == MAX_DATAMUSE_TERMS:
            break
    return tuple(terms)


def grep_lines(
    content: str, keyword: str, related_terms: tuple[str, ...] = ()
) -> list[str]:
    needle = keyword.strip().casefold()
    terms = tuple(
        dict.fromkeys(
            term.strip().casefold() for term in (needle, *related_terms) if term.strip()
        )
    )
    matches = []
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        normalized_line = stripped.casefold()
        if not needle or any(
            term in normalized_line
            or (
                len(term) >= 4
                and fuzz.partial_ratio(
                    term, normalized_line, score_cutoff=FUZZY_MATCH_SCORE
                )
                >= FUZZY_MATCH_SCORE
            )
            for term in terms
        ):
            matches.append(stripped)
    return matches


def main() -> None:
    st.set_page_config(page_title="News Search", layout="wide")
    st.title("NYT and FT News Search")

    default_end = date.today()
    default_start = default_end - timedelta(days=7)

    col_query, col_dates = st.columns([2, 1])
    with col_query:
        keyword = st.text_input(
            "Search keyword",
            placeholder="e.g. france",
        )
    with col_dates:
        date_range = st.date_input(
            "Date range",
            value=(default_start, default_end),
        )

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_date, end_date = date_range
    elif isinstance(date_range, tuple) and len(date_range) == 1:
        start_date = end_date = date_range[0]
    else:
        start_date = end_date = date_range

    if not st.button("Search", type="primary"):
        st.caption(
            "Enter a keyword (optional), pick a date range, and click **Search**."
        )
        return

    if start_date > end_date:
        st.error("Start date must be on or before end date.")
        return

    try:
        all_md_files = list_markdown_files()
    except (
        MegaNotLoggedInError,
        RequestError,
        ValidationError,
        RuntimeError,
        ValueError,
        OSError,
    ) as exc:
        st.error(f"Could not read files from MEGA: {exc}")
        return

    matching_files = [f for f in all_md_files if start_date <= f["date"] <= end_date]

    if not matching_files:
        st.info(f"No markdown files found between {start_date} and {end_date}.")
        return

    related_terms: tuple[str, ...] = ()
    if keyword.strip():
        try:
            related_terms = get_datamuse_terms(keyword)
        except (RuntimeError, TypeError) as exc:
            st.warning(
                f"Could not expand the search with Datamuse: {exc} "
                "Continuing with the entered keyword."
            )
        if related_terms:
            st.caption(f"Related terms: {', '.join(related_terms)}")

    total_matches = 0
    results_by_file: list[tuple[dict, list[str]]] = []

    with st.spinner(f"Searching {len(matching_files)} file(s)..."):
        for file_meta in matching_files:
            content = download_markdown_content(file_meta["id"], file_meta["name"])
            lines = grep_lines(content, keyword, related_terms)
            if lines:
                results_by_file.append((file_meta, lines))
                total_matches += len(lines)

    if not results_by_file:
        st.info(
            f"No matches for '{keyword}' across {len(matching_files)} file(s) "
            f"({start_date} to {end_date})."
        )
        return

    st.success(
        f"Found {total_matches} match(es) in {len(results_by_file)} file(s) "
        f"({start_date} to {end_date})."
    )

    for file_meta, lines in results_by_file:
        with st.expander(
            f"{file_meta['name']} ({file_meta['date']}) — {len(lines)} match(es)",
            expanded=True,
        ):
            for line in lines:
                st.markdown(line)


if __name__ == "__main__":
    main()
