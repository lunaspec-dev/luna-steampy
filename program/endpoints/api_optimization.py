"""
API Optimization Test Script
Measures and analyzes Steam API call times with detailed breakdown.
Proves backend processing overhead vs external network latency.

Usage:
    python api_optimization.py
"""

import time
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from ISteamUserStats import ISteamUserStats
from steamweb_api_core import Call, run_concurrently
from config import PERSONAL_STEAM_ID, EXAMPLE_GAME_IDS


def run_optimization_test():
    """Run comprehensive performance test of Steam API calls."""
    
    stats = ISteamUserStats()
    steamid = PERSONAL_STEAM_ID
    appid = EXAMPLE_GAME_IDS[0] if EXAMPLE_GAME_IDS else 730
    
    print(f"\n{'='*70}")
    print(f"Performance Test: Steam API Call Times (Detailed Breakdown)")
    print(f"{'='*70}")
    print(f"Steam ID: {steamid}")
    print(f"App ID: {appid}")
    print(f"{'='*70}\n")
    
    # Test 1: Fetch achievements only
    print("[TEST 1] fetch_user_achievements")
    start = time.perf_counter()
    raw_achievements = stats.fetch_user_achievements(steamid, appid)
    ach_time = time.perf_counter() - start
    print(f"  TOTAL Time: {ach_time:.3f}s")
    if raw_achievements and 'error' not in raw_achievements:
        ach_count = len(raw_achievements.get('playerstats', {}).get('achievements', []))
        print(f"  Achievements fetched: {ach_count}")
    else:
        print(f"  ERROR: {raw_achievements}")
    
    # Test 2: Fetch schema only
    print(f"\n[TEST 2] fetch_schema_for_game")
    start = time.perf_counter()
    raw_schema = stats.fetch_schema_for_game(appid)
    schema_time = time.perf_counter() - start
    print(f"  TOTAL Time: {schema_time:.3f}s")
    if raw_schema and 'game' in raw_schema:
        schema_count = len(raw_schema.get('game', {}).get('availableGameStats', {}).get('achievements', {}))
        print(f"  Schema achievements: {schema_count}")
    else:
        print(f"  ERROR: Failed to fetch schema")
    
    # Test 3: Format achievements (with pre-fetched schema)
    print(f"\n[TEST 3] format_user_achievement_stats (with schema)")
    
    # Extract achievement_schema dict
    achievement_schema = raw_schema.get("game", {}).get("availableGameStats", {}).get("achievements", {}) if raw_schema else {}
    
    start = time.perf_counter()
    formatted = stats.format_user_achievement_stats(
        raw_achievements, 
        appid, 
        differentiate_locked=True, 
        sort_by="display_name",
        achievement_schema=achievement_schema
    )
    format_time = time.perf_counter() - start
    print(f"  TOTAL Time: {format_time:.3f}s")
    print(f"  Achieved: {formatted.get('achieved_count', 0)}")
    print(f"  Locked: {formatted.get('locked_count', 0)}")
    
    # Test 4: Format achievements (without pre-fetched schema - refetch)
    print(f"\n[TEST 4] format_user_achievement_stats (without schema - refetch)")
    start = time.perf_counter()
    formatted_no_cache = stats.format_user_achievement_stats(
        raw_achievements, 
        appid, 
        differentiate_locked=True, 
        sort_by="display_name"
    )
    format_refetch_time = time.perf_counter() - start
    print(f"  TOTAL Time: {format_refetch_time:.3f}s")
    
    # Summary
    print(f"\n{'='*70}")
    print(f"TIMING SUMMARY & ANALYSIS")
    print(f"{'='*70}")
    print(f"\nComponent Breakdown:")
    print(f"  fetch_user_achievements (Steam API):    {ach_time:.3f}s")
    print(f"  fetch_schema_for_game (Steam API):      {schema_time:.3f}s")
    print(f"  format (with schema cached):            {format_time:.3f}s")
    print(f"  format (schema NOT cached):             {format_refetch_time:.3f}s")
    
    print(f"\nBackend Processing Overhead:")
    print(f"  format overhead (pure Python):          {format_time:.3f}s")
    
    print(f"\nFlask Latency Assessment:")
    print(f"  Sequential scenario (no caching):       {ach_time + schema_time + format_refetch_time:.3f}s")
    print(f"  Current (parallel + schema cache):      {max(ach_time, schema_time) + format_time:.3f}s")
    print(f"  Improvement factor:                     {((ach_time + schema_time + format_refetch_time) / (max(ach_time, schema_time) + format_time)):.2f}x faster")
    print(f"{'='*70}\n")
    
    # Test 5: Parallel loading (simultaneous achievements + schema)
    print("[TEST 5] fetch_achievements_and_schema_parallel (THREADED)")
    parallel_result = stats.fetch_achievements_and_schema_parallel(steamid, appid)
    total_parallel = parallel_result.pop('_timing_total', 0)
    ach_parallel = parallel_result.pop('_timing_achievements', 0)
    schema_parallel = parallel_result.pop('_timing_schema', 0)
    format_parallel = parallel_result.pop('_timing_format', 0)
    
    print(f"  Achievements time: {ach_parallel:.1f}ms")
    print(f"  Schema time:       {schema_parallel:.1f}ms")
    print(f"  Format time:       {format_parallel:.1f}ms")
    print(f"  TOTAL Time:        {total_parallel:.1f}ms ({total_parallel/1000:.3f}s)")
    
    print(f"\n{'='*70}")
    print(f"PARALLEL LOADING ADVANTAGE")
    print(f"{'='*70}")
    print(f"  Sequential (ach + schema):  {(ach_time + schema_time)*1000:.1f}ms")
    print(f"  Parallel (simultaneous):    {total_parallel:.1f}ms")
    print(f"  Speedup:                    {((ach_time + schema_time)*1000 / total_parallel):.1f}x faster")
    print(f"{'='*70}\n")
    
    # Sample output
    achieved = parallel_result.get("split_achievements", {}).get("achieved", [])
    locked = parallel_result.get("split_achievements", {}).get("locked", [])
    
    print(f"Sample Unlocked (first 3):")
    for ach in achieved[:3]:
        print(f"  ✓ {ach['display_name']}")
        if ach['status']['unlock_time_human']:
            print(f"    {ach['status']['unlock_time_human']}")
    
    print(f"\nSample Locked (first 3):")
    for ach in locked[:3]:
        print(f"  ✗ {ach['display_name']}")
        if ach['description']:
            print(f"    {ach['description'][:50]}...")


if __name__ == "__main__":
    run_optimization_test()
