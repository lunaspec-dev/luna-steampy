# cache.py
# a script designed to add a simple reusable cache to the program, raw response data from the api can be cached for a set amount of time, 
# this will help reduce the number of api calls made to the steam api and improve performance

# imports
import time
from cachetools import TTLCache

class APICache:
    def __init__(self, ttl=3600):
        self.cache = TTLCache(maxsize=100, ttl=ttl)
    
    def get(self, key):
        return self.cache.get(key)
    
    def set(self, key, value):
        self.cache[key] = value