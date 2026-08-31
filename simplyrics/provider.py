"""SimpLyrics Metadata Provider implementation."""

from __future__ import annotations

from music_assistant.models.metadata_provider import MetadataProvider
from music_assistant_models.media_items import MediaItemMetadata, Track

from .client import SimpLyricsClient
from .config import CONF_ENABLE_SEARCH


class SimpLyricsProvider(MetadataProvider):
    """SimpLyrics provider for Music Assistant."""

    client: SimpLyricsClient

    async def handle_async_init(self) -> None:
        """Handle async initialization of the provider."""
        self.client = SimpLyricsClient(self.mass, self.config)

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
                if pm.provider_domain in ("ytmusic", "youtube", "ytmusic_free") or "ytmusic" in pm.provider_domain or "youtube" in pm.provider_domain:
                    raw_id = str(pm.item_id or "")
                    video_id = raw_id.split("@")[0] if "@" in raw_id else raw_id
                    if video_id:
                        break

        artist_name = track.artists[0].name if track.artists else None

        # If not found, check if searching is enabled
        enable_search = self.config.get_value(CONF_ENABLE_SEARCH, False)
        if not video_id and enable_search:
            if not track.artists or not track.name:
                self.logger.debug("Skipping search lookup: missing artist or track name.")
                return None
            query = f"{track.name} {artist_name}"
            video_id = await self.client.search_youtube_video_id(query)

        if not video_id:
            self.logger.debug("No YouTube Video ID resolved for track %s", track.name)
            return None

        # Fetch SimpLyrics
        lrc_content = await self.client.fetch_lyrics(video_id)
        if lrc_content:
            metadata = MediaItemMetadata()
            metadata.lrc_lyrics = lrc_content
            self.logger.info("Successfully fetched SimpLyrics for %s", track.name)
            return metadata

        return None
