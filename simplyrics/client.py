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

    async def fetch_lyrics(self, video_id: str) -> str | None:
        """Retrieve lyrics from SimpLyrics API."""
        api_url = self.config.get_value(CONF_API_URL, "https://api-lyrics.simpmusic.org/v1").rstrip("/")
        min_vote = self.config.get_value(CONF_MIN_VOTE, 0)
        preferred_langs_str = self.config.get_value(CONF_PREFERRED_LANGS, "")
        preferred_langs = [lang.strip() for lang in preferred_langs_str.split(",") if lang.strip()]
        fallback_plain = self.config.get_value(CONF_FALLBACK_PLAIN, True)

        # 1. Attempt to fetch translated lyrics first if requested
        if preferred_langs:
            for lang in preferred_langs:
                translated_url = f"{api_url}/translated/{video_id}/{lang}"
                try:
                    LOGGER.debug("Trying translated lyrics for %s in %s", video_id, lang)
                    async with self.mass.http_session.get(translated_url) as resp:
                        if resp.status == 200:
                            result = await resp.json()
                            if result.get("success") and result.get("data"):
                                data = result["data"]
                                vote = data.get("vote", 0)
                                if vote >= min_vote:
                                    translated_lyrics = data.get("translatedLyric")
                                    if translated_lyrics:
                                        LOGGER.info("Found translated lyrics for %s (%s)", video_id, lang)
                                        return translated_lyrics
                except Exception as e:
                    LOGGER.warning("Error fetching translated lyrics for %s: %s", lang, e)

        # 2. Fetch standard lyrics
        url = f"{api_url}/{video_id}"
        try:
            LOGGER.debug("Fetching SimpLyrics for video: %s", video_id)
            async with self.mass.http_session.get(url) as resp:
                if resp.status != 200:
                    LOGGER.warning("SimpLyrics API returned HTTP %s for video ID %s", resp.status, video_id)
                    return None

                result = await resp.json()
                if not result.get("success") or not result.get("data"):
                    LOGGER.debug("No lyrics payload found in SimpLyrics response.")
                    return None

                candidates = [
                    item for item in result["data"]
                    if item.get("vote", 0) >= min_vote
                ]

                if not candidates:
                    LOGGER.debug("No lyrics candidates met the minimum upvote threshold.")
                    return None

                candidates.sort(key=lambda x: x.get("vote", 0), reverse=True)
                best = candidates[0]

                synced = best.get("syncedLyrics")
                if synced:
                    return synced

                if fallback_plain:
                    plain = best.get("plainLyric")
                    if plain:
                        return plain

        except Exception as e:
            LOGGER.warning("Error fetching SimpLyrics: %s", e)

        return None
