/**
 * Shared API utilities for Luna-Steampy web interface
 * Handles common patterns: fetch with error handling, UI state management (loading/errors)
 */

/**
 * Fetch data from API endpoint with error handling
 * @param {string} url - API endpoint URL
 * @param {Object} options - Fetch options (method, headers, body, etc.)
 * @param {number} timeout - Request timeout in ms (default: 30000)
 * @returns {Promise<Object>} Parsed JSON response
 * @throws {Error} If request fails or response is not ok
 */
async function fetchAPI(url, options = {}, timeout = 30000) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeout);

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      throw new Error(error.error || `HTTP ${response.status}: ${response.statusText}`);
    }

    return await response.json();
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error('Request timed out. Please try again.');
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
  }
}

/**
 * Show loading indicator
 * @param {string} elementId - ID of loading element to show
 */
function showLoading(elementId) {
  const element = document.getElementById(elementId);
  if (element) {
    element.style.display = 'block';
  }
}

/**
 * Hide loading indicator
 * @param {string} elementId - ID of loading element to hide
 */
function hideLoading(elementId) {
  const element = document.getElementById(elementId);
  if (element) {
    element.style.display = 'none';
  }
}

/**
 * Display error message
 * @param {string} elementId - ID of error element
 * @param {string} message - Error message to display
 */
function showError(elementId, message) {
  const errorDiv = document.getElementById(elementId);
  if (errorDiv) {
    errorDiv.textContent = message;
    errorDiv.style.display = 'block';
  }
}

/**
 * Hide error message
 * @param {string} elementId - ID of error element to hide
 */
function hideError(elementId) {
  const element = document.getElementById(elementId);
  if (element) {
    element.style.display = 'none';
  }
}

/**
 * Validate Steam ID format (should be numeric, 17-19 digits)
 * @param {string} steamId - Steam ID to validate
 * @returns {boolean} True if valid format
 */
function isValidSteamId(steamId) {
  return /^\d{17,19}$/.test(steamId);
}

/**
 * Validate App ID format (should be numeric, 1-7 digits)
 * @param {string} appId - App ID to validate
 * @returns {boolean} True if valid format
 */
function isValidAppId(appId) {
  return /^\d{1,7}$/.test(appId);
}

/**
 * Build URL with query parameters
 * @param {string} baseUrl - Base URL
 * @param {Object} params - Query parameters as key-value pairs
 * @returns {string} URL with encoded query string
 */
function buildUrl(baseUrl, params = {}) {
  const url = new URL(baseUrl, window.location.origin);
  Object.entries(params).forEach(([key, value]) => {
    if (value !== null && value !== undefined) {
      url.searchParams.append(key, value);
    }
  });
  return url.toString();
}
