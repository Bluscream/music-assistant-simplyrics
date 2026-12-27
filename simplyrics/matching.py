"""Find the YouTube video of a track, and make sure a search result is the same recording."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from music_assistant.helpers.compare import compare_strings, compare_version
from music_assistant.helpers.util import parse_title_and_version

if TYPE_CHECKING:
    from collections.abc import Iterable

    from music_assistant_models.media_items import Track

# Timed lyrics only fit the exact recording, whose length then agrees to about a second.
MAX_DURATION_DIFFERENCE = 2


def mapped_video_id(track: Track) -> str | None:
    """Return the id of the YouTube video a track comes from.

    ``ytmusic_free`` marks a part of a video as ``<id>@<start>-<end>``. The lyrics of the whole video
    would not line up with such a part, so it counts as having no video.
    """
    for mapping in track.provider_mappings:
        domain = mapping.provider_domain
        if ("ytmusic" in domain or "youtube" in domain) and mapping.item_id and "@" not in mapping.item_id:
            return mapping.item_id
    return None


def matching_video_id(results: Iterable[dict[str, Any]], track: Track) -> str | None:
    """Return the first YouTube Music search result that is the same recording as the track."""
    name, version = parse_title_and_version(track.name, track.version)
    artists = [artist.name for artist in track.artists]
    for result in results:
        seconds = result.get("duration_seconds")
        if not seconds or not track.duration or abs(seconds - track.duration) > MAX_DURATION_DIFFERENCE:
            continue
        result_name, result_version = parse_title_and_version(result.get("title") or "")
        if not compare_strings(name, result_name) or not compare_version(version, result_version):
            continue
        result_artists = [artist.get("name") or "" for artist in result.get("artists") or []]
        if any(compare_strings(ours, theirs) for ours in artists for theirs in result_artists):
            return result.get("videoId")
    return None
