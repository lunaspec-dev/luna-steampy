# Flask Integration

Web interface for browsing Steam achievements with real-time player data fetching.

## Architecture

The Flask app implements a **two-step load flow** to improve perceived performance:

1. Load game schema (achievements metadata, descriptions, icons) → cache 24 hours
2. Load user achievements (unlock status, times) → cache 1 hour
3. Format and merge data on the fly

## Routes

### Web Pages

**`GET /`** - Home page
- Player lookup form
- Links to game browser

**`GET /game`** - Achievement browser
- Game selection form
- Real-time achievement display with filtering and sorting

### API Endpoints

**`GET /api/game/schema?app_id=X`** - Fetch and cache game schema
- Returns all achievements for a game with metadata (name, description, icons, hidden flag)
- **Response time**: ~2 seconds (Steam API) on first call, instant on cached calls
- **Cache TTL**: 24 hours (schemas rarely change)
- **Use case**: Pre-load schema before fetching user data

**`GET /api/game/achievements?steam_id=Y&app_id=X&sort_by=Z`** - Fetch user achievements
- Returns player's unlock status for all achievements
- Uses pre-cached schema parameter (optional) to avoid re-fetch
- **Response time**: ~6+ seconds (Steam API latency)
- **Cache TTL**: 1 hour
- **Sort options**: `display_name`, `unlock_time`

**`GET /api/player/summary?steam_id=X`** - Fetch player profile
- Returns player name, avatar, level, community visibility status
- **Response time**: ~0.5-1 second (Steam API)
- **Cache TTL**: 1 hour
- **Example response**: Player name, avatar URL, profile URL, etc.

## Caching Strategy

| Data | TTL | Reason |
|------|-----|--------|
| Game schemas | 24 hours | Metadata changes infrequently |
| User achievements | 1 hour | Unlock status updates regularly |
| Player summaries | 1 hour | Profile data updates regularly |

### Why Different Response Times?

**Game Schemas (~2 seconds, constant)**
- Static metadata: achievement names, descriptions, icons
- Same for every user looking up the same game
- Heavy caching justification: 24h TTL works because schema rarely changes
- Fast re-fetches after cache miss (cached result is reused across all users)

**Player-Specific Achievements (~6+ seconds, variable)**
- Real-time player data: unlock status, timestamps, progress
- Different for every player on every game
- Short cache TTL: 1 hour because unlock status updates frequently
- Slower due to: individual player lookup on Steam's servers, variable latency

**Implementation**: In-memory `APICache` class with TTL expiration.

```python
# How it works
api_cache = APICache(ttl=3600)  # 1 hour
schema_cache = APICache(ttl=86400)  # 24 hours

# Get with automatic re-fetch on expiration
result = schema_cache.get(f"schema_{app_id}")
if not result:
    result = fetch_schema_from_steam(app_id)
    schema_cache.set(f"schema_{app_id}", result)
```

## Workflow: Two-Step Load

### User Flow

1. User enters App ID
2. Clicks "Load Game"
   - Fetches schema from `/api/game/schema`
   - **Displays all achievements immediately** (from schema metadata)
   - Tabs show: All, Visible, Hidden
   - Sort options: Name (Time button disabled & greyed out until step 2)
     - Time sort meaningless since all unlock times = 0 in schema-only view
3. User enters Steam ID
4. Clicks "View My Achievements"
   - Fetches user data from `/api/game/achievements`
   - Merges with cached schema (0.000s format time)
   - **Updates display** with unlock status
   - Tabs switch to: All, Unlocked, Locked
   - Sort options: Name, **Time** (now enabled)

### Performance Timing

```
Step 1 (Load Game):
  - Schema fetch: ~2.0s (Steam API)
  - Display: instant (cached)
  
Step 2 (View My Achievements):
  - User achievements fetch: ~6.0s (Steam API)
  - Format: 0.000s (pre-cached schema)
  - Display: instant
  
Total user wait: ~2s + ~6s = ~8s (can be parallel with ThreadPoolExecutor)
```

## UI/UX Details

**Tab Filtering**
- **Schema view** (after "Load Game"):
  - Visible achievements (not hidden by default)
  - Hidden achievements (marked as hidden by developer)
  - Full descriptions shown for all achievements (including hidden ones)
- **User data view** (after "View My Achievements"):
  - Unlocked achievements (player has earned)
  - Locked achievements (player has not earned)
  - **Spoiler protection**: Hidden locked achievements show "(Hidden - no spoilers)" instead of description
    - Prevents accidental spoilers for achievements player hasn't earned yet
    - Descriptions restored when achievement is unlocked

**Sort Buttons**
- **Name**: Alphabetical sort by achievement name
- **Time**: Sort by unlock time (newest first)
  - **Disabled during schema view** - shown as 40% opacity with "not-allowed" cursor
  - Reason: All times are 0 until user data loads, sort is meaningless
  - Automatically enabled when user data loads

**Loading States**
- Spinner displays while fetching from Steam API
- Spinner hides when data loads and achievements display
- UI remains responsive during waits

## Limitations & Reality

The **6+ second response time is external API latency** from Steam's servers, not code overhead:

| Component | Time |
|-----------|------|
| Network I/O (Steam API) | 6.0s |
| JSON parsing | 0.0s |
| Python processing | 0.0s |
| Flask overhead | ~0.02s |

**This is unavoidable** when fetching real-time data directly from Steam.

## Running Flask

### Option 1: Docker (Recommended for Production)

**Full setup with clean slate:**

```bash
# From luna-steampy/ root

# Clean up old containers and volumes
docker-compose down -v

# Build fresh image with all dependencies
docker-compose build --no-cache

# Start services (MongoDB + Flask)
docker-compose up
```

The Flask app will start automatically on `http://localhost:5000` and connect to MongoDB.

**To stop:**
```bash
docker-compose down
```

### Option 2: Direct Python (Development)

Run Flask directly without Docker:

```bash
# From luna-steampy/ root
python3 program/Flask/app.py
```

Requires:
- MongoDB running locally on `mongodb://localhost:27017`
- Python 3.12+ with dependencies installed
- Steam API key in `auth/.env`

Runs on `http://localhost:5000` by default (configurable in `program/config_data/steam_api_config.json`).

## Configuration

Flask settings in `program/config_data/steam_api_config.json`:

```json
{
  "flask": {
    "host": "0.0.0.0",
    "port": 5000,
    "debug": true,
    "template_folder": "templates",
    "static_folder": "static"
  }
}
```

## Testing

See [TESTING.md](TESTING.md) for comprehensive test documentation including unit tests, performance analysis, and direct endpoint testing examples.
