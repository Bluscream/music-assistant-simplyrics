# Music Assistant SimpLyrics Metadata Provider

A custom metadata provider plugin for [Music Assistant](https://github.com/music-assistant/server) that retrieves track lyrics from the SimpMusic (simplyrics) API using YouTube Video IDs or fallback search.

## Features

- **Synced Lyrics:** Fetches synced lyrics from the SimpMusic API using the track's YouTube/YTMusic video ID.
- **YouTube Music Search:** Option to search YouTube Music to fetch video IDs if the track does not come with a native provider mapping.
- **Translated Lyrics:** Prioritized support for translated lyrics using a comma-separated list of preferred language codes.
- **Quality Filter:** Filter lyrics candidates by minimum upvote score to ensure high-quality results.
- **Plain Fallback:** Option to fall back to plain (unsynced) lyrics if synced lyrics are not available.

---

## Installation

Run the following command in a shell that has access to the host's Docker daemon (e.g., via the Advanced SSH & Web Terminal add-on with Protection Mode turned off):

```bash
curl -fsSL https://raw.githubusercontent.com/Bluscream/music-assistant-simplyrics/main/scripts/install_provider.sh | sh
```

### Options
You can customize the installation by running the script with options:
```bash
sh install_provider.sh --force --ma-id <container_name> --python-version <python_version>
```

---

## Configuration Settings

Once installed and activated in **Music Assistant -> Settings -> Integration / Plugins -> Add SimpLyrics**:

1. **SimpLyrics API URL:** Base URL for the SimpLyrics API (v1). Default is:
   ```text
   https://api-lyrics.simpmusic.org/v1
   ```
2. **Search YouTube for Video ID:** If enabled, search YouTube Music when a track does not have a YouTube or YTMusic provider mapping. Default is `false`.
3. **Minimum Upvote Score:** Only accept lyrics with an upvote score greater than or equal to this threshold. Default is `0`.
4. **Preferred Translation Languages:** Comma-separated language codes in priority order for translated lyrics (e.g., `en,de,es`). Leave empty to disable translations. Default is empty.
5. **Fallback to Plain Lyrics:** Toggle whether to return plain/unsynced lyrics if synced lyrics are not available. Default is `true`.

---

## License

MIT License. See [LICENSE](LICENSE) for details.
