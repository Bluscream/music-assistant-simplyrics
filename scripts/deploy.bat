@echo off
set SSH_ASKPASS=C:\Users\blusc\.gemini\antigravity-ide\scratch\askpass.bat
set SSH_ASKPASS_REQUIRE=force
set DISPLAY=dummy

echo [1/3] Copying simplyrics files to Unraid NAS...
ssh -o StrictHostKeyChecking=no root@192.168.2.10 "rm -rf /tmp/simplyrics"
scp -o StrictHostKeyChecking=no -r d:\Projects\MusicAssistant\music-assistant-simplyrics\simplyrics root@192.168.2.10:/tmp/

echo [2/3] Injecting simplyrics into music-assistant container...
ssh -o StrictHostKeyChecking=no root@192.168.2.10 "docker exec music-assistant rm -rf /app/venv/lib/python3.14/site-packages/music_assistant/providers/simplyrics && docker cp /tmp/simplyrics music-assistant:/app/venv/lib/python3.14/site-packages/music_assistant/providers/ && rm -rf /tmp/simplyrics"

# Install python dependencies inside container (just in case)
echo [2.5/3] Installing dependencies inside container...
ssh -o StrictHostKeyChecking=no root@192.168.2.10 "docker exec music-assistant /usr/local/bin/pip install --target /app/venv/lib/python3.14/site-packages ytmusicapi"

echo [3/3] Restarting music-assistant container to load new plugin...
ssh -o StrictHostKeyChecking=no root@192.168.2.10 "docker restart music-assistant"

echo Deployment finished!
