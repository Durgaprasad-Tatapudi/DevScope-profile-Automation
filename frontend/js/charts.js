/**
 * DevScope — Charts (charts.js)
 * Renders Chart.js visualizations on the dashboard.
 * Depends on: Chart.js CDN + window.__devscope (set by ui.js)
 */

(function () {
    'use strict';

    const MAX_RETRIES = 20;
    let _retryCount = 0;
    let _chartInstance = null;

    // Wait for ui.js to expose data
    function init() {
        const ctx = window.__devscope;
        if (!ctx) {
            _retryCount++;
            if (_retryCount >= MAX_RETRIES) {
                console.warn('DevScope charts: gave up waiting for data after', MAX_RETRIES, 'retries.');
                return;
            }
            setTimeout(init, 100);
            return;
        }

        renderConsistencyRadar(ctx.scores);
    }

    // ══════════════════════════════════════════════
    // Consistency Radar Chart (Card 8)
    // ══════════════════════════════════════════════
    function renderConsistencyRadar(scores) {
        const canvas = document.getElementById('chart-consistency');
        if (!canvas || typeof Chart === 'undefined') return;

        // Destroy previous chart instance if it exists
        if (_chartInstance) {
            _chartInstance.destroy();
            _chartInstance = null;
        }

        // Also check for Chart.js internal reference
        const existingChart = Chart.getChart(canvas);
        if (existingChart) {
            existingChart.destroy();
        }

        const labels = ['Problem', 'Competitive', 'Skill', 'Activity', 'Badges'];
        const values = [
            scores.problem_score      || 0,
            scores.competitive_score  || 0,
            scores.skill_score        || 0,
            scores.activity_score     || 0,
            scores.badge_score        || 0,
        ];

        _chartInstance = new Chart(canvas, {
            type: 'radar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Score Profile',
                    data: values,
                    backgroundColor: 'rgba(99, 102, 241, 0.15)',
                    borderColor: 'rgba(99, 102, 241, 0.8)',
                    borderWidth: 2,
                    pointBackgroundColor: '#6366f1',
                    pointBorderColor: '#fff',
                    pointBorderWidth: 1,
                    pointRadius: 4,
                    pointHoverRadius: 6,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        backgroundColor: 'rgba(10, 10, 26, 0.9)',
                        titleColor: '#f1f5f9',
                        bodyColor: '#94a3b8',
                        borderColor: 'rgba(255,255,255,0.1)',
                        borderWidth: 1,
                        cornerRadius: 8,
                        padding: 10,
                        callbacks: {
                            label: function(ctx) {
                                return ctx.label + ': ' + Math.round(ctx.raw) + '/100';
                            },
                        },
                    },
                },
                scales: {
                    r: {
                        beginAtZero: true,
                        max: 100,
                        ticks: {
                            stepSize: 20,
                            color: 'rgba(148, 163, 184, 0.5)',
                            backdropColor: 'transparent',
                            font: { size: 9 },
                        },
                        grid: {
                            color: 'rgba(255, 255, 255, 0.06)',
                        },
                        angleLines: {
                            color: 'rgba(255, 255, 255, 0.06)',
                        },
                        pointLabels: {
                            color: '#94a3b8',
                            font: { size: 11, weight: '500' },
                        },
                    },
                },
            },
        });
    }

    // ── Start ────────────────────────────────────
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
