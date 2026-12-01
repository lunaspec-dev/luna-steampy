// Search History Management

class SearchHistory {
    constructor() {
        this.historyList = document.getElementById('history-list');
        this.clearBtn = document.getElementById('clear-history-btn');
        this.gameNameCache = {};  // Cache game names to avoid repeated API calls
        this.init();
    }

    async init() {
        this.clearBtn.addEventListener('click', () => this.clearAll());
        await this.load();
    }

    async getGameName(gameId) {
        // Return cached name if available
        if (this.gameNameCache[gameId]) {
            return this.gameNameCache[gameId];
        }
        
        // Fetch schema to get game name
        try {
            const response = await fetch(`/api/game/schema?app_id=${gameId}`);
            const schema = await response.json();
            const gameName = schema.game?.achievements?.[0]?.name || `Game ${gameId}`;
            this.gameNameCache[gameId] = gameName;
            return gameName;
        } catch (error) {
            return `Game ${gameId}`;
        }
    }

    async load() {
        try {
            const response = await fetch('/api/history');
            const data = await response.json();
            
            if (data.history && data.history.length > 0) {
                this.render(data.history);
            } else {
                this.showEmpty();
            }
        } catch (error) {
            console.error('Error loading history:', error);
            this.showEmpty();
        }
    }

    async refresh() {
        await this.load();
    }

    async render(entries) {
        this.historyList.innerHTML = '';
        
        for (const entry of entries) {
            const item = document.createElement('div');
            item.className = 'history-item';
            item.style.cursor = 'pointer';
            
            const timestamp = new Date(entry.created_at).toLocaleString();
            // Use stored game_name or fallback to fetching if not available
            const gameName = entry.game_name || await this.getGameName(entry.game_id);
            
            item.innerHTML = `
                <div class="history-item-content">
                    <div class="history-info">
                        <strong>${gameName}</strong>
                        <small>${entry.steam_id}</small>
                    </div>
                    <small class="history-time">${timestamp}</small>
                </div>
                <button class="btn btn-sm btn-delete" data-id="${entry._id}">×</button>
            `;
            
            // Click anywhere on the item (except delete button) to re-fetch
            const content = item.querySelector('.history-item-content');
            content.addEventListener('click', () => this.refetch(entry.game_id, entry.steam_id, entry.sort_by));
            
            const deleteBtn = item.querySelector('.btn-delete');
            deleteBtn.addEventListener('click', (e) => {
                e.stopPropagation();  // Don't trigger refetch when deleting
                this.delete(entry._id);
            });
            
            this.historyList.appendChild(item);
        }
    }

    refetch(gameId, steamId, sortBy = 'display_name') {
        // If we're not on the game page (no achievements display available here),
        // navigate to the game page with query params so it can auto-load there.
        if (typeof displayAchievements !== 'function') {
            console.log('Not on game page, redirecting with params:', gameId, steamId, sortBy);
            window.location.href = `/game?app_id=${gameId}&steam_id=${steamId}&sort_by=${sortBy}`;
            return;
        }

        // Directly fetch and display, bypassing the form
        console.log('History refetch called:', gameId, steamId, 'sort_by:', sortBy);
        const url = `/api/game/achievements?steam_id=${steamId}&app_id=${gameId}&sort_by=${sortBy}`;
        console.log('Fetching:', url);
        
        fetch(url)
            .then(r => {
                console.log('Response status:', r.status);
                return r.json();
            })
            .then(data => {
                console.log('Data received:', data);
                // Update currentData globally if achievements.js has it
                if (typeof currentData !== 'undefined') {
                    console.log('Updating currentData');
                    currentData = data;
                    // FIX: Also update currentAppId and currentSort so sort buttons work correctly
                    if (typeof currentAppId !== 'undefined') {
                        currentAppId = gameId;
                    }
                    if (typeof currentSort !== 'undefined') {
                        currentSort = sortBy;
                    }
                    if (typeof displayAchievements === 'function') {
                        console.log('Calling displayAchievements');
                        displayAchievements();
                    }
                } else {
                    console.log('currentData not defined');
                }
                
                // Update form inputs
                const appIdInput = document.querySelector('input[name="app_id"]') || document.querySelector('input[placeholder*="Game"]');
                const steamIdInput = document.querySelector('input[name="steam_id"]') || document.querySelector('input[placeholder*="Steam"]');
                if (appIdInput) appIdInput.value = gameId;
                if (steamIdInput) steamIdInput.value = steamId;
            })
            .catch(err => console.error('History refetch failed:', err));
    }

    showEmpty() {
        this.historyList.innerHTML = '<p class="history-empty">No searches yet</p>';
    }

    async delete(historyId) {
        try {
            const response = await fetch(`/api/history/${historyId}`, {
                method: 'DELETE'
            });
            
            if (response.ok) {
                await this.load();
            } else {
                alert('Failed to delete history entry');
            }
        } catch (error) {
            console.error('Error deleting history:', error);
            alert('Error deleting history entry');
        }
    }

    async clearAll() {
        if (!confirm('Clear all search history?')) return;
        
        try {
            const response = await fetch('/api/history', {
                method: 'DELETE'
            });
            
            if (response.ok) {
                await this.load();
            } else {
                alert('Failed to clear history');
            }
        } catch (error) {
            console.error('Error clearing history:', error);
            alert('Error clearing history');
        }
    }
}

// Initialize history on page load
let searchHistory;
document.addEventListener('DOMContentLoaded', () => {
    searchHistory = new SearchHistory();
});
