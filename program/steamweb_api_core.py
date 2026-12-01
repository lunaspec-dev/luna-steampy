# This script will handle the main functionality for handling HTTP requests to the Steam API. 
#
# The idea is to keep functionality separated into separate files based on the the endpoints being reached so that aggregate functionality can be handled in a single file.
#
# That being said, the subsequent modular files will import classes from this file to handle the actual HTTP requests and return the data in a usable format.

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import os # Handles the environment variables for the Steam API key as well as the file paths for the JSON files that will be created
import dotenv # Handles the loading of environment variables from a .env file
import json # Handles the JSON data returned from the Steam API

import time # Handles the time delays between requests to the Steam API
from datetime import datetime # For converting unix timestamps to human-readable format

import logging # Handles the logging of errors and other information
from dataclasses import dataclass, field
from typing import Any, Callable

import requests # Handles the HTTP requests to the Steam API
from functools import wraps # Used for creating decorators to add functionality to functions, such as caching and error handling
from concurrent.futures import ThreadPoolExecutor # Handles concurrent requests to the Steam API, this will help speed up the process of fetching data from the API


# Custom imports
from database import MongoDBManager # Handles the database connections and operations


logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s') # basic logging configuration
auth_file = Path(__file__).parent.parent / "auth" / ".env" # Get the path to the .env file relative to this script
dotenv.load_dotenv(auth_file) # Load environment variables from .env file


@dataclass(frozen=True)
class Call:
    """Encapsulates a function call with args, kwargs, and an optional label for concurrent execution."""
    fn: Callable[..., Any]
    args: tuple = ()
    kwargs: dict = field(default_factory=dict)
    label: str | None = None


def _timed_call(fn: Callable, args: tuple, kwargs: dict) -> tuple[Any, float]:
    """Execute a function and return (result, elapsed_seconds) without modifying the result."""
    start = time.perf_counter()
    result = fn(*args, **kwargs)
    elapsed = time.perf_counter() - start
    return result, elapsed


def run_concurrently(*calls: Call, max_workers: int | None = None) -> dict:
    """Execute multiple calls in parallel. Returns {label_or_index: (result, elapsed_seconds)}.
    
    Args:
        *calls: Variable number of Call objects
        max_workers: Max threads (default: number of calls)
        
    Returns:
        dict: Mapping of label (or numeric index) to (result, elapsed_seconds) tuple
        
    Example:
        results = handler.run_concurrently(
            Call(handler.fetch_achievements, (steamid, appid), label="achievements"),
            Call(handler.fetch_schema, (appid,), label="schema"),
        )
        raw_ach, ach_time = results["achievements"]
        schema_resp, schema_time = results["schema"]
    """
    if not calls:
        return {}
    
    keys = [c.label or i for i, c in enumerate(calls)]
    with ThreadPoolExecutor(max_workers=max_workers or len(calls)) as executor:
        futures = [executor.submit(_timed_call, c.fn, c.args, c.kwargs) for c in calls]
        return {k: f.result() for k, f in zip(keys, futures)}


def timed(label=None):
    """Decorator to log execution time without modifying the returned data.
    
    Args:
        label (str, optional): Custom label for timing output. If None, uses function name.
        
    Usage:
        @timed("[API] fetch_user_achievements")
        def fetch_user_achievements(self, steamid, appid):
            return self.manager.fetch_user_achievements(steamid, appid)
            
    Returns the result unchanged; timing is logged only.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            result = func(*args, **kwargs)
            elapsed = time.perf_counter() - start
            tag = label or f"[TIMER] {func.__name__}"
            print(f"{tag}: {elapsed:.3f}s")
            return result
        return wrapper
    return decorator

def load_available_endpoints(endpoints_info_file_path="config_data/steam_api_endpoints_info.json") -> dict:
    """Load available Steam API endpoints from a JSON file."""
    endpoints_file = Path(__file__).parent / endpoints_info_file_path
    try:
        with open(endpoints_file, "r") as f:
            return json.load(f)
        
    except (json.JSONDecodeError, IOError) as e:
        logging.error(f"Failed to load endpoints file: {e}")
        return {}

def load_error_codes(error_codes_path="config_data/api_error_codes.json") -> dict:
    """Load HTTP error codes and descriptions from a JSON file."""
    error_file = Path(__file__).parent / error_codes_path
    try:
        with open(error_file, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logging.error(f"Failed to load error codes file: {e}")
        return {}

ALL_ENDPOINTS = load_available_endpoints()
ERROR_CODES_CONFIG = load_error_codes()

class SteamAPIHandler:
    def __init__(self):
        self.api_key = os.getenv("STEAM_API_KEY") # Get the Steam API key from the environment variable
        if not self.api_key:
            raise ValueError("Steam API key not found. Please set STEAM_API_KEY environment variable.")
        
        self.base_url = "https://api.steampowered.com" # Base URL for the Steam API
        self.partner_url = "https://partner.steam-api.com" # Base URL for the Steam Partner API
        self.available_endpoints = ALL_ENDPOINTS # Available endpoints loaded from the JSON file

        ###################
        # API key and URLs are loaded from environment and config files to avoid hardcoding sensitive information
        ###################

    def _get_api_url(self, partner_api: bool = False) -> str:
        """Get the appropriate API URL based on configuration."""
        return self.partner_url if partner_api else self.base_url

    def _display_available_endpoints(self) -> None:
        """Display available Steam API endpoints."""
        print("Available Steam API Endpoints:")
        for category, endpoints in self.available_endpoints.items():
            print(f"\n{category}:")
            for endpoint in endpoints:
                print(f"  - {endpoint}")

    def _build_endpoint(self, method: str, api_interface: str = None, version: str = None) -> str:
        """
        Build the endpoint path using the class's api_interface and version.
        """
        ver = version or self.version
        interface = api_interface or self.api_interface

        return f"/{interface}/{method}/{ver}/"
    
    def _convert_unix_timestamp(self, timestamp: int, format: str = '%Y-%m-%d %H:%M:%S') -> str:
        """Convert unix timestamp to human-readable string.
        
        Args:
            timestamp (int): Unix timestamp (seconds since epoch)
            format (str): strftime format string. Defaults to '%Y-%m-%d %H:%M:%S'
            
        Returns:
            str: Formatted datetime string, or 0 if timestamp is 0 or missing
        """
        if timestamp:
            return datetime.fromtimestamp(timestamp).strftime(format)
        return 0
    
    def _sort_list(self, items: list, sort_by: str, key_mapping: dict) -> list:
        """Sort a list of items by a specified key using lambda accessors.
        
        Args:
            items (list): List of dicts or objects to sort
            sort_by (str): Key name to sort by (must exist in key_mapping)
            key_mapping (dict): Mapping of sort keys to lambda functions that extract the sort value
                               Example: {"name": lambda x: x["name"], "time": lambda x: x["meta"]["time"]}
        
        Returns:
            list: Sorted list, or original list if sort_by not in key_mapping
        """
        if sort_by and sort_by in key_mapping:
            try:
                return sorted(items, key=key_mapping[sort_by])
            except (KeyError, TypeError) as e:
                # If sort fails, return unsorted list
                return items
        return items
    
    def _check_response(self, status_code: int, response: dict) -> dict:
        """Check and handle HTTP response based on status code.
        
        Validates response and logs appropriate messages based on HTTP status.
        Captures both standard error codes (from config) and server-provided error messages.
        See config/api_error_codes.json for reference.
        
        Args:
            status_code (int): HTTP status code from response
            response (dict): Response data from API
        
        Returns:
            dict: Validated response data with error info if applicable
        """
        error_config = ERROR_CODES_CONFIG.get("error_codes", {})
        status_info = error_config.get(str(status_code), {})
        
        # Extract server error message if present (common fields: error, message, strError)
        server_response = response.get("error") or response.get("message") or response.get("strError")
        
        # Success case
        if 200 <= status_code < 300:
            if not response:
                logging.warning(f"Status {status_code}: Empty response body")
                return {"error": f"Empty response (status {status_code})"}
            return response
        
        # Error cases (4xx and 5xx)
        elif status_code >= 400:
            error_category = "Client error" if 400 <= status_code < 500 else "Server error"
            known_error = f"{status_info.get('status', 'Unknown')}: {status_info.get('description', error_category)}"
            error_msg = known_error if not server_response else f"{known_error} - Server: {server_response}"
            logging.error(f"Status {status_code}: {error_msg}")
            return {"error": error_msg, "status_code": status_code, "server_response": server_response}
        
        # Other
        else:
            logging.warning(f"Unexpected status code: {status_code}")
            return response if response else {"error": f"Unexpected status {status_code}"}
    
    def _make_api_request(self, endpoint: str, params: dict | None = None, partner_api: bool = False, return_status: bool = False) -> dict | tuple:
        """Make a request to the Steam API and return the JSON response.
        
        Args:
            endpoint (str): The API endpoint to call (e.g., "/ISteamUser/GetPlayerSummaries/v2/").
            params (dict, optional): Additional parameters to include in the request. Defaults to None (creates fresh dict).
            partner_api (bool, optional): Whether to use the partner API URL. Defaults to False.
            return_status (bool, optional): If True, return (status_code, response). If False, return response only. Defaults to False.
        
        Returns:
            dict: JSON response (if return_status=False) or empty dict on error
            tuple: (status_code, response_dict) if return_status=True, or (500, {}) on error
        """
        if params is None:
            params = {}
        
        params["key"] = self.api_key
        api_url = self._get_api_url(partner_api)
        request_url = f"{api_url}{endpoint}"

        try:
            # Time the HTTP request
            start_request = time.time()
            response = requests.get(request_url, params=params)
            request_time = time.time() - start_request
            
            # Time the JSON parsing
            start_parse = time.time()
            json_response = response.json()
            parse_time = time.time() - start_parse
            
            # Time the validation
            start_validate = time.time()
            validated_response = self._check_response(response.status_code, json_response)
            validate_time = time.time() - start_validate
            
            # Optional: Log breakdown (comment out if too verbose)
            print(f"  [BREAKDOWN] Network: {request_time:.3f}s | Parse: {parse_time:.3f}s | Validate: {validate_time:.3f}s")
            
            if return_status:
                return response.status_code, validated_response
            return validated_response

        except requests.exceptions.RequestException as e:
            # Log exception type only, never log full URL (contains API key)
            logging.error(f"API request failed: {type(e).__name__}")
            error_response = {"error": "Request failed. Check server logs for details."}
            if return_status:
                return 500, error_response
            return error_response

    def run_parallel_requests(self, *tasks):
        """Execute multiple request methods in parallel with timing.
        
        Args:
            *tasks: Tuples of (method, args_tuple)
            
        Example:
            raw, schema = self.run_parallel(
                (self.fetch_user_achievements, (steam_id, app_id)),
                (self.fetch_schema_for_game, (app_id,))
            )
        """
        with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
            futures = []
            for method, args in tasks:
                future = executor.submit(method, *args)
                futures.append(future)
            
            results = []
            for future in futures:
                result = future.result()
                results.append(result)
            return tuple(results)
    
def main():
    # Example usage of SteamAPIHandler
    api_handler = SteamAPIHandler()

    # timed decorator example
    @timed("[API] fetch_user_achievements")
    def fetch_user_achievements(steamid, appid):
        return api_handler._make_api_request(
            endpoint="/ISteamUserStats/GetUserStatsForGame/v2/",
            params={"steamid": steamid, "appid": appid}
        )

    # Allows for timing of calls to the Steam API and logging of execution time without manual code in each function.
    # You'll see this in other parts of the codebase where we want to measure execution time for API calls.

if __name__ == "__main__":
    main()