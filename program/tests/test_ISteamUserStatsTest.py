"""
Unit tests for ISteamUserStats endpoint class.
"""

import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from endpoints.ISteamUserStats import ISteamUserStats
from config import PERSONAL_STEAM_ID, EXAMPLE_GAME_IDS

# Minimal mock schema for testing
MOCK_SCHEMA = {
    "ACH_VISIBLE": {
        "displayName": "First Victory",
        "description": "Win your first game",
        "hidden": 0
    },
    "ACH_HIDDEN": {
        "displayName": "Secret",
        "description": "Find the secret area",
        "hidden": 1
    },
}


class TestAchievementExtraction(unittest.TestCase):
    """Test achievement extraction and formatting."""

    def setUp(self):
        self.api = ISteamUserStats()
        self.appid = EXAMPLE_GAME_IDS[0]

    def test_extract_valid_response(self):
        """Test extracting achievements from valid response."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "achievements": [
                    {"apiname": "ACH_1", "achieved": 1, "unlocktime": 1700000000},
                    {"apiname": "ACH_2", "achieved": 0, "unlocktime": 0},
                ]
            }
        }
        result = self.api.game_stat_manager._retrieve_user_achievements_from_response(response)
        self.assertEqual(result["achievement_count"], 2)

    def test_extract_empty_achievements(self):
        """Test extracting empty achievements list."""
        response = {"playerstats": {"gameName": "Test", "achievements": []}}
        result = self.api.game_stat_manager._retrieve_user_achievements_from_response(response)
        self.assertEqual(result["achievement_count"], 0)

    def test_extract_invalid_response_raises_error(self):
        """Test that invalid response raises ValueError."""
        with self.assertRaises(ValueError):
            self.api.game_stat_manager._retrieve_user_achievements_from_response({"bad": "data"})

    def test_categorize_achievements(self):
        """Test splitting achievements into achieved/locked."""
        response = {
            "playerstats": {
                "gameName": "Test",
                "achievements": [
                    {"apiname": "ACH_VISIBLE", "achieved": 1, "unlocktime": 1700000000},
                    {"apiname": "ACH_HIDDEN", "achieved": 0, "unlocktime": 0},
                ]
            }
        }
        result = self.api.game_stat_manager._get_user_achievements_status(response)
        self.assertEqual(result["achieved_count"], 1)
        self.assertEqual(result["locked_count"], 1)


class TestAchievementFormatting(unittest.TestCase):
    """Test achievement formatting with schema."""

    def setUp(self):
        self.api = ISteamUserStats()
        self.appid = EXAMPLE_GAME_IDS[0]

    def test_format_includes_counts(self):
        """Test that format includes achieved/locked counts."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "achievements": [
                    {"apiname": "ACH_VISIBLE", "achieved": 1, "unlocktime": 1700000000},
                    {"apiname": "ACH_HIDDEN", "achieved": 0, "unlocktime": 0},
                ]
            }
        }
        result = self.api.format_user_achievement_stats(response, self.appid, achievement_schema=MOCK_SCHEMA)
        self.assertEqual(result["achieved_count"], 1)
        self.assertEqual(result["locked_count"], 1)

    def test_human_readable_timestamp(self):
        """Test that unlock_time_human is in ISO format."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "achievements": [{"apiname": "ACH_VISIBLE", "achieved": 1, "unlocktime": 1700000000}]
            }
        }
        result = self.api.format_user_achievement_stats(response, self.appid, achievement_schema=MOCK_SCHEMA)
        timestamp = result["split_achievements"]["achieved"][0]["status"]["unlock_time_human"]
        self.assertIsInstance(timestamp, str)
        self.assertIn("-", timestamp)
        self.assertIn(":", timestamp)


class TestSpoilerProtection(unittest.TestCase):
    """Test hidden achievement spoiler protection."""

    def setUp(self):
        self.api = ISteamUserStats()
        self.appid = EXAMPLE_GAME_IDS[0]

    def test_locked_hidden_shows_spoiler_message(self):
        """Test that locked hidden achievements show spoiler message."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "achievements": [{"apiname": "ACH_HIDDEN", "achieved": 0, "unlocktime": 0}]
            }
        }
        result = self.api.format_user_achievement_stats(response, self.appid, achievement_schema=MOCK_SCHEMA)
        locked = result["split_achievements"]["locked"]
        self.assertEqual(locked[0]["description"], "Description hidden by Steam to avoid spoilers")
        self.assertTrue(locked[0]["status"]["hidden_by_default"])

    def test_unlocked_hidden_shows_real_description(self):
        """Test that unlocked hidden achievements show real description."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "achievements": [{"apiname": "ACH_HIDDEN", "achieved": 1, "unlocktime": 1700000000}]
            }
        }
        result = self.api.format_user_achievement_stats(response, self.appid, achievement_schema=MOCK_SCHEMA)
        achieved = result["split_achievements"]["achieved"]
        self.assertEqual(achieved[0]["description"], "Find the secret area")
        self.assertTrue(achieved[0]["status"]["hidden_by_default"])

    def test_visible_locked_shows_description(self):
        """Test that visible locked achievements show description."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "achievements": [{"apiname": "ACH_VISIBLE", "achieved": 0, "unlocktime": 0}]
            }
        }
        result = self.api.format_user_achievement_stats(response, self.appid, achievement_schema=MOCK_SCHEMA)
        locked = result["split_achievements"]["locked"]
        self.assertEqual(locked[0]["description"], "Win your first game")
        self.assertFalse(locked[0]["status"]["hidden_by_default"])


class TestAchievementSorting(unittest.TestCase):
    """Test achievement sorting."""

    def setUp(self):
        self.api = ISteamUserStats()
        self.appid = EXAMPLE_GAME_IDS[0]

    def test_sort_by_unlock_time(self):
        """Test sorting by unlock_time chronologically."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "achievements": [
                    {"apiname": "ACH_VISIBLE", "achieved": 1, "unlocktime": 1700200000},
                    {"apiname": "ACH_HIDDEN", "achieved": 1, "unlocktime": 1700000000},
                ]
            }
        }
        result = self.api.format_user_achievement_stats(response, self.appid, sort_by="unlock_time", achievement_schema=MOCK_SCHEMA)
        times = [a["status"]["unlock_time"] for a in result["split_achievements"]["achieved"]]
        self.assertEqual(times, [1700000000, 1700200000])


class TestAchievementCategorization(unittest.TestCase):
    """Test achievement categorization."""

    def setUp(self):
        self.api = ISteamUserStats()
        self.appid = EXAMPLE_GAME_IDS[0]

    def test_differentiate_locked_true_returns_dict(self):
        """Test that differentiate_locked=True returns dict split."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "achievements": [
                    {"apiname": "ACH_VISIBLE", "achieved": 1, "unlocktime": 1700000000},
                    {"apiname": "ACH_HIDDEN", "achieved": 0, "unlocktime": 0},
                ]
            }
        }
        result = self.api.format_user_achievement_stats(response, self.appid, differentiate_locked=True, achievement_schema=MOCK_SCHEMA)
        self.assertIsInstance(result["split_achievements"], dict)
        self.assertIn("achieved", result["split_achievements"])
        self.assertIn("locked", result["split_achievements"])

    def test_differentiate_locked_false_returns_list(self):
        """Test that differentiate_locked=False returns flat list."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "achievements": [
                    {"apiname": "ACH_VISIBLE", "achieved": 1, "unlocktime": 1700000000},
                    {"apiname": "ACH_HIDDEN", "achieved": 0, "unlocktime": 0},
                ]
            }
        }
        result = self.api.format_user_achievement_stats(response, self.appid, differentiate_locked=False, achievement_schema=MOCK_SCHEMA)
        self.assertIsInstance(result["split_achievements"], list)
        self.assertEqual(len(result["split_achievements"]), 2)


class TestFlaskCaching(unittest.TestCase):
    """Test pre-fetched schema parameter."""

    def setUp(self):
        self.api = ISteamUserStats()
        self.appid = EXAMPLE_GAME_IDS[0]

    def test_pre_fetched_schema_avoids_re_fetch(self):
        """Test that pre-fetched achievement_schema avoids re-fetching."""
        response = {
            "playerstats": {
                "gameName": "Test Game",
                "steamID": PERSONAL_STEAM_ID,
                "achievements": [
                    {"apiname": "ACH_VISIBLE", "achieved": 1, "unlocktime": 1700000000},
                    {"apiname": "ACH_HIDDEN", "achieved": 0, "unlocktime": 0},
                ]
            }
        }
        with patch.object(self.api.game_schema_manager, 'fetch_schema_for_game') as mock_fetch:
            result = self.api.format_user_achievement_stats(response, self.appid, achievement_schema=MOCK_SCHEMA)
            mock_fetch.assert_not_called()
            self.assertEqual(result["split_achievements"]["achieved"][0]["display_name"], "First Victory")
            self.assertEqual(result["split_achievements"]["locked"][0]["description"], "Description hidden by Steam to avoid spoilers")


class TestParallelAchievementLoading(unittest.TestCase):
    """Test parallel achievements + schema loading path."""

    def setUp(self):
        self.api = ISteamUserStats()
        self.appid = EXAMPLE_GAME_IDS[0]

    def test_parallel_load_uses_schema_and_returns_timing(self):
        """Parallel fetch should format using schema and include timing metadata."""
        mock_raw = {
            "playerstats": {
                "gameName": "Test Game",
                "steamID": PERSONAL_STEAM_ID,
                "achievements": [
                    {"apiname": "ACH_VISIBLE", "achieved": 1, "unlocktime": 1700000000},
                ]
            }
        }
        mock_schema_response = {
            "game": {
                "availableGameStats": {
                    "achievements": MOCK_SCHEMA
                }
            }
        }

        with patch.object(self.api.game_stat_manager, 'fetch_user_achievements', return_value=mock_raw) as mock_ach, \
             patch.object(self.api.game_schema_manager, 'fetch_schema_for_game', return_value=mock_schema_response) as mock_schema:
            result = self.api.fetch_achievements_and_schema_parallel(PERSONAL_STEAM_ID, self.appid)

            mock_ach.assert_called_once()
            mock_schema.assert_called_once()
            self.assertEqual(result["split_achievements"]["achieved"][0]["display_name"], "First Victory")
            self.assertIn("_timing_achievements", result)
            self.assertIn("_timing_schema", result)
            self.assertIn("_timing_format", result)
            self.assertIn("_timing_total", result)


if __name__ == "__main__":
    unittest.main()
