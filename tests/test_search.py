import json
from datetime import date
from io import BytesIO
from urllib.parse import parse_qs, urlparse

import app
from app import grep_lines, parse_date_from_filename


def test_parse_date_from_filename_accepts_supported_separators() -> None:
    assert parse_date_from_filename("news-2026-12-28.md") == date(2026, 12, 28)
    assert parse_date_from_filename("news_2026_12_28.md") == date(2026, 12, 28)
    assert parse_date_from_filename("news-20261228.md") == date(2026, 12, 28)


def test_parse_date_from_filename_skips_invalid_date_and_finds_next_valid_date() -> None:
    assert parse_date_from_filename("news-2026-02-30-2026-03-01.md") == date(
        2026, 3, 1
    )


def test_parse_date_from_filename_returns_none_when_no_valid_date_is_present() -> None:
    assert parse_date_from_filename("news-2026-02-30.md") is None
    assert parse_date_from_filename("news-without-date.md") is None


def test_grep_lines_matches_case_insensitively_and_ignores_blank_lines() -> None:
    content = "  France wins  \n\nA different story\n france report "

    assert grep_lines(content, " FRANCE ") == ["France wins", "france report"]


def test_grep_lines_matches_related_terms() -> None:
    content = "French report\nGallic history\nOther news"

    assert grep_lines(content, "France", ("french", "gallic")) == [
        "French report",
        "Gallic history",
    ]


def test_grep_lines_matches_typo_tolerantly() -> None:
    assert grep_lines("Frnace report\nSpain report", "France") == ["Frnace report"]


def test_grep_lines_with_empty_keyword_returns_all_nonblank_lines() -> None:
    assert grep_lines(" first \n\n second ", "") == ["first", "second"]


def test_get_datamuse_terms_requests_meaning_related_terms(monkeypatch) -> None:
    def fake_urlopen(url: str, timeout: int) -> BytesIO:
        parsed_url = urlparse(url)
        assert parsed_url.netloc == "api.datamuse.com"
        assert timeout == 5
        assert parse_qs(parsed_url.query) == {"ml": ["france"], "max": ["20"]}
        return BytesIO(
            json.dumps(
                [
                    {"word": "France"},
                    {"word": "Gallic"},
                    {"word": "fr"},
                    {"word": "Francophone"},
                ]
            ).encode()
        )

    monkeypatch.setattr(app, "urlopen", fake_urlopen)
    app.get_datamuse_terms.clear()

    assert app.get_datamuse_terms(" France ") == ("gallic", "francophone")
