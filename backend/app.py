from flask import Flask, render_template, send_from_directory, request, jsonify
from flask_cors import CORS
from threading import Event, Lock
from collections import defaultdict
from dataclasses import dataclass
from typing import Optional, Dict
import logging
import time
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder='../frontend/dist', static_url_path='')
CORS(app)  # Enable CORS for development

# Store tokens & events per server
@dataclass
class TokenStore:
    token: Optional[str] = None
    event: Event = Event()
    timestamp: Optional[float] = None
    count: int = 0

server_tokens: Dict[str, TokenStore] = defaultdict(TokenStore)
lock = Lock()

# Configuration
RATE_LIMIT_DELAY = 0.1  # seconds between token requests
MAX_TOKEN_AGE = 300  # seconds (5 minutes)

@app.route("/")
def index():
    """Serve the main application"""
    return send_from_directory(app.static_folder, 'index.html')

@app.route("/api/push_token", methods=["POST"])
def push_token():
    """Receive and store a token from a client"""
    data = request.get_json()
    server = data.get("server", "default")
    token = data.get("token")
    
    if not token:
        logger.warning(f"Missing token from server {server}")
        return jsonify({"error": "No token provided"}), 400
    
    with lock:
        store = server_tokens[server]
        store.token = token
        store.timestamp = time.time()
        store.count += 1
        store.event.set()
        store.event.clear()  # Reset for next request
        
    logger.info(f"Token received for server {server} (total: {store.count})")
    return jsonify({"status": "OK", "count": store.count}), 200

@app.route("/api/get_token", methods=["GET"])
def get_token():
    """Wait for and retrieve the latest token"""
    server = request.args.get("server", "default")
    timeout = request.args.get("timeout", type=int, default=60)
    
    with lock:
        store = server_tokens[server]
        event = store.event
    
    # Wait for token with timeout
    if not event.wait(timeout=timeout):
        return jsonify({"error": "Timeout waiting for token"}), 408
    
    with lock:
        token = store.token
        timestamp = store.timestamp
        count = store.count
    
    # Check token age
    if timestamp and (time.time() - timestamp) > MAX_TOKEN_AGE:
        logger.warning(f"Token for server {server} is stale")
    
    return jsonify({
        "token": token,
        "timestamp": timestamp,
        "count": count
    })

@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Get statistics for all servers"""
    with lock:
        stats = {
            server: {
                "count": store.count,
                "last_token_time": store.timestamp,
                "has_pending_token": store.token is not None
            }
            for server, store in server_tokens.items()
        }
    return jsonify(stats)

@app.route("/api/clear", methods=["DELETE"])
def clear_tokens():
    """Clear tokens for a specific server"""
    server = request.args.get("server", "default")
    with lock:
        if server in server_tokens:
            server_tokens[server] = TokenStore()
            logger.info(f"Cleared tokens for server {server}")
            return jsonify({"status": "OK"})
    return jsonify({"error": "Server not found"}), 404

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404

@app.errorhandler(500)
def server_error(e):
    logger.error(f"Server error: {e}")
    return jsonify({"error": "Internal server error"}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 12960))
    debug = os.environ.get("FLASK_DEBUG", "False").lower() == "true"
    
    app.run(
        host="0.0.0.0",
        port=port,
        debug=debug,
        threaded=True
    )