/**
 * Player lookup module for Luna-Steampy
 * Handles player summary fetching and display
 */

/**
 * Initialize player lookup module
 */
function initPlayerLookup() {
  const form = document.getElementById('player-form');
  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      await fetchPlayer();
    });
  }
}

/**
 * Fetch player summary from API
 */
async function fetchPlayer() {
  const steamId = document.getElementById('steam_id').value.trim();

  if (!steamId) {
    showError('error', 'Please enter a Steam ID');
    return;
  }

  if (!isValidSteamId(steamId)) {
    showError('error', 'Invalid Steam ID format (should be 17-19 digits)');
    return;
  }

  showLoading('loading');
  hideError('error');

  try {
    const url = buildUrl('/api/player/summary', {
      steam_id: steamId
    });

    const data = await fetchAPI(url);
    
    if (data.players && data.players.length > 0) {
      displayPlayer(data.players[0]);
      
      // Refresh search history after successful search
      if (typeof searchHistory !== 'undefined') {
        searchHistory.refresh();
      }
    } else {
      showError('error', 'Player not found');
    }
  } catch (error) {
    showError('error', error.message);
  } finally {
    hideLoading('loading');
  }
}

/**
 * Display player information
 * @param {Object} player - Player data from API
 */
function displayPlayer(player) {
  if (!player || !player.data) return;

  const data = player.data;
  const location = data.location || {};
  const extra = data.extra || {};

  // Set player header info
  document.getElementById('player-name').textContent = escapeHtml(player.personaname || 'Unknown');
  document.getElementById('player-steamid').textContent = player.steamid;
  document.getElementById('player-avatar').src = data.avatar?.medium || '';
  document.getElementById('player-status').textContent = data.current_state_readable || 'Unknown';
  document.getElementById('profile-link').href = data.profileurl || '#';

  // Set account information
  document.getElementById('account-created').textContent = data.timecreatedreadable || 'N/A';
  document.getElementById('last-logoff').textContent = formatLastLogoff(data.lastlogoff) || 'N/A';

  // Set location info
  document.getElementById('country').textContent = location.country || 'N/A';
  document.getElementById('state').textContent = location.locstatecode || 'N/A';

  // Set extra data
  document.getElementById('clan-id').textContent = extra.primaryclanid || 'N/A';

  // Show player info section
  document.getElementById('player-info').style.display = 'block';
}

/**
 * Format last logoff timestamp to human-readable format
 * @param {number} timestamp - Unix timestamp
 * @returns {string} Formatted date string or empty if invalid
 */
function formatLastLogoff(timestamp) {
  if (!timestamp || timestamp === 0) return 'N/A';

  try {
    const date = new Date(timestamp * 1000);
    return date.toLocaleString();
  } catch (error) {
    return 'N/A';
  }
}

/**
 * Escape HTML special characters to prevent XSS
 * @param {string} text - Text to escape
 * @returns {string} Escaped text
 */
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', initPlayerLookup);
