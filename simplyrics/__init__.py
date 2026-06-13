"""
The SimpLyrics Metadata provider for Music Assistant.
Retrieves lyrics from the SimpMusic (simplyrics) API.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

from music_assistant_models.config_entries import ConfigEntry
from music_assistant_models.enums import ConfigEntryType, ProviderFeature
from music_assistant_models.media_items import MediaItemMetadata, Track
from music_assistant.models.metadata_provider import MetadataProvider

import ytmusicapi

if TYPE_CHECKING:
    from music_assistant_models.config_entries import ConfigValueType, ProviderConfig
    from music_assistant_models.provider import ProviderManifest
    from music_assistant.mass import MusicAssistant
    from music_assistant.models import ProviderInstanceType

SUPPORTED_FEATURES = {
    ProviderFeature.TRACK_METADATA,
    ProviderFeature.LYRICS,
}

CONF_API_URL = "api_url"
CONF_ENABLE_SEARCH = "enable_search"
CONF_MIN_VOTE = "min_vote"
CONF_PREFERRED_LANGS = "preferred_langs"
CONF_FALLBACK_PLAIN = "fallback_plain"

async def setup(
    mass: MusicAssistant, manifest: ProviderManifest, config: ProviderConfig
) -> ProviderInstanceType:
    """Initialize provider(instance) with given configuration."""
    return SimpLyricsProvider(mass, manifest, config, SUPPORTED_FEATURES)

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

class SimpLyricsProvider(MetadataProvider):
    """SimpLyrics provider for Music Assistant."""

    async def handle_async_init(self) -> None:
        """Handle async initialization of the provider."""
        self._ytm = None

    def _get_ytm(self) -> ytmusicapi.YTMusic:
        """Get or initialize ytmusicapi client."""
        if self._ytm is None:
            self._ytm = ytmusicapi.YTMusic()
        return self._ytm

    async def get_track_metadata(self, track: Track) -> MediaItemMetadata | None:
        """Retrieve lyrics for a track."""
        if track.metadata and (track.metadata.lyrics or track.metadata.lrc_lyrics):
            self.logger.debug(
                "Lyrics already exist for %s, skipping SimpLyrics lookup.",
                track.name,
            )
            return None

        # Resolve Video ID from provider mappings
        video_id = None
        if hasattr(track, "provider_mappings"):
            for pm in track.provider_mappings:
                if pm.provider_domain in ("ytmusic", "youtube"):
                    video_id = pm.item_id
                    break

        artist_name = track.artists[0].name if track.artists else None

        # If not found, check if searching is enabled
        enable_search = self.config.get_value(CONF_ENABLE_SEARCH, False)
        if not video_id and enable_search:
            if not track.artists or not track.name:
                self.logger.debug("Skipping search lookup: missing artist or track name.")
                return None
            query = f"{track.name} {artist_name}"
            video_id = await self._search_youtube_video_id(query)

        if not video_id:
            self.logger.debug("No YouTube Video ID resolved for track %s", track.name)
            return None

        # Fetch SimpLyrics
        lrc_content = await self._fetch_simplyrics(video_id, track.name, artist_name)
        if lrc_content:
            metadata = MediaItemMetadata()
            metadata.lrc_lyrics = lrc_content
            self.logger.info("Successfully fetched SimpLyrics for %s", track.name)
            return metadata

        return None

    async def _search_youtube_video_id(self, query: str) -> str | None:
        """Search YouTube Music for a video ID."""
        def _search():
            try:
                self.logger.debug("Searching YouTube Music for query: %s", query)
                results = self._get_ytm().search(query=query, filter="songs", limit=3)
                if results and len(results) > 0:
                    return results[0].get("videoId")
            except Exception as e:
                self.logger.warning("Error searching YouTube Music: %s", e)
            return None

        return await asyncio.to_thread(_search)

    async def _fetch_simplyrics(
        self, video_id: str, track_name: str | None = None, artist_name: str | None = None
    ) -> str | None:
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
                    self.logger.debug("Trying translated lyrics for %s in %s", video_id, lang)
                    async with self.mass.http_session.get(translated_url) as resp:
                        if resp.status == 200:
                            result = await resp.json()
                            if result.get("success") and result.get("data"):
                                data = result["data"]
                                vote = data.get("vote", 0)
                                if vote >= min_vote:
                                    translated_lyrics = data.get("translatedLyric")
                                    if translated_lyrics:
                                        self.logger.info("Found translated lyrics for %s (%s)", video_id, lang)
                                        return translated_lyrics
                except Exception as e:
                    self.logger.warning("Error fetching translated lyrics for %s: %s", lang, e)

        # 2. Fetch standard lyrics
        url = f"{api_url}/{video_id}"
        try:
            self.logger.debug("Fetching SimpLyrics for video: %s", video_id)
            async with self.mass.http_session.get(url) as resp:
                if resp.status != 200:
                    self.logger.warning("SimpLyrics API returned HTTP %s for video ID %s", resp.status, video_id)
                    return None

                result = await resp.json()
                if not result.get("success") or not result.get("data"):
                    self.logger.debug("No lyrics payload found in SimpLyrics response.")
                    return None

                # Parse & sort candidate list of lyrics by vote descending
                candidates = []
                for item in result["data"]:
                    vote = item.get("vote", 0)
                    if vote >= min_vote:
                        candidates.append(item)

                if not candidates:
                    self.logger.debug("No lyrics candidates met the minimum upvote threshold.")
                    return None

                # Sort candidates by vote descending
                candidates.sort(key=lambda x: x.get("vote", 0), reverse=True)
                best = candidates[0]

                # Use synced if available, otherwise check fallback_plain
                synced = best.get("syncedLyrics")
                if synced:
                    return synced

                if fallback_plain:
                    plain = best.get("plainLyric")
                    if plain:
                        return plain

        except Exception as e:
            self.logger.warning("Error fetching SimpLyrics: %s", e)

        return None
