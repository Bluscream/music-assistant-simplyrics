"""SimpLyrics metadata provider."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, override

import requests
import ytmusicapi
from aiohttp import ClientError, ClientTimeout
from music_assistant.constants import MASS_USER_AGENT
from music_assistant.controllers.cache import use_cache
from music_assistant.helpers.lyrics import extract_lrc_lyrics
from music_assistant.helpers.throttle_retry import ThrottlerManager, parse_retry_after, throttle_with_retries
from music_assistant.models.metadata_provider import MetadataProvider
from music_assistant_models.errors import LoginFailed, RateLimited, ResourceTemporarilyUnavailable
from music_assistant_models.media_items import MediaItemMetadata
from ytmusicapi.exceptions import YTMusicError

from .config import (
    CONF_API_URL,
    CONF_ENABLE_SEARCH,
    CONF_FALLBACK_PLAIN,
    CONF_MIN_VOTE,
    CONF_PREFERRED_LANGS,
    CONFIG_ENTRIES,
    DEFAULT_API_URL,
)
from .matching import MAX_DURATION_DIFFERENCE, mapped_video_id, matching_video_id

if TYPE_CHECKING:
    from music_assistant_models.config_entries import ConfigEntry
    from music_assistant_models.media_items import Track

CACHE_SECONDS = 14 * 24 * 3600
REQUEST_TIMEOUT = 10
# After LRCLIB, which has 50.
PRIORITY = 60


class SimpLyricsProvider(MetadataProvider):
    """Lyrics from the SimpMusic API, which stores them by YouTube video id."""

    throttler: ThrottlerManager

    @property
    @override
    def priority(self) -> int:
        """Lower is asked first."""
        return PRIORITY

    @override
    async def get_config_entries(self) -> tuple[ConfigEntry, ...]:
        """Return the options of this provider."""
        return CONFIG_ENTRIES

    @override
    async def handle_async_init(self) -> None:
        """Handle async initialization of the provider."""
        # A background scan tries once: Music Assistant comes back to the track later.
        self.throttler = ThrottlerManager(rate_limit=2, period=1, retry_attempts=2, low_priority_retry_attempts=1)

    @override
    async def get_track_metadata(self, track: Track) -> MediaItemMetadata | None:
        """Retrieve lyrics for a track, synced ones if there are any."""
        # Plain lyrics from another provider must not stop the search for synced ones.
        if track.metadata.lrc_lyrics:
            return None
        video_id = mapped_video_id(track) or await self._search_video_id(track)
        if not video_id:
            self.logger.debug("No YouTube video for %s", track.name)
            return None

        synced = await self._translated(video_id)
        plain = None
        if not synced:
            candidates = await self._get_data(video_id)
            synced, plain = pick_lyrics(candidates, self._min_vote(), round(track.duration or 0))
        if not synced and (not plain or track.metadata.lyrics or not self._flag(CONF_FALLBACK_PLAIN, default=True)):
            return None
        self.logger.debug("Found %s lyrics for %s", "synced" if synced else "plain", track.name)
        return MediaItemMetadata(lyrics=plain, lrc_lyrics=synced)

    async def _translated(self, video_id: str) -> str | None:
        languages = str(self.config.get_value(CONF_PREFERRED_LANGS, default="") or "")
        for language in filter(None, (code.strip().lower() for code in languages.split(","))):
            for item in await self._get_data(f"translated/{video_id}/{language}"):
                if synced := extract_lrc_lyrics(item.get("translatedLyric")):
                    return synced
        return None

    async def _search_video_id(self, track: Track) -> str | None:
        if not self._flag(CONF_ENABLE_SEARCH, default=False) or not track.artists or not track.name:
            return None
        query = " ".join(part for part in (track.artists[0].name, track.name, track.version) if part)
        return matching_video_id(await self._search(query), track)

    @use_cache(CACHE_SECONDS)
    @throttle_with_retries
    async def _search(self, query: str) -> list[dict[str, Any]]:
        try:
            results = await asyncio.to_thread(_search_songs, query)
        except (YTMusicError, requests.RequestException, KeyError, IndexError, TypeError) as err:
            msg = f"YouTube Music search failed: {str(err) or type(err).__name__}"
            raise ResourceTemporarilyUnavailable(msg) from err
        return [{key: r.get(key) for key in ("videoId", "title", "artists", "duration_seconds")} for r in results]

    @use_cache(CACHE_SECONDS)
    @throttle_with_retries
    async def _get_data(self, path: str) -> list[dict[str, Any]]:
        """Request ``/<video id>`` or ``/translated/<video id>/<language>``; an empty list means no lyrics."""
        base_url = str(self.config.get_value(CONF_API_URL, default="") or DEFAULT_API_URL).rstrip("/")
        try:
            async with self.mass.http_session.get(
                f"{base_url}/{path}",
                headers={"User-Agent": MASS_USER_AGENT, "Accept": "application/json"},
                timeout=ClientTimeout(total=REQUEST_TIMEOUT),
            ) as response:
                if response.status in (204, 404):
                    return []
                if response.status in (401, 403):
                    # Every request would fail the same way, so stop instead of asking for every track.
                    msg = "The SimpLyrics API refuses this client. The official API only serves SimpMusic's own apps."
                    self.unload_with_error(LoginFailed(msg))
                    raise ResourceTemporarilyUnavailable(msg)
                if response.status == 429:  # noqa: PLR2004  HTTP Too Many Requests
                    msg = "SimpLyrics rate limit"
                    raise RateLimited(msg, backoff_time=parse_retry_after(response.headers.get("Retry-After")))
                response.raise_for_status()
                data = (await response.json()).get("data")
        except (ClientError, TimeoutError, ValueError) as err:
            msg = f"SimpLyrics request failed: {str(err) or type(err).__name__}"
            raise ResourceTemporarilyUnavailable(msg) from err
        items = data if isinstance(data, list) else [data]
        return [item for item in items if isinstance(item, dict)]

    def _flag(self, key: str, *, default: bool) -> bool:
        return bool(self.config.get_value(key, default=default))

    def _min_vote(self) -> int:
        return int(str(self.config.get_value(CONF_MIN_VOTE, default=0) or 0))


def _search_songs(query: str) -> list[dict[str, Any]]:
    return list(ytmusicapi.YTMusic().search(query, filter="songs", limit=5))


def pick_lyrics(candidates: list[dict[str, Any]], min_vote: int, duration: int) -> tuple[str | None, str | None]:
    """Return the best (synced, plain) lyrics: the best-voted synced ones win over any plain ones."""

    def is_usable(item: dict[str, Any]) -> bool:
        seconds = item.get("durationSeconds") or 0
        is_same_length = not seconds or not duration or abs(seconds - duration) <= MAX_DURATION_DIFFERENCE
        return is_same_length and (item.get("vote") or 0) >= min_vote

    ranked = sorted(filter(is_usable, candidates), key=lambda item: item.get("vote") or 0, reverse=True)
    synced = next((lrc for item in ranked if (lrc := extract_lrc_lyrics(item.get("syncedLyrics")))), None)
    plain = next((text for item in ranked if (text := item.get("plainLyric"))), None)
    return synced, None if synced else plain
