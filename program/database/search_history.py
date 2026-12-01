"""
Search History Manager - Tracks game/player searches per session with automatic TTL cleanup
"""

from pymongo import MongoClient
from datetime import datetime, timedelta
import logging
import sys
import uuid
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import MONGO_URI

class SearchHistoryManager:
    def __init__(self, uri=None, db_name="steam_api_data", max_retries=3):
        # Pull MONGO_URI from config (which reads the docker-compose-injected env var).
        self.uri = uri or MONGO_URI
        self.logger = logging.getLogger(__name__)
        self.client = None
        self.db = None
        self.collection = None
        
        # Retry connection if MongoDB isn't ready yet
        for attempt in range(max_retries):
            try:
                self.client = MongoClient(self.uri, serverSelectionTimeoutMS=5000, connectTimeoutMS=5000)
                self.db = self.client[db_name]
                self.collection = self.db["search_history"]
                
                # Verify connection works
                self.client.admin.command('ping')
                
                # Create TTL index: automatically delete docs 7 days after creation
                self.collection.create_index("created_at", expireAfterSeconds=604800)  # 7 days
                # Index for fast session-based queries
                self.collection.create_index("session_id")
                self.logger.info("Search history collection initialized with 7-day TTL and session indexing")
                return  # Success!
                
            except Exception as e:
                self.logger.warning(f"MongoDB connection attempt {attempt + 1}/{max_retries} failed: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)  # Wait 2 seconds before retry
        
        # All retries failed
        raise Exception(f"Could not connect to MongoDB after {max_retries} attempts")
        self.logger.info("Search history collection initialized with 7-day TTL and session indexing")
    
    def log_search(self, game_id, steam_id, session_id, game_name=None, sort_by=None):
        """Log a game/player search to history (per session). Updates existing entry if already searched."""
        try:
            # Check if this game_id+steam_id already exists in this session (within last hour)
            cutoff_time = datetime.utcnow() - timedelta(hours=1)
            existing = self.collection.find_one({
                "session_id": session_id,
                "game_id": int(game_id),
                "steam_id": steam_id,
                "created_at": {"$gte": cutoff_time}
            })
            
            if existing:
                # Update existing entry with new sort_by and timestamp
                self.collection.update_one(
                    {"_id": existing["_id"]},
                    {"$set": {
                        "sort_by": sort_by or "display_name",
                        "created_at": datetime.utcnow()
                    }}
                )
                self.logger.info(f"Updated search history: session={session_id}, game_id={game_id}, steam_id={steam_id}, sort_by={sort_by}")
            else:
                # Create new entry
                search_doc = {
                    "session_id": session_id,
                    "game_id": int(game_id),
                    "steam_id": steam_id,
                    "game_name": game_name or f"Game {game_id}",
                    "sort_by": sort_by or "display_name",
                    "created_at": datetime.utcnow()
                }
                
                self.collection.insert_one(search_doc)
                self.logger.info(f"Logged new search: session={session_id}, game_id={game_id}, steam_id={steam_id}, game_name={game_name}, sort_by={sort_by}")
            
            return True
        
        except Exception as e:
            self.logger.error(f"Error logging search: {e}")
            return False
    
    def get_history(self, session_id, limit=20):
        """Get search history for a specific session, most recent first"""
        try:
            docs = list(
                self.collection.find({"session_id": session_id})
                .sort("created_at", -1)  # Sort by newest first
                .limit(limit)
            )
            
            # Clean up Mongo ObjectID for JSON serialization
            for doc in docs:
                doc["_id"] = str(doc["_id"])
                # Format the timestamp as ISO string
                if "created_at" in doc:
                    doc["created_at"] = doc["created_at"].isoformat()
            
            return docs
        
        except Exception as e:
            self.logger.error(f"Error fetching history: {e}")
            return []
    
    def delete_by_id(self, history_id, session_id):
        """Delete a specific history entry (must own it via session)"""
        try:
            from bson import ObjectId
            result = self.collection.delete_one({
                "_id": ObjectId(history_id),
                "session_id": session_id  # Only allow deletion of own entries
            })
            if result.deleted_count > 0:
                self.logger.info(f"Deleted history entry: {history_id} (session={session_id})")
                return True
            else:
                self.logger.warning(f"Attempted unauthorized deletion: {history_id} (session={session_id})")
                return False
        
        except Exception as e:
            self.logger.error(f"Error deleting history: {e}")
            return False
    
    def clear_session_history(self, session_id):
        """Clear all search history for a session"""
        try:
            result = self.collection.delete_many({"session_id": session_id})
            self.logger.info(f"Cleared {result.deleted_count} history entries for session={session_id}")
            return result.deleted_count
        
        except Exception as e:
            self.logger.error(f"Error clearing history: {e}")
            return 0
    
    def close(self):
        self.client.close()

