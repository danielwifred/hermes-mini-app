#!/usr/bin/env python3
"""Hermes Mini App API Backend"""

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

app = FastAPI(title="Hermes Mini App API", version="1.0.0")

# CORS for Telegram WebApp
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data storage
DATA_DIR = Path("/home/ubuntu/hermes-mini-app/data")
DATA_DIR.mkdir(exist_ok=True)
CONFIG_FILE = DATA_DIR / "config.json"
STATS_FILE = DATA_DIR / "stats.json"

# Default providers
DEFAULT_PROVIDERS = [
    {
        "id": 1,
        "name": "Mimo",
        "icon": "M",
        "iconClass": "mimo",
        "status": "connected",
        "connections": 3,
        "type": "Chat",
        "enabled": True,
        "model": "mimo-v2.5-pro",
        "baseUrl": "https://token-plan-sgp.xiaomimimo.com/v1",
        "apiKey": ""
    },
    {
        "id": 2,
        "name": "OpenRouter",
        "icon": "OR",
        "iconClass": "ai",
        "status": "connected",
        "connections": 1,
        "type": "Messages",
        "enabled": True,
        "model": "anthropic/claude-sonnet-4",
        "baseUrl": "https://openrouter.ai/api/v1",
        "apiKey": ""
    },
    {
        "id": 3,
        "name": "Nous Portal",
        "icon": "NP",
        "iconClass": "pioneer",
        "status": "standby",
        "connections": 0,
        "type": "Messages",
        "enabled": False,
        "model": "nvidia/nemotron-3-ultra:free",
        "baseUrl": "https://api.nousresearch.com/v1",
        "apiKey": ""
    },
    {
        "id": 4,
        "name": "BAI",
        "icon": "BAI",
        "iconClass": "ai",
        "status": "connected",
        "connections": 1,
        "type": "Chat",
        "enabled": True,
        "model": "gpt-4o",
        "baseUrl": "https://api.bai.chat/v1",
        "apiKey": ""
    },
    {
        "id": 5,
        "name": "NVIDIA NIM",
        "icon": "NV",
        "iconClass": "ai",
        "status": "offline",
        "connections": 0,
        "type": "Messages",
        "enabled": False,
        "model": "meta/llama-3.1-405b-instruct",
        "baseUrl": "https://integrate.api.nvidia.com/v1",
        "apiKey": ""
    }
]

# In-memory state
providers = []
stats = {
    "totalRequests": 0,
    "activeProviders": 0,
    "modelsAvailable": 0,
    "uptime": "99.9%",
    "activity": []
}
connected_clients = set()


class ProviderCreate(BaseModel):
    name: str
    baseUrl: str
    apiKey: str
    providerType: str = "openai"
    model: str = ""


class ProviderUpdate(BaseModel):
    enabled: Optional[bool] = None
    name: Optional[str] = None
    model: Optional[str] = None
    baseUrl: Optional[str] = None
    apiKey: Optional[str] = None


def load_config():
    """Load providers from config file"""
    global providers
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            data = json.load(f)
            providers = data.get("providers", DEFAULT_PROVIDERS)
    else:
        providers = DEFAULT_PROVIDERS.copy()
        save_config()


def save_config():
    """Save providers to config file"""
    with open(CONFIG_FILE, "w") as f:
        json.dump({"providers": providers, "updated": datetime.now().isoformat()}, f, indent=2)


def load_stats():
    """Load stats from file"""
    global stats
    if STATS_FILE.exists():
        with open(STATS_FILE) as f:
            stats = json.load(f)


def save_stats():
    """Save stats to file"""
    with open(STATS_FILE, "w") as f:
        json.dump(stats, f, indent=2)


def update_stats():
    """Update stats based on current providers"""
    stats["activeProviders"] = sum(1 for p in providers if p.get("enabled"))
    stats["modelsAvailable"] = len(providers)
    save_stats()


async def broadcast_update(message: dict):
    """Broadcast update to all connected WebSocket clients"""
    for client in connected_clients.copy():
        try:
            await client.send_json(message)
        except:
            connected_clients.discard(client)


@app.on_event("startup")
async def startup():
    load_config()
    load_stats()
    update_stats()


# API Routes

@app.get("/api/providers")
async def get_providers():
    """Get all providers"""
    return {"providers": providers, "total": len(providers)}


@app.get("/api/providers/{provider_id}")
async def get_provider(provider_id: int):
    """Get single provider"""
    provider = next((p for p in providers if p["id"] == provider_id), None)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    return provider


@app.post("/api/providers")
async def create_provider(data: ProviderCreate):
    """Add new provider"""
    new_id = max(p["id"] for p in providers) + 1 if providers else 1
    provider = {
        "id": new_id,
        "name": data.name,
        "icon": data.name[:2].upper(),
        "iconClass": "ai",
        "status": "offline",
        "connections": 0,
        "type": "Messages" if data.providerType == "anthropic" else "Chat",
        "enabled": False,
        "model": data.model,
        "baseUrl": data.baseUrl,
        "apiKey": data.apiKey
    }
    providers.append(provider)
    save_config()
    update_stats()
    await broadcast_update({"type": "provider_added", "provider": provider})
    return provider


@app.put("/api/providers/{provider_id}")
async def update_provider(provider_id: int, data: ProviderUpdate):
    """Update provider"""
    provider = next((p for p in providers if p["id"] == provider_id), None)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    
    if data.enabled is not None:
        provider["enabled"] = data.enabled
        provider["status"] = "connected" if data.enabled else "offline"
    if data.name:
        provider["name"] = data.name
    if data.model:
        provider["model"] = data.model
    if data.baseUrl:
        provider["baseUrl"] = data.baseUrl
    if data.apiKey:
        provider["apiKey"] = data.apiKey
    
    save_config()
    update_stats()
    await broadcast_update({"type": "provider_updated", "provider": provider})
    return provider


@app.delete("/api/providers/{provider_id}")
async def delete_provider(provider_id: int):
    """Delete provider"""
    global providers
    provider = next((p for p in providers if p["id"] == provider_id), None)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    
    providers = [p for p in providers if p["id"] != provider_id]
    save_config()
    update_stats()
    await broadcast_update({"type": "provider_deleted", "id": provider_id})
    return {"message": "Deleted"}


@app.post("/api/providers/{provider_id}/toggle")
async def toggle_provider(provider_id: int):
    """Toggle provider enabled/disabled"""
    provider = next((p for p in providers if p["id"] == provider_id), None)
    if not provider:
        raise HTTPException(status_code=404, detail="Provider not found")
    
    provider["enabled"] = not provider["enabled"]
    provider["status"] = "connected" if provider["enabled"] else "offline"
    save_config()
    update_stats()
    await broadcast_update({"type": "provider_toggled", "provider": provider})
    return provider


@app.get("/api/stats")
async def get_stats():
    """Get dashboard stats"""
    update_stats()
    return stats


@app.post("/api/stats/request")
async def log_request():
    """Log an API request"""
    stats["totalRequests"] += 1
    stats["activity"].append({
        "time": datetime.now().isoformat(),
        "type": "request"
    })
    # Keep only last 100 activities
    stats["activity"] = stats["activity"][-100:]
    save_stats()
    await broadcast_update({"type": "stats_updated", "stats": stats})
    return {"total": stats["totalRequests"]}


@app.get("/api/config/export")
async def export_config():
    """Export full config"""
    return {
        "providers": providers,
        "stats": stats,
        "exported": datetime.now().isoformat()
    }


@app.post("/api/config/import")
async def import_config(data: dict):
    """Import config"""
    global providers, stats
    if "providers" in data:
        providers = data["providers"]
        save_config()
    if "stats" in data:
        stats = data["stats"]
        save_stats()
    update_stats()
    return {"message": "Config imported"}


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "ok",
        "uptime": time.time(),
        "providers": len(providers),
        "active": sum(1 for p in providers if p.get("enabled"))
    }


# WebSocket for real-time updates
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.add(websocket)
    try:
        # Send initial state
        await websocket.send_json({
            "type": "init",
            "providers": providers,
            "stats": stats
        })
        while True:
            data = await websocket.receive_text()
            # Handle client messages if needed
            msg = json.loads(data)
            if msg.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        connected_clients.discard(websocket)


# Serve static files
app.mount("/static", StaticFiles(directory="/home/ubuntu/hermes-mini-app"), name="static")

@app.get("/")
async def root():
    return FileResponse("/home/ubuntu/hermes-mini-app/index.html")

@app.get("/index.html")
async def index():
    return FileResponse("/home/ubuntu/hermes-mini-app/index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9122)
