"""Tests for the SimpLyrics provider."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from unittest.mock import MagicMock

import pytest
from music_assistant.controllers.config.providers import ProviderConfigMixin
from music_assistant_models.errors import MusicAssistantError

from simplyrics.config import CONFIG_ENTRIES
from simplyrics.provider import pick_lyrics
from tests.conftest import Reply, track

if TYPE_CHECKING:
    from simplyrics.provider import SimpLyricsProvider

LRC = "[00:01.00]One"


async def test_music_assistant_applies_saved_options(provider: SimpLyricsProvider) -> None:
    """2.11 asks the provider object for its options; those of a module function were dropped silently."""

    class ConfigController(ProviderConfigMixin):
        def get(self, _key: str, _default: object = None) -> object:
            return {
                "type": "metadata",
                "domain": "simplyrics",
                "instance_id": "simplyrics",
                "values": {"min_vote": 3},
            }

    await ConfigController().rehydrate_provider_config(provider)
    assert provider.config.get_value("min_vote") == 3
    assert {entry.key for entry in CONFIG_ENTRIES} <= provider.config.values.keys()


def test_pick_lyrics() -> None:
    items: list[dict[str, Any]] = [
        {"plainLyric": "plain", "vote": 9},
        {"syncedLyrics": "[00:01.00]low", "vote": None},
        {"syncedLyrics": "[00:01.00]best", "vote": 4, "durationSeconds": 201},
        {"syncedLyrics": "[00:01.00]other length", "vote": 8, "durationSeconds": 300},
        {"syncedLyrics": "not timed", "vote": 9},
    ]
    assert pick_lyrics(items, 0, 200) == ("[00:01.00]best", None)
    assert pick_lyrics(items, 5, 200) == (None, "plain")
    assert pick_lyrics([], 0, 200) == (None, None)


async def test_synced_lyrics_despite_plain_ones(provider: SimpLyricsProvider, http_get: MagicMock) -> None:
    http_get.return_value = Reply(body={"success": True, "data": [{"syncedLyrics": LRC}]})
    result = await provider.get_track_metadata(track(lyrics="plain from elsewhere"))
    assert result is not None
    assert result.lrc_lyrics == LRC
    assert http_get.call_args.args == ("https://api-lyrics.simpmusic.org/v1/vid",)
    assert await provider.get_track_metadata(track(lrc=LRC)) is None


async def test_plain_lyrics(
    provider: SimpLyricsProvider, http_get: MagicMock, config_values: dict[str, object]
) -> None:
    http_get.return_value = Reply(body={"data": [{"plainLyric": "One"}]})
    result = await provider.get_track_metadata(track())
    assert result is not None
    assert (result.lyrics, result.lrc_lyrics) == ("One", None)
    config_values["fallback_plain"] = False
    assert await provider.get_track_metadata(track()) is None


async def test_translation(provider: SimpLyricsProvider, http_get: MagicMock, config_values: dict[str, object]) -> None:
    config_values["preferred_langs"] = "en, DE"
    http_get.side_effect = [Reply(404), Reply(body={"data": {"translatedLyric": LRC}})]
    result = await provider.get_track_metadata(track())
    assert result is not None
    assert result.lrc_lyrics == LRC
    assert [call.args[0].rsplit("/v1/")[1] for call in http_get.call_args_list] == [
        "translated/vid/en",
        "translated/vid/de",
    ]


async def test_misses_are_remembered_but_failures_are_not(provider: SimpLyricsProvider, http_get: MagicMock) -> None:
    http_get.side_effect = [Reply(503), Reply(429, headers={"Retry-After": "0"}), TimeoutError(), Reply(404)]
    for _ in range(3):
        provider.throttler._cooldown_until = 0
        with pytest.raises(MusicAssistantError):
            await provider.get_track_metadata(track())
    for _ in range(2):
        assert await provider.get_track_metadata(track()) is None
    assert http_get.call_count == 4


async def test_a_refusal_stops_the_provider(provider: SimpLyricsProvider, http_get: MagicMock) -> None:
    http_get.return_value = Reply(403)
    provider.unload_with_error = MagicMock()  # type: ignore[method-assign]  # would unload from the mocked server
    with pytest.raises(MusicAssistantError):
        await provider.get_track_metadata(track())
    provider.unload_with_error.assert_called_once()


async def test_search_only_accepts_the_same_recording(
    provider: SimpLyricsProvider,
    http_get: MagicMock,
    config_values: dict[str, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    local = track(None, "filesystem_local")
    assert await provider.get_track_metadata(local) is None
    config_values["enable_search"] = True
    song: dict[str, Any] = {
        "title": "Song",
        "artists": [{"name": "Artist"}],
        "duration_seconds": 200,
        "videoId": "right",
    }
    search = MagicMock(return_value=[{**song, "duration_seconds": 230, "videoId": "wrong"}, song])
    monkeypatch.setattr("simplyrics.provider.ytmusicapi.YTMusic", lambda: MagicMock(search=search))
    http_get.return_value = Reply(body={"data": [{"syncedLyrics": LRC}]})
    assert await provider.get_track_metadata(local) is not None
    assert http_get.call_args.args[0].endswith("/right")

    search.side_effect = KeyError("contents")
    with pytest.raises(MusicAssistantError):
        await provider.get_track_metadata(track(None, "filesystem_local", name="Else"))
    assert await provider.get_track_metadata(track("vid@15-20", name="")) is None
