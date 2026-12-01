import os
import sys
from pathlib import Path
import time
import uuid

# Allows use of modules from the parent directory; program/endpoints/etc. without needed to install them as packages
sys.path.insert(0, str(Path(__file__).parent.parent))

from flask import Flask, render_template, request, jsonify, session
from config import FLASK_CONFIG

import dotenv
# Load environment variables
auth_file = Path(__file__).parent.parent.parent / "auth" / ".env"
dotenv.load_dotenv(auth_file)

from endpoints.ISteamUser import ISteamUser
from endpoints.ISteamUserStats import ISteamUserStats
from database.cache import APICache
from database.search_history import SearchHistoryManager

# Calculate absolute paths relative to this app.py file
app_dir = Path(__file__).parent
templates_path = str(app_dir / FLASK_CONFIG.get('template_folder', 'templates'))
static_path = str(app_dir / FLASK_CONFIG.get('static_folder', 'static'))

app = Flask(
    __name__,
    template_folder=templates_path,
    static_folder=static_path
)

# Auto-generate FLASK_SESSION_SECRET_KEY if not in env (for session signing)
# If FLASK_SESSION_SECRET_KEY is set in auth/.env, that value is used instead
app.config['SECRET_KEY'] = os.getenv('FLASK_SESSION_SECRET_KEY') or os.urandom(24).hex()

@app.before_request
def create_session():
    """Create a unique session ID for each user"""
    if 'session_id' not in session:
        session['session_id'] = str(uuid.uuid4())
        session.permanent = True

# Initialize in-memory cache for API responses
api_cache = APICache(ttl=3600)  # 1 hour for achievements/player data
schema_cache = APICache(ttl=86400)  # 24 hours for game schemas (rarely change)

# Initialize search history with MongoDB TTL
try:
    history_manager = SearchHistoryManager()
except Exception as e:
    print(f"Warning: Could not connect to MongoDB for search history: {e}")
    history_manager = None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/game')
def game():
    return render_template('game.html')

# REST API Endpoints

@app.route('/api/game/schema', methods=['GET'])
def api_game_schema():
    """Get and cache game achievement schema. Fast endpoint to pre-cache schema before fetching achievements.
    
    Schema is cached for 24 hours, so this endpoint is fast after first call for a game.
    """
    app_id = request.args.get('app_id', '').strip()
    refresh_cache = request.args.get('refresh_cache', 'false').lower() == 'true'
    
    if not app_id:
        return jsonify({'error': 'app_id required'}), 400
    
    try:
        schema_cache_key = f"schema_{app_id}"
        
        # Check if schema is already cached (24-hour TTL)
        if not refresh_cache:
            cached_schema = schema_cache.get(schema_cache_key)
            if cached_schema:
                print(f"[CACHE HIT] Schema (app_id={app_id})")
                return jsonify(cached_schema)
        
        # Fetch fresh schema from API
        stats = ISteamUserStats()
        start = time.time()
        schema_response = stats.fetch_schema_for_game(int(app_id))
        elapsed = time.time() - start
        
        if not schema_response or "game" not in schema_response:
            return jsonify({'error': 'Failed to fetch schema from Steam API'}), 503
        
        # Extract achievements dict
        schema = schema_response["game"].get("availableGameStats", {}).get("achievements", {})
        
        # Cache it for 24 hours
        schema_cache.set(schema_cache_key, schema)
        
        print(f"[API CALL] fetch_schema_for_game: {elapsed:.3f}s")
        return jsonify(schema)
    except Exception as e:
        print(f"Error fetching game schema: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/game/achievements', methods=['GET'])
def api_game_achievements():
    """Get achievements for a game. Returns JSON for AJAX.
    
    Lazy caches raw achievements and computed sorts separately.
    First call fetches raw from API and caches it.
    Subsequent calls with different sort_by use cached raw data.
    """
    steam_id = request.args.get('steam_id', '').strip()
    app_id = request.args.get('app_id', '').strip()
    sort_by = request.args.get('sort_by', 'display_name')
    refresh_cache = request.args.get('refresh_cache', 'false').lower() == 'true'
    
    if not steam_id or not app_id:
        return jsonify({'error': 'steam_id and app_id required'}), 400
    
    try:
        stats = ISteamUserStats()
        raw_cache_key = f"achievements_{steam_id}_{app_id}"
        sort_cache_key = f"achievements_{steam_id}_{app_id}_sort_{sort_by}"
        schema_cache_key = f"schema_{app_id}"
        
        start_time = time.time()
        
        # Check if this specific sort is already cached
        if not refresh_cache:
            cached_sort = api_cache.get(sort_cache_key)
            if cached_sort:
                elapsed = time.time() - start_time
                print(f"[CACHE HIT] Sorted achievements ({sort_by}): {elapsed:.3f}s")
                return jsonify(cached_sort)
        
        # Try to get raw achievements from cache
        cached_raw = None if refresh_cache else api_cache.get(raw_cache_key)
        
        if cached_raw:
            raw_response = cached_raw['raw_achievements']
            print(f"[CACHE HIT] Raw achievements")
        else:
            # Fetch just the user's achievements (schema should already be cached)
            start = time.time()
            raw_response = stats.fetch_user_achievements(steam_id, int(app_id))
            elapsed = time.time() - start
            
            if not raw_response or isinstance(raw_response, dict) and 'error' in raw_response:
                return jsonify({'error': 'Failed to fetch achievements (may not own game or access denied)'}), 403
            
            print(f"[API CALL] fetch_user_achievements: {elapsed:.3f}s")
            api_cache.set(raw_cache_key, {'raw_achievements': raw_response})
        
        # Get schema from cache (should have been pre-cached by /api/game/schema)
        cached_schema = schema_cache.get(schema_cache_key)
        if cached_schema:
            print(f"[CACHE HIT] Schema (app_id={app_id})")
            schema = cached_schema
        else:
            # Fallback: fetch schema if not cached (happens if /api/game/schema wasn't called first)
            start = time.time()
            schema_response = stats.fetch_schema_for_game(int(app_id))
            elapsed = time.time() - start
            
            if schema_response and "game" in schema_response:
                schema = schema_response["game"].get("availableGameStats", {}).get("achievements", {})
                schema_cache.set(schema_cache_key, schema)
                print(f"[API CALL] fetch_schema_for_game (fallback): {elapsed:.3f}s")
            else:
                schema = {}
                print(f"[WARNING] Could not fetch schema for app_id {app_id}")
        
        # Format with requested sort (using backend sort logic)
        start = time.time()
        achievements = stats.format_user_achievement_stats(
            raw_response=raw_response,
            appid=int(app_id),
            differentiate_locked=True,
            sort_by=sort_by,
            return_raw=False,
            achievement_schema=schema
        )
        elapsed = time.time() - start
        print(f"[FORMAT] format_user_achievement_stats ({sort_by}): {elapsed:.3f}s")
        
        # Cache this specific sort variation for future requests
        api_cache.set(sort_cache_key, achievements)
        
        # Log this search to history (session-specific)
        if history_manager:
            session_id = session.get('session_id')
            game_name = achievements.get('game_name', f'Game {app_id}')
            history_manager.log_search(app_id, steam_id, session_id, game_name=game_name, sort_by=sort_by)
        
        total_time = time.time() - start_time
        print(f"[TOTAL] Achievement endpoint: {total_time:.3f}s")
        
        return jsonify(achievements)
    except Exception as e:
        print(f"Error fetching game achievements: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/game/achievements-parallel', methods=['GET'])
def api_game_achievements_parallel():
    """Get achievements with parallel schema loading (simultaneous fetch of both).
    
    This endpoint loads user achievements AND game schema in parallel using asyncio,
    reducing total latency from ~6s (sequential) to ~0.22s (parallel).
    
    Recommended for initial page load; subsequent requests should use regular endpoint.
    """
    steam_id = request.args.get('steam_id', '').strip()
    app_id = request.args.get('app_id', '').strip()
    sort_by = request.args.get('sort_by', 'display_name')
    
    if not steam_id or not app_id:
        return jsonify({'error': 'steam_id and app_id required'}), 400
    
    try:
        stats = ISteamUserStats()
        start_time = time.time()
        
        # Use parallel async loading (loads schema + achievements simultaneously)
        achievements = stats.fetch_achievements_and_schema_parallel(
            steamid=steam_id,
            appid=int(app_id),
            differentiate_locked=True,
            sort_by=sort_by,
            return_raw=False
        )
        
        total_time = time.time() - start_time
        print(f"[TOTAL] Parallel achievement endpoint: {total_time:.3f}s")
        
        # Log this search to history
        if history_manager:
            session_id = session.get('session_id')
            game_name = achievements.get('game_name', f'Game {app_id}')
            history_manager.log_search(app_id, steam_id, session_id, game_name=game_name, sort_by=sort_by)
        
        return jsonify(achievements)
    except Exception as e:
        print(f"Error fetching achievements (parallel): {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/player/summary', methods=['GET'])
def api_player_summary():
    """Get player summary. Returns JSON for AJAX."""
    steam_id = request.args.get('steam_id', '').strip()
    refresh_cache = request.args.get('refresh_cache', 'false').lower() == 'true'
    
    if not steam_id:
        return jsonify({'error': 'steam_id required'}), 400
    
    try:
        cache_key = f"player_{steam_id}"
        
        # Try to get from cache unless refresh_cache=true
        cached_data = None if refresh_cache else api_cache.get(cache_key)
        
        if cached_data:
            return jsonify({'players': cached_data})
        
        # Fetch fresh from API
        steam_user = ISteamUser()
        players = steam_user.get_formatted_player_summaries(steam_id)
        
        # Cache the result
        api_cache.set(cache_key, players)
        
        return jsonify({'players': players})
    except Exception as e:
        print(f"Error fetching player: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/user_info')
def user_info():
    return render_template('user_info.html')

# Search History Endpoints

@app.route('/api/history', methods=['GET'])
def api_get_history():
    """Get search history for the current session"""
    if not history_manager:
        return jsonify({'error': 'Search history unavailable'}), 503
    
    try:
        session_id = session.get('session_id')
        limit = request.args.get('limit', 20, type=int)
        history = history_manager.get_history(session_id, limit=limit)
        return jsonify({'history': history})
    except Exception as e:
        print(f"Error fetching history: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/history', methods=['POST'])
def api_log_search():
    """Log a search to history"""
    if not history_manager:
        return jsonify({'error': 'Search history unavailable'}), 503
    
    try:
        data = request.get_json()
        game_id = data.get('game_id')
        steam_id = data.get('steam_id')
        
        if not game_id or not steam_id:
            return jsonify({'error': 'game_id and steam_id required'}), 400
        
        session_id = session.get('session_id')
        success = history_manager.log_search(game_id, steam_id, session_id)
        
        if success:
            return jsonify({'status': 'logged'}), 201
        else:
            return jsonify({'error': 'Failed to log search'}), 500
    except Exception as e:
        print(f"Error logging search: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/history/<history_id>', methods=['DELETE'])
def api_delete_history(history_id):
    """Delete a specific history entry"""
    if not history_manager:
        return jsonify({'error': 'Search history unavailable'}), 503
    
    try:
        session_id = session.get('session_id')
        success = history_manager.delete_by_id(history_id, session_id)
        
        if success:
            return jsonify({'status': 'deleted'}), 200
        else:
            return jsonify({'error': 'History entry not found or unauthorized'}), 404
    except Exception as e:
        print(f"Error deleting history: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/history', methods=['DELETE'])
def api_clear_history():
    """Clear all search history for the current session"""
    if not history_manager:
        return jsonify({'error': 'Search history unavailable'}), 503
    
    try:
        session_id = session.get('session_id')
        count = history_manager.clear_session_history(session_id)
        return jsonify({'status': 'cleared', 'deleted_count': count}), 200
    except Exception as e:
        print(f"Error clearing history: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(
        debug=FLASK_CONFIG.get('debug', False),
        host=FLASK_CONFIG.get('host', '0.0.0.0'),
        port=FLASK_CONFIG.get('port', 5000)
    )