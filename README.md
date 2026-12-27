# Music Assistant SimpLyrics Metadata Provider

A custom metadata provider plugin for [Music Assistant](https://github.com/music-assistant/server) that retrieves track lyrics from the SimpMusic (simplyrics) API using YouTube Video IDs or fallback search.

> [!WARNING]
> The official SimpMusic API only answers SimpMusic's own apps (HTTP 403 for everybody else, as of December 2026).
> The provider then stops with an error instead of asking for every track. It is only useful with an API
> address that accepts you. [YouTube Lyrics](https://github.com/Bluscream/music-assistant-youtube-lyrics)
> covers the same songs.

## Features

- **Synced Lyrics:** Fetches synced lyrics from the SimpMusic API using the track's YouTube/YTMusic video ID.
- **YouTube Music Search:** Option to search YouTube Music to fetch video IDs if the track does not come from YouTube. Only the same recording is accepted: title, artist, version and length must match.
- **Translated Lyrics:** Prioritized support for translated lyrics using a comma-separated list of preferred language codes.
- **Quality Filter:** Filter lyrics candidates by minimum upvote score to ensure high-quality results.
- **Plain Fallback:** Option to fall back to plain (unsynced) lyrics if synced lyrics are not available.

---

Requires Music Assistant 2.11 or newer.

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

### Persistent Installation (Docker / Unraid)

To prevent custom providers from being wiped when the Music Assistant Docker container is updated or restarted, you can use a startup hook script:

1. Create a `custom_providers` directory in your persistent appdata volume (e.g., `/mnt/user/appdata/music-assistant/custom_providers/`).
2. Place the provider folder (`simplyrics`) inside that directory:
   `/mnt/user/appdata/music-assistant/custom_providers/simplyrics`
3. Create an entrypoint hook script at `/mnt/user/appdata/music-assistant/entrypoint_hook.sh` with the following content:

```bash
#!/bin/sh

# Find site-packages directory
PROVIDERS_DIR=$(find /app/venv/lib/ -name "providers" -path "*/music_assistant/providers" | head -n 1)

if [ -n "${PROVIDERS_DIR}" ]; then
    # Copy custom providers from /data/custom_providers/
    if [ -d "/data/custom_providers" ]; then
        for provider in /data/custom_providers/*; do
            if [ -d "$provider" ]; then
                name=$(basename "$provider")
                rm -rf "${PROVIDERS_DIR}/${name}"
                cp -R "$provider" "${PROVIDERS_DIR}/${name}"
            fi
        done
    fi

fi

# Run the original entrypoint logic
for path in /usr/lib/*/libjemalloc.so.2; do
    [ -f "$path" ] && export LD_PRELOAD="$path" MALLOC_CONF="background_thread:true,dirty_decay_ms:5000,muzzy_decay_ms:5000" && break
done
exec mass "$@"
```

4. Make the script executable:
   ```bash
   chmod +x /mnt/user/appdata/music-assistant/entrypoint_hook.sh
   ```
5. Map this hook script in your Docker/Unraid container volume config:
   - **Host Path**: `/mnt/user/appdata/music-assistant/entrypoint_hook.sh`
   - **Container Path**: `/usr/local/bin/entrypoint.sh`
   - **Mode**: `Read/Write` (or `Read Only`)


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

## Development

`ruff format --check .`, `ruff check .`, `mypy` and `pytest`, in a virtualenv with Music Assistant 2.11
(see the [Guest Player README](https://github.com/Bluscream/music-assistant-guest-player#development-tests-and-lint)
for how to create one) plus the packages from `requirements-dev.txt` and `simplyrics/manifest.json`.

## Support Disclaimer

> [!NOTE]
> This provider is maintained solely for personal use and is actively supported only as long as I personally use [Music Assistant](https://music-assistant.io).
> 
> If you are unhappy with reaction times, issue resolution, or feature prioritization, you are welcome and encouraged to fork this repository and continue development.

---

## License

This project is released into the public domain under [The Unlicense](LICENSE).
