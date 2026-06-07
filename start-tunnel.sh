#!/bin/bash
# Hermes Mini App - Cloudflare Tunnel Manager
# Auto-restarts tunnel and logs the URL

LOGFILE="/tmp/hermes-tunnel.log"
URLFILE="/tmp/hermes-tunnel-url.txt"

# Kill existing tunnel
pkill -f "cloudflared tunnel --url http://localhost:9122" 2>/dev/null
sleep 2

# Start new tunnel
cloudflared tunnel --url http://localhost:9122 2>&1 | tee $LOGFILE &
TUNNEL_PID=$!

# Wait for URL
echo "Waiting for tunnel URL..."
for i in {1..30}; do
    sleep 2
    URL=$(grep -oP 'https://[a-z0-9-]+\.trycloudflare\.com' $LOGFILE | head -1)
    if [ ! -z "$URL" ]; then
        echo "$URL" > $URLFILE
        echo "✅ Tunnel active: $URL"
        echo "📋 Update BotFather: $URL"
        exit 0
    fi
done

echo "❌ Failed to get tunnel URL"
exit 1
