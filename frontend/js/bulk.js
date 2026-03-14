/**
 * DevScope — Bulk Analysis Client (bulk.js)
 * Handles CSV upload, progress display, results table with sorting,
 * and drill-down to the individual dashboard.
 * Loaded on bulk.html only.
 */

(function () {
    'use strict';

    // ── API URL ──────────────────────────────────
    const metaTag = document.querySelector('meta[name="api-base-url"]');
    const API_BASE = (metaTag && metaTag.content) ? metaTag.content.replace(/\/+$/, '') : window.location.origin;

    // ── DOM References ───────────────────────────
    const form          = document.getElementById('bulk-form');
    const dropZone      = document.getElementById('drop-zone');
    const fileInput     = document.getElementById('csv-file');
    const fileInfo      = document.getElementById('file-info');
    const fileName      = document.getElementById('file-name');
    const clearFileBtn  = document.getElementById('clear-file');
    const errorArea     = document.getElementById('error-area');
    const errorText     = document.getElementById('error-text');
    const btnLabel      = document.getElementById('btn-label');
    const btnLoading    = document.getElementById('btn-loading');
    const uploadBtn     = document.getElementById('upload-btn');

    const uploadSection   = document.getElementById('upload-section');
    const progressSection = document.getElementById('progress-section');
    const progressBar     = document.getElementById('progress-bar');
    const progressText    = document.getElementById('progress-text');
    const resultsSection  = document.getElementById('results-section');
    const resultsBody     = document.getElementById('results-body');
    const resetBtn        = document.getElementById('reset-btn');

    const statTotal     = document.getElementById('stat-total');
    const statProcessed = document.getElementById('stat-processed');
    const statFailed    = document.getElementById('stat-failed');

    // ── Filter & Export Refs ─────────────────────
    const filterMinScore = document.getElementById('filter-min-score');
    const filterRisk     = document.getElementById('filter-risk');
    const filterBadge    = document.getElementById('filter-badge');
    const filterMinConf  = document.getElementById('filter-min-confidence');
    const filterShortlist= document.getElementById('filter-shortlist');
    const btnExportExcel = document.getElementById('btn-export-excel');

    if (!form) return;

    let selectedFile = null;
    let bulkResults = [];
    let currentSort = { key: 'rank', dir: 'asc' };

    // Load shortlist from localStorage
    let shortlist = [];
    try {
        shortlist = JSON.parse(localStorage.getItem('devscope_shortlist') || '[]');
    } catch {
        shortlist = [];
    }

    // ── Badge Helpers ────────────────────────────
    const BADGE_MAP = {
        'Elite Performer':    { css: 'badge-elite',   icon: '👑' },
        'Top Performer':      { css: 'badge-top',     icon: '⭐' },
        'Strong Candidate':   { css: 'badge-strong',  icon: '✓' },
        'Average Candidate':  { css: 'badge-average',  icon: '—' },
        'Needs Improvement':  { css: 'badge-needs',   icon: '↓' },
    };

    function badgeInfo(badge) {
        return BADGE_MAP[badge] || { css: 'badge-average', icon: '' };
    }

    // ── Badge sort order ─────────────────────────
    const BADGE_ORDER = {
        'Elite Performer': 5,
        'Top Performer': 4,
        'Strong Candidate': 3,
        'Average Candidate': 2,
        'Needs Improvement': 1,
    };

    // ── Drag & Drop ──────────────────────────────
    dropZone.addEventListener('click', () => fileInput.click());

    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('drag-over');
    });

    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('drag-over');
    });

    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('drag-over');
        if (e.dataTransfer.files.length > 0) {
            handleFile(e.dataTransfer.files[0]);
        }
    });

    fileInput.addEventListener('change', () => {
        if (fileInput.files.length > 0) {
            handleFile(fileInput.files[0]);
        }
    });

    clearFileBtn.addEventListener('click', () => {
        selectedFile = null;
        fileInput.value = '';
        fileInfo.classList.add('hidden');
        dropZone.classList.remove('hidden');
    });

    function handleFile(file) {
        if (!file.name.toLowerCase().endsWith('.csv')) {
            showError('Please select a CSV file.');
            return;
        }
        hideError();
        selectedFile = file;
        fileName.textContent = file.name;
        fileInfo.classList.remove('hidden');
    }

    // ── Error Display ────────────────────────────
    function showError(msg) {
        errorText.textContent = msg;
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
        uploadBtn.disabled = isLoading;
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

    // ── Filters & Handlers ───────────────────────
    function attachFilterListeners() {
        [filterMinScore, filterRisk, filterBadge, filterMinConf].forEach(el => {
            if (el) el.addEventListener('input', renderTable);
        });
        if (filterShortlist) filterShortlist.addEventListener('change', renderTable);
        if (btnExportExcel) btnExportExcel.addEventListener('click', exportBulkExcel);
    }
    attachFilterListeners();

    // ── Form Submit ──────────────────────────────
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        hideError();

        if (!selectedFile) {
            showError('Please select a CSV file first.');
            return;
        }

        setLoading(true);
        showProgress();

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            const response = await fetch(API_BASE + '/analyze-bulk', {
                method: 'POST',
                body: formData,
            });

            const result = await response.json();

            if (!response.ok) {
                const detail = result.detail || result.message || 'Bulk analysis failed.';
                showError(detail);
                setLoading(false);
                hideProgress();
                return;
            }

            // Success
            bulkResults = result.results || [];
            showResults(result);

        } catch (err) {
            if (err.name === 'TypeError' || (err.message && err.message.includes('Failed to fetch'))) {
                showError('Cannot reach the DevScope server. Make sure the backend is running.');
            } else {
                showError('Something went wrong: ' + (err.message || 'Unknown error'));
            }
            hideProgress();
        }

        setLoading(false);
    });

    // ── Progress ─────────────────────────────────
    function showProgress() {
        progressSection.classList.remove('hidden');
        uploadSection.style.opacity = '0.4';
        uploadSection.style.pointerEvents = 'none';
        let pct = 0;
        const interval = setInterval(() => {
            pct = Math.min(pct + Math.random() * 15, 90);
            progressBar.style.width = pct + '%';
            progressText.textContent = 'Analyzing profiles\u2026 ' + Math.round(pct) + '%';
        }, 500);
        form._progressInterval = interval;
    }

    function hideProgress() {
        if (form._progressInterval) clearInterval(form._progressInterval);
        progressBar.style.width = '100%';
        progressText.textContent = 'Complete!';
        setTimeout(() => {
            progressSection.classList.add('hidden');
            uploadSection.style.opacity = '';
            uploadSection.style.pointerEvents = '';
        }, 600);
    }

    // ── Show Results ─────────────────────────────
    function showResults(data) {
        hideProgress();
        statTotal.textContent = data.total_rows;
        statProcessed.textContent = data.processed;
        statFailed.textContent = data.failed;
        renderTable();
        resultsSection.classList.remove('hidden');
        uploadSection.classList.add('hidden');
    }

    // ── Render Table ─────────────────────────────
    function renderTable() {
        const filtered = getFilteredResults();
        
        const sorted = [...filtered].sort((a, b) => {
            let va, vb;

            switch (currentSort.key) {
                case 'rank':
                    va = a.rank; vb = b.rank; break;
                case 'score':
                    va = a.overall_score; vb = b.overall_score; break;
                case 'percentile':
                    va = a.percentile; vb = b.percentile; break;
                case 'badge':
                    va = BADGE_ORDER[a.badge] || 0;
                    vb = BADGE_ORDER[b.badge] || 0;
                    break;
                case 'risk':
                    const riskOrd = { low: 0, medium: 1, high: 2, critical: 3 };
                    va = riskOrd[a.risk_level] || 0;
                    vb = riskOrd[b.risk_level] || 0;
                    break;
                case 'mode':
                    va = a.mode; vb = b.mode; break;
                case 'recommendation':
                    va = a.recommendation; vb = b.recommendation; break;
                default:
                    va = a.rank; vb = b.rank;
            }

            if (typeof va === 'string') { va = va.toLowerCase(); vb = (vb || '').toLowerCase(); }
            if (va < vb) return currentSort.dir === 'asc' ? -1 : 1;
            if (va > vb) return currentSort.dir === 'asc' ? 1 : -1;
            return 0;
        });

        resultsBody.innerHTML = sorted.map((r) => {
            const scoreColor = r.overall_score >= 80 ? '#22c55e'
                : r.overall_score >= 60 ? '#6366f1'
                : r.overall_score >= 40 ? '#f59e0b'
                : r.overall_score >= 20 ? '#f97316'
                : '#ef4444';

            const riskClass = 'badge-' + (r.risk_level || 'low').toLowerCase();
            const modeClass = 'badge-' + r.mode;
            const bi = badgeInfo(r.badge);
            const hasError = r.error != null;

            const viewBtn = hasError
                ? '<span class="text-xs text-slate-600">\u2014</span>'
                : '<button class="btn-view text-xs px-3 py-1.5 rounded-lg font-medium text-white" data-index="' + bulkResults.indexOf(r) + '" onclick="window.__devscope_view(this.dataset.index)">View \u2192</button>';

            // Rank medal for top 3
            let rankDisplay = '#' + r.rank;
            if (r.rank === 1) rankDisplay = '\uD83E\uDD47';
            else if (r.rank === 2) rankDisplay = '\uD83E\uDD48';
            else if (r.rank === 3) rankDisplay = '\uD83E\uDD49';

            const isShortlisted = shortlist.includes(r.display_label);
            const starClass = isShortlisted ? 'text-amber-400 opacity-100 scale-110' : 'text-slate-600 opacity-50 hover:opacity-100 hover:text-amber-400';

            return '<tr class="border-b border-white/5 hover:bg-white/[0.02] transition-colors ' + (hasError ? 'opacity-50' : '') + '">'
                + '<td class="px-4 py-3 text-center font-bold text-base">' + rankDisplay + '</td>'
                + '<td class="px-4 py-3">'
                +   '<p class="text-sm text-slate-200 font-medium truncate max-w-[240px]">' + escHtml(r.display_label) + '</p>'
                +   (hasError ? '<p class="text-[11px] text-red-400 mt-0.5">' + escHtml(r.error) + '</p>' : '')
                + '</td>'
                + '<td class="px-4 py-3 text-center">'
                +   '<div class="score-ring-mini mx-auto" style="background: conic-gradient(' + scoreColor + ' ' + ((r.overall_score / 100) * 360) + 'deg, rgba(255,255,255,0.06) 0deg)">'
                +     '<span class="text-white">' + Math.round(r.overall_score) + '</span>'
                +   '</div>'
                + '</td>'
                + '<td class="px-4 py-3 text-center">'
                +   '<span class="text-sm font-mono font-semibold ' + (r.percentile >= 75 ? 'text-emerald-400' : r.percentile >= 50 ? 'text-blue-400' : 'text-slate-400') + '">'
                +     r.percentile + '%'
                +   '</span>'
                + '</td>'
                + '<td class="px-4 py-3 text-center">'
                +   '<span class="inline-flex items-center gap-1 text-[11px] font-semibold px-2.5 py-1 rounded-full ' + bi.css + '">'
                +     bi.icon + ' ' + r.badge
                +   '</span>'
                + '</td>'
                + '<td class="px-4 py-3 text-center">'
                +   '<span class="inline-block text-[11px] font-semibold px-2 py-0.5 rounded-full ' + riskClass + '">'
                +     capitalize(r.risk_level || 'low')
                +   '</span>'
                + '</td>'
                + '<td class="px-4 py-3 text-center">'
                +   '<button class="transition-all duration-200 transform ' + starClass + '" onclick="window.__devscope_shortlist(\'' + r.display_label.replace(/'/g, "\\'") + '\')">'
                +     '⭐'
                +   '</button>'
                + '</td>'
                + '<td class="px-4 py-3">'
                +   '<span class="inline-block text-[11px] font-semibold uppercase px-2 py-0.5 rounded-full ' + modeClass + '">'
                +     r.mode
                +   '</span>'
                + '</td>'
                + '<td class="px-4 py-3 text-center">'
                +   '<span class="text-xs font-medium text-slate-300">' + escHtml(r.recommendation || '-') + '</span>'
                + '</td>'
                + '<td class="px-4 py-3 text-center">' + viewBtn + '</td>'
            + '</tr>';
        }).join('');

        // Update sort header visuals
        document.querySelectorAll('.sort-header').forEach(function (th) {
            th.classList.toggle('active', th.dataset.sort === currentSort.key);
            var icon = th.querySelector('.sort-icon');
            if (th.dataset.sort === currentSort.key) {
                icon.textContent = currentSort.dir === 'asc' ? '\u2191' : '\u2193';
            } else {
                icon.textContent = '\u2195';
            }
        });
    }

    // ── Sort Headers ─────────────────────────────
    document.querySelectorAll('.sort-header').forEach(function (th) {
        th.addEventListener('click', function () {
            var key = th.dataset.sort;
            if (currentSort.key === key) {
                currentSort.dir = currentSort.dir === 'asc' ? 'desc' : 'asc';
            } else {
                currentSort = { key: key, dir: 'asc' };
            }
            renderTable();
        });
    });

    // ── View Detail ──────────────────────────────
    window.__devscope_view = function (index) {
        // We need to find the specific row in the full dataset, not just filtered
        // index might be misleading if sorted/filtered.
        // Actually the button stores index of *bulkResults*.
        var row = bulkResults[index];
        if (!row || !row.analysis_data) return;

        // Inject ranking info so dashboard can display it
        var payload = row.analysis_data;
        payload._bulk_ranking = {
            rank: row.rank,
            percentile: row.percentile,
            badge: row.badge,
            total: bulkResults.length,
        };

        sessionStorage.setItem('devscope_result', JSON.stringify(payload));
        window.location.href = 'dashboard.html';
    };

    window.__devscope_shortlist = function(label) {
        if (shortlist.includes(label)) {
            shortlist = shortlist.filter(l => l !== label);
        } else {
            shortlist.push(label);
        }
        localStorage.setItem('devscope_shortlist', JSON.stringify(shortlist));
        renderTable();
    };

    // ── Export Excel ─────────────────────────────
    async function exportBulkExcel() {
        if (!bulkResults || !bulkResults.length) {
            alert('No results to export.');
            return;
        }

        const btn = btnExportExcel;
        const originalText = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner w-3 h-3 border-2"></span> Exporting...';

        try {
            const filtered = getFilteredResults();
            const payload = { results: filtered };

            const response = await fetch(API_BASE + '/export-bulk-excel', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
            });

            if (!response.ok) throw new Error('Export failed');

            const blob = await response.blob();
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = 'devscope_bulk_results.xlsx';
            a.click();
            URL.revokeObjectURL(url);
        } catch (e) {
            console.error('Export error:', e);
            alert('Export failed. Is the backend running?');
        } finally {
            btn.disabled = false;
            btn.innerHTML = originalText;
        }
    }

    // ── Filtering Logic ──────────────────────────
    function getFilteredResults() {
        const minScore = parseFloat(filterMinScore ? filterMinScore.value : 0) || 0;
        const targetRisk = filterRisk ? filterRisk.value : 'all';
        const targetBadge = filterBadge ? filterBadge.value : 'all';
        const minConf = parseFloat(filterMinConf ? filterMinConf.value : 0) || 0;
        const onlyShortlisted = filterShortlist ? filterShortlist.checked : false;

        return bulkResults.filter(r => {
            if ((r.overall_score || 0) < minScore) return false;
            if (targetRisk !== 'all' && (r.risk_level || 'low').toLowerCase() !== targetRisk) return false;
            if (targetBadge !== 'all' && (r.badge || '') !== targetBadge) return false;
            if ((r.confidence_score || 0) < minConf) return false;
            if (onlyShortlisted && !shortlist.includes(r.display_label)) return false;
            return true;
        });
    }

    // ── Reset ────────────────────────────────────
    resetBtn.addEventListener('click', function () {
        resultsSection.classList.add('hidden');
        uploadSection.classList.remove('hidden');
        selectedFile = null;
        fileInput.value = '';
        fileInfo.classList.add('hidden');
        dropZone.classList.remove('hidden');
        bulkResults = [];
        resultsBody.innerHTML = '';
    });

    // ── Utilities ────────────────────────────────
    function capitalize(s) {
        return s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
    }

    function escHtml(str) {
        var div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

})();
