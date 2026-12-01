# Testing

## Testing Pipeline

Choose your testing approach based on your setup:

### Local Testing (Fastest for Development)

```bash
pytest tests/ -v
```

Use this for quick iteration. Tests run in <1 second without external dependencies.

### Docker Testing (Consistent Environment)

If you're using Docker:

```bash
# Run tests in a one-off container
docker-compose run --rm luna-steampy pytest tests/ -v

# Or run tests in the already-running container
docker-compose exec luna-steampy pytest tests/ -v
```

Use this to verify tests pass in the exact environment where the app runs.

## Unit Tests

**Test Coverage:**
- 11 achievement processing tests (ISteamUserStats)
- 20+ player data tests (ISteamUser)
- 40 total tests (all passing)

## Test Organization

### ISteamUserStats Tests (`tests/test_ISteamUserStatsTest.py`)

Tests for achievement fetching, formatting, sorting, and categorization:

- **Initialization** - GameStatManager setup and configuration
- **Parsing** - Extract achievements from raw Steam API response
- **Formatting** - Add schema metadata, convert timestamps to human-readable format
- **Sorting** - Sort by display_name, unlock_time, or no sort
- **Categorization** - Split into achieved/locked achievements
- **Architecture Pattern** - Reuse fetched data for multiple format calls (no re-fetch)

### ISteamUser Tests (`tests/test_ISteamUserTest.py`)

Tests for player profile data:

- Friend lists and player summaries
- Ban status and profile information
- Data formatting and categorization

## Performance Testing

### Optimization Test

Measure component-level performance breakdown:

```bash
cd program/endpoints
python api_optimization.py
```

**What it measures:**
1. **fetch_user_achievements** - Steam API latency for player achievement data
2. **fetch_schema_for_game** - Steam API latency for game metadata
3. **format_user_achievement_stats (with schema cached)** - Python processing time
4. **format_user_achievement_stats (without schema)** - Python processing time + re-fetch

**Actual output:**
```
Component Breakdown:
  fetch_user_achievements (Steam API):    6.342s
  fetch_schema_for_game (Steam API):      2.026s
  format (with schema cached):            0.000s
  format (schema NOT cached):             2.184s

Backend Processing Overhead:
  format overhead (pure Python):          0.000s

Flask Latency Assessment:
  Sequential scenario (no caching):       10.553s
  Current (parallel + schema cache):      6.342s
  Improvement factor:                     1.66x faster
```

**Key insight:** Formatting overhead is essentially 0.000s (negligible). The 6.3 second wait time is entirely from Steam's API response latency, not backend processing. The 1.66x speedup comes from:
- Caching game schema (2.026s saved on second request)
- Parallel fetch strategy (avoid sequential delays)

## Mocking Strategy

Tests use proper mock schemas with full achievement structures:

```python
self.mock_schema = {
    "game": {
        "availableGameStats": {
            "achievements": {
                "ACHIEVEMENT_1": {
                    "name": "Achievement Name",
                    "description": "Description text",
                    "icon": "icon_url",
                    "icongray": "gray_icon_url"
                }
            }
        }
    }
}
```

This ensures:
- Mocks match real Steam API schema structure
- All tests validate against consistent schema
- No passthrough/delegation-only tests (all test real logic)

## Test Consolidation

Original test suite had 30+ tests with significant redundancy:
- Multiple tests for same feature with minimal differences
- Passthrough tests that only verified method delegation
- No real logic testing

**Consolidation result:**
- Removed redundant tests
- Kept valuable tests per module
- Each test covers meaningful logic or edge cases
- All 40 tests passing

## Running Individual Tests

```bash
# Run only achievement tests
pytest tests/test_ISteamUserStatsTest.py -v

# Run only player tests
pytest tests/test_ISteamUserTest.py -v

# Run with output capture disabled (see print statements)
pytest tests/ -v -s

# Run with coverage report
pytest tests/ --cov=program
```

Considerations

Tests are designed to:
- Run without external calls (mocked Steam API calls)
- Test basic functionality and edge cases for methods in `ISteamUserStats` and `ISteamUser`
