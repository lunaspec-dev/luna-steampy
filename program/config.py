"""
Configuration loader for Steam API Explorer.
Loads and validates configuration from steam_api_config.json.

Design: Configuration is centralized and environment-aware. Secrets (API keys, Steam IDs)
load from auth/.env via dotenv. Flask, database, and API configs load from steam_api_config.json.
Optional example data files are supported but not required for core functionality.
"""

import json
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Quiet down noisy third-party loggers (pymongo heartbeats/topology/command logs are very chatty at INFO)
logging.getLogger("pymongo").setLevel(logging.WARNING)
logging.getLogger("pymongo.command").setLevel(logging.WARNING)
logging.getLogger("pymongo.connection").setLevel(logging.WARNING)
logging.getLogger("pymongo.topology").setLevel(logging.WARNING)
logging.getLogger("pymongo.serverSelection").setLevel(logging.WARNING)

# Get the config directory (same directory as this file)
CONFIG_DIR = Path(__file__).parent / "config_data"
CONFIG_FILE = CONFIG_DIR / "steam_api_config.json"
GAMES_FILE = CONFIG_DIR / "examples" / "example_app_list.json"
STEAM_IDS_FILE = CONFIG_DIR / "examples" / "example_steam_ids.json"


def load_config() -> dict:
    """Load and validate the main configuration file."""
    try:
        with open(CONFIG_FILE, "r") as f:
            config = json.load(f)
        logger.info(f"Configuration loaded from {CONFIG_FILE}")
        return config
    except FileNotFoundError:
        logger.error(f"Config file not found: {CONFIG_FILE}")
        raise
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in config file: {e}")
        raise

def load_flask_config() -> dict:
    """Load Flask-specific configuration from the main config."""
    config = load_config()
    flask_config = config.get("flask", {})
    if not flask_config:
        logger.warning("No Flask configuration found in config file.")
    return flask_config

### !!! ### LOOK HERE FOR AN EXAMPLE USAGE OF CONFIG VARIABLES ### !!! ###
def load_example_games() -> dict:
    """Load example games from the app list file."""
    try:
        with open(GAMES_FILE, "r") as f:
            games = json.load(f)
        logger.info(f"Loaded {len(games)} games from {GAMES_FILE}")
        return games
    except FileNotFoundError:
        logger.warning(f"Games file not found: {GAMES_FILE}. Proceeding without example games.")
        return {}
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in games file: {e}")
        return {}

def load_example_steam_ids() -> dict:
    """Load example Steam IDs for testing bans feature.
    
    Returns a dict of user entries with steamid and description fields.
    Users should populate this file with their own Steam IDs or friends' IDs.
    """
    try:
        with open(STEAM_IDS_FILE, "r") as f:
            data = json.load(f)
        logger.info(f"Loaded example Steam IDs from {STEAM_IDS_FILE}")
        return data.get("users", {})
    except FileNotFoundError:
        logger.warning(f"Steam IDs file not found: {STEAM_IDS_FILE}. Using empty dict.")
        return {}
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in Steam IDs file: {e}")
        return {}


# Load configuration
import os
import dotenv

# Load environment variables from .env file
auth_file = Path(__file__).parent.parent / "auth" / ".env"
dotenv.load_dotenv(auth_file)

CONFIG = load_config()
FLASK_CONFIG = load_flask_config()

# Override Flask host/port/debug from env if set, otherwise use config defaults
FLASK_CONFIG['host'] = os.getenv('FLASK_HOST') or FLASK_CONFIG.get('host', '0.0.0.0')
FLASK_CONFIG['port'] = int(os.getenv('FLASK_PORT') or FLASK_CONFIG.get('port', 5000))
FLASK_CONFIG['debug'] = os.getenv('FLASK_DEBUG', '').lower() == 'true' or FLASK_CONFIG.get('debug', False)

# Expose configuration values
PERSONAL_STEAM_ID = os.getenv("PERSONAL_STEAM_ID")

# MongoDB URI: injected by docker-compose (service name "mongodb") when containerized,
# falls back to localhost for direct/non-Docker runs.
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/steam_api_data")

STEAM_API_BASE_URL = CONFIG["urls"]["base_url"]
STEAM_API_PARTNER_URL = CONFIG["urls"]["partner_url"]

# You can add dicrect ban types here (in case new types are added in the future)
default_ban_types = ["vac_banned", "community_banned", "game_banned", "economy_banned"]
STEAM_BAN_TYPES = CONFIG.get("ban_types", default_ban_types)

# Load example games
EXAMPLE_GAMES = load_example_games()

# Convenience access to game IDs only
EXAMPLE_GAME_IDS = [game_data["appid"] for game_data in EXAMPLE_GAMES.values()]

# Load example Steam IDs for testing
EXAMPLE_STEAM_IDS = load_example_steam_ids()


# Validation
if not PERSONAL_STEAM_ID:
    logger.warning("PERSONAL_STEAM_ID not set in .env file. Please configure it in auth/.env")
