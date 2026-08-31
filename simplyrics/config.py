"""Configuration schema for SimpLyrics."""

from __future__ import annotations

from typing import TYPE_CHECKING

from music_assistant_models.config_entries import ConfigEntry
from music_assistant_models.enums import ConfigEntryType

if TYPE_CHECKING:
    from music_assistant.mass import MusicAssistant
    from music_assistant_models.config_entries import ConfigValueType

CONF_API_URL = "api_url"
CONF_ENABLE_SEARCH = "enable_search"
CONF_MIN_VOTE = "min_vote"
CONF_PREFERRED_LANGS = "preferred_langs"
CONF_FALLBACK_PLAIN = "fallback_plain"


async def get_config_entries(
    mass: MusicAssistant,
    instance_id: str | None = None,
    action: str | None = None,
    values: dict[str, ConfigValueType] | None = None,
) -> tuple[ConfigEntry, ...]:
    """Return Config entries to setup this provider."""
    return (
        ConfigEntry(
            key=CONF_API_URL,
            type=ConfigEntryType.STRING,
            label="SimpLyrics API URL",
            description="Base URL for the SimpLyrics API (v1).",
            default_value="https://api-lyrics.simpmusic.org/v1",
            required=True,
        ),
        ConfigEntry(
            key=CONF_ENABLE_SEARCH,
            type=ConfigEntryType.BOOLEAN,
            label="Search YouTube for Video ID",
            description="If enabled, search YouTube Music when a track does not have a YouTube/YTMusic provider mapping.",
            default_value=False,
            required=True,
        ),
        ConfigEntry(
            key=CONF_MIN_VOTE,
            type=ConfigEntryType.INTEGER,
            label="Minimum Upvote Score",
            description="Only accept lyrics with an upvote score greater than or equal to this threshold.",
            default_value=0,
            required=True,
        ),
        ConfigEntry(
            key=CONF_PREFERRED_LANGS,
            type=ConfigEntryType.STRING,
            label="Preferred Translation Languages",
            description="Comma-separated language codes in priority order for translated lyrics (e.g. 'en,de,es'). Leave empty to disable translations.",
            default_value="",
            required=False,
        ),
        ConfigEntry(
            key=CONF_FALLBACK_PLAIN,
            type=ConfigEntryType.BOOLEAN,
            label="Fallback to Plain Lyrics",
            description="Allow returning plain/unsynced lyrics if synced lyrics are not available.",
            default_value=True,
            required=True,
        ),
    )
