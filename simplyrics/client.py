"""SimpLyrics client and API communication logic."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

import ytmusicapi

from .config import (
    CONF_API_URL,
    CONF_FALLBACK_PLAIN,
    CONF_MIN_VOTE,
    CONF_PREFERRED_LANGS,
)

if TYPE_CHECKING:
    from music_assistant.mass import MusicAssistant

LOGGER = logging.getLogger(__name__)


class SimpLyricsClient:
    """Helper client for querying SimpLyrics API and YouTube Music."""

    def __init__(self, mass: MusicAssistant, config: Any) -> None:
        self.mass = mass
        self.config = config
        self._ytm: ytmusicapi.YTMusic | None = None
        self._lyrics_cache: dict[str, str | None] = {}

    def get_ytm(self) -> ytmusicapi.YTMusic:
        """Get or initialize ytmusicapi client."""
        if self._ytm is None:
            self._ytm = ytmusicapi.YTMusic()
        return self._ytm

    async def search_youtube_video_id(self, query: str) -> str | None:
        """Search YouTube Music for a video ID."""
        def _search():
            try:
                LOGGER.debug("Searching YouTube Music for query: %s", query)
                results = self.get_ytm().search(query=query, filter="songs", limit=3)
                if results and len(results) > 0:
                    return results[0].get("videoId")
            except Exception as e:
                LOGGER.warning("Error searching YouTube Music: %s", e)
            return None

        return await asyncio.to_thread(_search)

    def _cache_set(self, video_id: str, result: str | None) -> str | None:
        if len(self._lyrics_cache) > 1000:
            for _ in range(100):
                self._lyrics_cache.pop(next(iter(self._lyrics_cache)), None)
        self._lyrics_cache[video_id] = result
        return result

    async def fetch_lyrics(self, video_id: str) -> str | None:
        """Retrieve lyrics from SimpLyrics API with in-memory caching."""
        if video_id in self._lyrics_cache:
            return self._lyrics_cache[video_id]

        api_url = self.config.get_value(CONF_API_URL, "https://api-lyrics.simpmusic.org/v1").rstrip("/")
        min_vote = self.config.get_value(CONF_MIN_VOTE, 0)
        preferred_langs_str = self.config.get_value(CONF_PREFERRED_LANGS, "")
        preferred_langs = [lang.strip() for lang in preferred_langs_str.split(",") if lang.strip()]
        fallback_plain = self.config.get_value(CONF_FALLBACK_PLAIN, True)

        # 1. Attempt to fetch translated lyrics first if requested
        if preferred_langs:
            try:
                trans_url = f"{api_url}/lyrics/{video_id}/translations"
                LOGGER.debug("Checking translated lyrics: %s", trans_url)
                async with self.mass.http_session.get(trans_url) as resp:
                    if resp.status == 200:
                        trans_data = await resp.json()
                        if trans_data.get("success") and trans_data.get("data"):
                            for lang in preferred_langs:
                                for item in trans_data["data"]:
                                    if item.get("language", "").lower() == lang.lower():
                                        synced = item.get("syncedLyrics")
                                        if synced:
                                            return self._cache_set(video_id, synced)
                                        if fallback_plain and item.get("plainLyric"):
                                            return self._cache_set(video_id, item.get("plainLyric"))
            except Exception as e:
                LOGGER.debug("Error checking translations for %s: %s", video_id, e)

        # 2. Standard lyrics lookup
        try:
            url = f"{api_url}/lyrics/{video_id}"
            LOGGER.debug("Fetching SimpLyrics for video: %s", video_id)
            async with self.mass.http_session.get(url) as resp:
                if resp.status != 200:
                    LOGGER.warning("SimpLyrics API returned HTTP %s for video ID %s", resp.status, video_id)
                    return self._cache_set(video_id, None)

                result = await resp.json()
                if not result.get("success") or not result.get("data"):
                    LOGGER.debug("No lyrics payload found in SimpLyrics response.")
                    return self._cache_set(video_id, None)

                candidates = [
                    item for item in result["data"]
                    if item.get("vote", 0) >= min_vote
                ]

                if not candidates:
                    LOGGER.debug("No lyrics candidates met the minimum upvote threshold.")
                    return self._cache_set(video_id, None)

                candidates.sort(key=lambda x: x.get("vote", 0), reverse=True)
                best = candidates[0]

                synced = best.get("syncedLyrics")
                if synced:
                    return self._cache_set(video_id, synced)

                if fallback_plain:
                    plain = best.get("plainLyric")
                    if plain:
                        return self._cache_set(video_id, plain)

        except Exception as e:
            LOGGER.warning("Error fetching SimpLyrics: %s", e)

        return self._cache_set(video_id, None)
