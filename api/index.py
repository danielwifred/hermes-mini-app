"""Hermes Mini App - Vercel Serverless Function"""
import json
import os
from http.server import BaseHTTPRequestHandler
from datetime import datetime
from urllib.parse import urlparse, parse_qs

# In-memory storage (resets on cold start - use external DB for persistence)
PROVIDERS = [
    {"id": 1, "name": "Mimo", "icon": "M", "iconClass": "mimo", "status": "connected", "connections": 3, "type": "Chat", "enabled": True, "model": "mimo-v2.5-pro", "baseUrl": "https://token-plan-sgp.xiaomimimo.com/v1", "apiKey": ""},
    {"id": 2, "name": "OpenRouter", "icon": "OR", "iconClass": "ai", "status": "connected", "connections": 1, "type": "Messages", "enabled": True, "model": "anthropic/claude-sonnet-4", "baseUrl": "https://openrouter.ai/api/v1", "apiKey": ""},
    {"id": 3, "name": "Nous Portal", "icon": "NP", "iconClass": "pioneer", "status": "standby", "connections": 0, "type": "Messages", "enabled": False, "model": "nvidia/nemotron-3-ultra:free", "baseUrl": "https://api.nousresearch.com/v1", "apiKey": ""},
    {"id": 4, "name": "BAI", "icon": "BAI", "iconClass": "ai", "status": "connected", "connections": 1, "type": "Chat", "enabled": True, "model": "gpt-4o", "baseUrl": "https://api.bai.chat/v1", "apiKey": ""},
    {"id": 5, "name": "NVIDIA NIM", "icon": "NV", "iconClass": "ai", "status": "offline", "connections": 0, "type": "Messages", "enabled": False, "model": "meta/llama-3.1-405b-instruct", "baseUrl": "https://integrate.api.nvidia.com/v1", "apiKey": ""}
]

STATS = {"totalRequests": 0, "activeProviders": 3, "modelsAvailable": 5, "uptime": "99.9%", "activity": []}


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path == '/api/health':
            self._json_response({"status": "ok", "providers": len(PROVIDERS), "active": sum(1 for p in PROVIDERS if p["enabled"])})
        elif path == '/api/providers':
            self._json_response({"providers": PROVIDERS, "total": len(PROVIDERS)})
        elif path == '/api/stats':
            self._json_response(STATS)
        elif path == '/api/config/export':
            self._json_response({"providers": PROVIDERS, "stats": STATS, "exported": datetime.now().isoformat()})
        elif path.startswith('/api/providers/'):
            try:
                pid = int(path.split('/')[-1])
                provider = next((p for p in PROVIDERS if p["id"] == pid), None)
                if provider:
                    self._json_response(provider)
                else:
                    self._json_response({"error": "Not found"}, 404)
            except:
                self._json_response({"error": "Invalid ID"}, 400)
        else:
            self._json_response({"error": "Not found"}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get('Content-Length', 0))
        body = json.loads(self.rfile.read(content_length)) if content_length > 0 else {}
        
        if path == '/api/providers':
            new_id = max(p["id"] for p in PROVIDERS) + 1 if PROVIDERS else 1
            provider = {
                "id": new_id,
                "name": body.get("name", "New"),
                "icon": body.get("name", "NW")[:2].upper(),
                "iconClass": "ai",
                "status": "offline",
                "connections": 0,
                "type": "Messages" if body.get("providerType") == "anthropic" else "Chat",
                "enabled": False,
                "model": body.get("model", ""),
                "baseUrl": body.get("baseUrl", ""),
                "apiKey": body.get("apiKey", "")
            }
            PROVIDERS.append(provider)
            self._json_response(provider, 201)
        elif '/toggle' in path:
            try:
                pid = int(path.split('/')[-2])
                provider = next((p for p in PROVIDERS if p["id"] == pid), None)
                if provider:
                    provider["enabled"] = not provider["enabled"]
                    provider["status"] = "connected" if provider["enabled"] else "offline"
                    self._json_response(provider)
                else:
                    self._json_response({"error": "Not found"}, 404)
            except:
                self._json_response({"error": "Invalid"}, 400)
        else:
            self._json_response({"error": "Not found"}, 404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get('Content-Length', 0))
        body = json.loads(self.rfile.read(content_length)) if content_length > 0 else {}
        
        if path.startswith('/api/providers/'):
            try:
                pid = int(path.split('/')[-1])
                provider = next((p for p in PROVIDERS if p["id"] == pid), None)
                if provider:
                    if "enabled" in body:
                        provider["enabled"] = body["enabled"]
                        provider["status"] = "connected" if body["enabled"] else "offline"
                    if "name" in body:
                        provider["name"] = body["name"]
                    if "model" in body:
                        provider["model"] = body["model"]
                    if "baseUrl" in body:
                        provider["baseUrl"] = body["baseUrl"]
                    if "apiKey" in body:
                        provider["apiKey"] = body["apiKey"]
                    self._json_response(provider)
                else:
                    self._json_response({"error": "Not found"}, 404)
            except:
                self._json_response({"error": "Invalid"}, 400)
        else:
            self._json_response({"error": "Not found"}, 404)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path.startswith('/api/providers/'):
            try:
                pid = int(path.split('/')[-1])
                global PROVIDERS
                PROVIDERS = [p for p in PROVIDERS if p["id"] != pid]
                self._json_response({"message": "Deleted"})
            except:
                self._json_response({"error": "Invalid"}, 400)
        else:
            self._json_response({"error": "Not found"}, 404)

    def _json_response(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
