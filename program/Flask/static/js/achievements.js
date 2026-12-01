/**
 * Game achievements module for Luna-Steampy
 * Handles achievement fetching, filtering, and sorting
 */

let currentData = null;
let currentSort = 'display_name';
let currentAppId = null;
let currentFilter = 'all';

/**
 * Initialize achievements module
 */
function initAchievements() {
  // Step 1: Load game schema when user clicks "Load Game"
  const loadSchemaBtn = document.getElementById('load-schema-btn');
  if (loadSchemaBtn) {
    loadSchemaBtn.addEventListener('click', async (e) => {
      e.preventDefault();
      await loadGameSchema();
    });
  }

  // Step 2: Load achievements when user submits steam ID
  const achievementsForm = document.getElementById('achievements-form');
  if (achievementsForm) {
    achievementsForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      await fetchAchievements('display_name');
    });
  }

  // Tab switching
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      currentFilter = btn.dataset.filter;  // Track current filter
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      renderAchievements(currentFilter);
    });
  });

  // Sort switching (requests backend sort, uses lazy caching)
  document.querySelectorAll('.sort-btn').forEach(btn => {
    btn.addEventListener('click', async (e) => {
      e.preventDefault();
      await fetchAchievements(btn.dataset.sort);
    });
  });

  // Auto-load from URL query params (e.g. navigated here from search history)
  autoLoadFromQueryParams();
}

/**
 * If the page URL contains app_id/steam_id (and optional sort_by) query params,
 * pre-fill the forms and automatically load the schema + achievements.
 * Used when navigating here from a search history entry on another page.
 */
async function autoLoadFromQueryParams() {
  const params = new URLSearchParams(window.location.search);
  const appId = params.get('app_id');
  const steamId = params.get('steam_id');
  const sortBy = params.get('sort_by') || 'display_name';

  if (!appId) return;

  document.getElementById('app_id').value = appId;
  await loadGameSchema();

  if (steamId) {
    document.getElementById('steam_id').value = steamId;
    await fetchAchievements(sortBy);
  }
}

/**
 * Load and cache game schema, display all achievements
 */
async function loadGameSchema() {
  const appId = document.getElementById('app_id').value.trim();

  if (!appId) {
    showError('error', 'Please enter an App ID');
    return;
  }

  if (!isValidAppId(appId)) {
    showError('error', 'Invalid App ID format');
    return;
  }

  currentAppId = appId;
  showLoading('loading');
  hideError('error');

  try {
    const url = buildUrl('/api/game/schema', { app_id: appId });
    const schemaData = await fetchAPI(url);

    if (schemaData.error) {
      showError('error', `Failed to load game: ${schemaData.error}`);
      hideLoading('loading');
      return;
    }

    // Format schema into achievement structure for display
    const achievements = Object.values(schemaData).map(ach => ({
      steam_internal_name: ach.name,
      display_name: ach.displayName || 'Unknown Achievement',
      description: ach.description || '',
      status: {
        achieved: false,  // Not yet compared with user achievements
        unlock_time: 0,
        unlock_time_human: '',
        icon_url: ach.icon || '',
        icon_url_gray: ach.icongray || '',
        hidden_by_default: ach.hidden || 0
      }
    }));

    // Store for display
    currentData = {
      game_name: `Game ${appId}`,
      split_achievements: {
        achieved: [],
        locked: achievements
      },
      achieved_count: 0,
      locked_count: achievements.length
    };

    // Update the game name display
    document.getElementById('game-name').textContent = currentData.game_name;

    // Show game info and achievement display
    document.getElementById('game-info').style.display = 'block';
    document.getElementById('achievement-controls').style.display = 'block';
    
    // Disable Time sort for schema-only view (all unlock times are 0)
    document.querySelectorAll('.sort-btn').forEach(btn => {
      if (btn.dataset.sort === 'unlock_time') {
        btn.disabled = true;
        btn.style.opacity = '0.5';
      }
    });
    
    // Show schema tabs (visible/hidden), hide user tabs (achieved/locked)
    document.getElementById('visible-tab').style.display = 'inline-block';
    document.getElementById('hidden-tab').style.display = 'inline-block';
    document.getElementById('achieved-tab').style.display = 'none';
    document.getElementById('locked-tab').style.display = 'none';
    
    // Update counts
    document.getElementById('total-count').textContent = currentData.locked_count;
    document.getElementById('visible-count').textContent = achievements.filter(a => !a.status.hidden_by_default).length;
    document.getElementById('hidden-count').textContent = achievements.filter(a => a.status.hidden_by_default).length;
    
    // Display all achievements (locked until user compares)
    renderAchievements('all');
    hideLoading('loading');
  } catch (err) {
    showError('error', `Error loading game: ${err.message}`);
    hideLoading('loading');
  }
}

/**
 * Fetch achievements from API with optional sort
 * @param {string} sortBy - Sort field (display_name or unlock_time)
 */
async function fetchAchievements(sortBy) {
  const steamId = document.getElementById('steam_id').value.trim();
  const appId = currentAppId;

  if (!steamId || !appId) {
    showError('error', 'Please enter Steam ID and App ID');
    return;
  }

  if (!isValidSteamId(steamId)) {
    showError('error', 'Invalid Steam ID format (should be 17-19 digits)');
    return;
  }

  if (!isValidAppId(appId)) {
    showError('error', 'Invalid App ID format (should be 1-7 digits)');
    return;
  }

  showLoading('loading');
  hideError('error');

  try {
    const url = buildUrl('/api/game/achievements', {
      steam_id: steamId,
      app_id: appId,
      sort_by: sortBy
    });

    currentData = await fetchAPI(url);
    currentSort = sortBy;
    displayAchievements();
    
    // Refresh search history after successful search
    if (typeof searchHistory !== 'undefined') {
      searchHistory.refresh();
    }
  } catch (error) {
    showError('error', error.message);
  } finally {
    hideLoading('loading');
  }
}

/**
 * Display achievements after successful fetch
 */
function displayAchievements() {
  if (!currentData || !currentData.split_achievements) return;

  document.getElementById('game-name').textContent = currentData.game_name;
  document.getElementById('achieved-count').textContent = currentData.achieved_count;
  document.getElementById('locked-count').textContent = currentData.locked_count;
  document.getElementById('total-count').textContent = currentData.achieved_count + currentData.locked_count;

  document.getElementById('game-info').style.display = 'block';
  
  // Switch to user data tabs (hide schema tabs)
  document.getElementById('visible-tab').style.display = 'none';
  document.getElementById('hidden-tab').style.display = 'none';
  document.getElementById('achieved-tab').style.display = 'inline-block';
  document.getElementById('locked-tab').style.display = 'inline-block';
  
  // Re-enable Time sort for user data
  document.querySelectorAll('.sort-btn').forEach(btn => {
    if (btn.dataset.sort === 'unlock_time') {
      btn.disabled = false;
      btn.style.opacity = '1';
    }
  });
  
  // Render using current filter (preserves "Locked" or "Unlocked" selection after sort)
  renderAchievements(currentFilter);

  // Update sort buttons to reflect current sort
  document.querySelectorAll('.sort-btn').forEach(btn => {
    btn.classList.remove('active');
    if (btn.dataset.sort === currentSort) btn.classList.add('active');
  });
}

/**
 * Render achievements based on filter (data already sorted by backend)
 * @param {string} filter - Filter type (all, achieved, locked, visible, hidden)
 */
function renderAchievements(filter) {
  const container = document.getElementById('achievements-container');
  if (!container) return;

  container.innerHTML = '';

  if (!currentData || !currentData.split_achievements) return;

  const achieved = currentData.split_achievements.achieved || [];
  const locked = currentData.split_achievements.locked || [];

  let achievements = [];
  
  // If viewing schema only (no user data), filter by hidden/visible
  if (achieved.length === 0 && locked.length > 0) {
    if (filter === 'visible') {
      achievements = locked.filter(a => !a.status.hidden_by_default);
    } else if (filter === 'hidden') {
      achievements = locked.filter(a => a.status.hidden_by_default);
    } else {
      achievements = locked;
    }
  } else {
    // User data loaded, filter by achieved/locked
    if (filter === 'achieved') {
      achievements = achieved;
    } else if (filter === 'locked') {
      achievements = locked;
    } else {
      achievements = achieved.concat(locked);
    }
  }

  if (achievements.length === 0) {
    container.innerHTML = '<p class="no-results">No achievements found.</p>';
    return;
  }

  achievements.forEach(achievement => {
    const isAchieved = achievement.status.achieved;
    const isHidden = achievement.status.hidden_by_default;
    const isLockedHidden = !isAchieved && isHidden;
    const hasUserData = currentData && currentData.split_achievements; // True if user data loaded
    
    // Show spoiler toggle for locked hidden achievements when viewing user data
    const shouldShowSpoiler = hasUserData && isLockedHidden;
    const spoilerId = `spoiler-${Math.random().toString(36).substr(2, 9)}`;
    
    let descriptionHtml = '';
    if (shouldShowSpoiler) {
      descriptionHtml = `
        <div class="spoiler-container">
          <p class="achievement-description-spoiler" id="${spoilerId}-label">
            Description - Hidden by Steam
          </p>
          <p class="achievement-description" id="${spoilerId}-text" style="display: none;">
            ${escapeHtml(achievement.description || 'No description')}
          </p>
          <button class="spoiler-toggle" onclick="toggleSpoiler('${spoilerId}')">Show</button>
        </div>
      `;
    } else {
      descriptionHtml = `<p class="achievement-description">${escapeHtml(achievement.description || 'No description')}</p>`;
    }
    
    const html = `
      <div class="achievement-card">
        <div class="achievement-icon">
          <img src="${isAchieved ? achievement.status.icon_url : achievement.status.icon_url_gray}" alt="${achievement.display_name}" loading="lazy">
        </div>
        <div class="achievement-info">
          <h3>${escapeHtml(achievement.display_name)}</h3>
          ${descriptionHtml}
          ${isAchieved && achievement.status.unlock_time != 0 ? `<p class="achievement-unlock-time">Unlocked: ${escapeHtml(achievement.status.unlock_time_human)}</p>` : ''}
          ${!isAchieved && achievement.status.hidden_by_default ? '<p class="achievement-hidden">(Hidden Achievement)</p>' : ''}
        </div>
        <div class="achievement-status ${isAchieved ? 'achieved' : 'locked'}">
          <span>${isAchieved ? 'Unlocked' : 'Locked'}</span>
        </div>
      </div>
    `;
    container.innerHTML += html;
  });
}

/**
 * Toggle spoiler visibility
 * @param {string} spoilerId - Unique spoiler ID
 */
function toggleSpoiler(spoilerId) {
  const label = document.getElementById(`${spoilerId}-label`);
  const text = document.getElementById(`${spoilerId}-text`);
  const button = event.target;
  
  const isHidden = text.style.display === 'none';
  text.style.display = isHidden ? 'block' : 'none';
  label.style.display = isHidden ? 'none' : 'block';
  button.textContent = isHidden ? 'Hide' : 'Show';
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
document.addEventListener('DOMContentLoaded', initAchievements);
