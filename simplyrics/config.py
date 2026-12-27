"""Configuration schema for SimpLyrics."""

from __future__ import annotations

from music_assistant_models.config_entries import ConfigEntry
from music_assistant_models.enums import ConfigEntryType

CONF_API_URL = "api_url"
CONF_ENABLE_SEARCH = "enable_search"
CONF_MIN_VOTE = "min_vote"
CONF_PREFERRED_LANGS = "preferred_langs"
CONF_FALLBACK_PLAIN = "fallback_plain"

DEFAULT_API_URL = "https://api-lyrics.simpmusic.org/v1"

CONFIG_ENTRIES = (
    ConfigEntry(
        key=CONF_API_URL,
        type=ConfigEntryType.STRING,
        label="SimpLyrics API URL",
        description="Base URL of the API (v1). The official one only answers SimpMusic's own apps, so this needs an instance that accepts you.",
        default_value=DEFAULT_API_URL,
        required=False,
    ),
    ConfigEntry(
        key=CONF_ENABLE_SEARCH,
        type=ConfigEntryType.BOOLEAN,
        label="Search YouTube Music for other tracks",
        description="Also look up tracks that do not come from YouTube. Only a result with the same title, artist, version and length is used.",
        default_value=False,
        required=False,
    ),
    ConfigEntry(
        key=CONF_MIN_VOTE,
        type=ConfigEntryType.INTEGER,
        label="Minimum upvote score",
        description="Only accept lyrics with at least this score.",
        default_value=0,
        required=False,
    ),
    ConfigEntry(
        key=CONF_PREFERRED_LANGS,
        type=ConfigEntryType.STRING,
        label="Show translations in",
        description="Comma-separated language codes in priority order (e.g. 'en,de'). A translation then replaces the original lyrics. Leave empty for the original lyrics.",
        default_value="",
        required=False,
    ),
    ConfigEntry(
        key=CONF_FALLBACK_PLAIN,
        type=ConfigEntryType.BOOLEAN,
        label="Fall back to plain lyrics",
        description="Return lyrics without timing when there are no synced ones.",
        default_value=True,
        required=False,
    ),
)
