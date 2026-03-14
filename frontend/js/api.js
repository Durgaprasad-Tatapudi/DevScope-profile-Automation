/**
 * DevScope — API Client (api.js)
 * Handles form submission, POST to backend, loading state, and redirect.
 * Loaded on index.html only.
 */

(function () {
    'use strict';

    // ── API URL Configuration ───────────────────
    // Read from <meta name="api-base-url">, fallback to window.location.origin
    const metaTag = document.querySelector('meta[name="api-base-url"]');
    const API_BASE = (metaTag && metaTag.content) ? metaTag.content.replace(/\/+$/, '') : window.location.origin;

    // ── Request Timeout (ms) ────────────────────
    const REQUEST_TIMEOUT_MS = 10000;

    // ── DOM References ───────────────────────────
    const form = document.getElementById('analyze-form');
    const btnLabel = document.getElementById('btn-label');
    const btnLoading = document.getElementById('btn-loading');
    const analyzeBtn = document.getElementById('analyze-btn');
    const errorArea = document.getElementById('error-area');
    const errorText = document.getElementById('error-text');

    if (!form) return; // Guard: only run on index.html

    // ── Show / Hide Error ────────────────────────
    function showError(message) {
        errorText.textContent = message;
        errorArea.classList.remove('hidden');
        errorArea.classList.add('flex');
    }

    function hideError() {
        errorArea.classList.add('hidden');
        errorArea.classList.remove('flex');
        errorText.textContent = '';
    }

    // ── Loading State ────────────────────────────
    function setLoading(isLoading) {
        analyzeBtn.disabled = isLoading;
        if (isLoading) {
            btnLabel.classList.add('hidden');
            btnLoading.classList.remove('hidden');
            btnLoading.style.display = 'inline-flex';
        } else {
            btnLabel.classList.remove('hidden');
            btnLoading.classList.add('hidden');
            btnLoading.style.display = '';
        }
    }

    // ── Form Submission ──────────────────────────
    form.addEventListener('submit', async function (e) {
        e.preventDefault();
        hideError();

        const leetcodeUrl = document.getElementById('leetcode_url').value.trim();
        const hackerrankUrl = document.getElementById('hackerrank_url').value.trim();

        // Client-side validation
        if (!leetcodeUrl && !hackerrankUrl) {
            showError('Please enter at least one platform URL to analyze.');
            return;
        }

        // Build request payload
        const payload = {};
        if (leetcodeUrl) payload.leetcode_url = leetcodeUrl;
        if (hackerrankUrl) payload.hackerrank_url = hackerrankUrl;

        setLoading(true);

        // ── AbortController for timeout ──────────
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

        try {
            const response = await fetch(`${API_BASE}/analyze`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
                signal: controller.signal,
            });

            clearTimeout(timeoutId);

            const result = await response.json();

            if (!response.ok) {
                // Server returned an error status
                const detail = result.detail || result.message || 'Analysis failed. Please try again.';
                showError(detail);
                setLoading(false);
                return;
            }

            if (!result.success || !result.data) {
                showError(result.message || 'No analysis data returned.');
                setLoading(false);
                return;
            }

            // ── Success: store data and redirect ─
            sessionStorage.setItem('devscope_result', JSON.stringify(result.data));
            window.location.href = 'dashboard.html';

        } catch (err) {
            clearTimeout(timeoutId);

            if (err.name === 'AbortError') {
                showError('Server took too long to respond. Please try again later.');
            } else if (err.name === 'TypeError' || (err.message && (err.message.includes('Failed to fetch') || err.message.includes('NetworkError')))) {
                showError('Cannot reach the DevScope server. Make sure the backend is running.');
            } else {
                showError('Something went wrong: ' + (err.message || 'Unknown error'));
            }
            setLoading(false);
        }
    });
})();
