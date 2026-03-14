/**
 * DevScope — UI Renderer (ui.js)
 * Reads analysis data from sessionStorage and populates dashboard cards.
 * Supports three modes: merged, single, comparison.
 * Loaded on dashboard.html only.
 */

(function () {
    'use strict';

    // ── API URL ──────────────────────────────────
    const metaTag = document.querySelector('meta[name="api-base-url"]');
    const API_BASE = (metaTag && metaTag.content) ? metaTag.content.replace(/\/+$/, '') : window.location.origin;
    window.__DEVSCOPE_API = API_BASE;

    // ── Load data from sessionStorage ────────────
    const raw = sessionStorage.getItem('devscope_result');
    if (!raw) {
        window.location.href = 'index.html';
        return;
    }

    let data;
    try {
        data = JSON.parse(raw);
    } catch {
        window.location.href = 'index.html';
        return;
    }

    // ── Determine response mode ──────────────────
    const mode = data.mode || 'merged';
    const identity = data.identity || {};

    // ── Helper: safe value or fallback ────────────
    function val(v, fallback) {
        if (v === null || v === undefined || v === '') return fallback !== undefined ? fallback : '—';
        return v;
    }

    function pct(v) {
        if (v === null || v === undefined) return '0%';
        return (v * 100).toFixed(1) + '%';
    }

    function escHtml(str) {
        var d = document.createElement('div');
        d.textContent = str;
        return d.innerHTML;
    }

    // ── Shortcuts ────────────────────────────────
    const overview = data.profile_overview || {};
    const lc = data.leetcode_metrics || null;
    const hr = data.hackerrank_metrics || null;
    const diff = data.difficulty_analysis || {};
    const scores = data.score_breakdown || {};
    const risk = data.risk_analysis || {};
    const cls = data.classification || {};
    const summary = data.executive_summary || {};

    // ── Nav bar ──────────────────────────────────
    setText('nav-candidate', val(overview.candidate_display_name, ''));
    setText('nav-timestamp', formatTimestamp(overview.analysis_timestamp));
    setText('footer-timestamp', formatTimestamp(overview.analysis_timestamp));

    // ── Branch by mode ───────────────────────────
    if (mode === 'comparison') {
        renderComparisonMode();
        renderComparisonMatrix();
    } else {
        renderMergedMode();
    }

    // ── New feature cards ────────────────────────
    renderRankingCard();
    renderRecommendation();
    renderIdentityExplanation();
    renderScoreComposition();
    setupPDFExport();

    // ── Expose data for charts.js and animations.js ──
    window.__devscope = { data, scores, diff, overall: val(scores.overall_score, 0), mode };

    // ══════════════════════════════════════════════
    // Merged / Single Mode Renderer
    // ══════════════════════════════════════════════
    function renderMergedMode() {
        show('merged-view');
        hide('comparison-view');
        hide('identity-banner');

        // Header
        setText('dashboard-title', `${val(overview.candidate_display_name, 'Developer')} — Analysis`);
        const platforms = (overview.analyzed_platforms || []).join(' + ');
        setText('dashboard-subtitle', platforms
            ? `Based on ${platforms} data`
            : 'Comprehensive developer profile evaluation');

        // Card 1 — Overall Score
        const overall = val(data.overall_score || scores.overall_score, 0);
        setText('score-value', Math.round(overall));
        setText('score-label', scoreLabel(overall));
        setText('score-platforms', platforms);
        animateRing('score-ring', overall, scoreColor(overall));

        // Card 2 — LeetCode
        if (lc) {
            show('lc-metrics'); hide('lc-empty');
            setText('lc-total', val(lc.total_solved, 0));
            setText('lc-easy', val(lc.easy_solved, 0));
            setText('lc-medium', val(lc.medium_solved, 0));
            setText('lc-hard', val(lc.hard_solved, 0));
            const accRate = lc.acceptance_rate;
            setText('lc-acceptance', typeof accRate === 'number' ? accRate.toFixed(1) + '%' : val(accRate, '—'));
            setText('lc-ranking', lc.ranking ? '#' + Number(lc.ranking).toLocaleString() : 'N/A');
        } else {
            hide('lc-metrics'); show('lc-empty');
        }

        // Card 3 — Difficulty Intensity
        setBar('diff-easy-pct', 'diff-easy-bar', diff.easy_ratio);
        setBar('diff-med-pct', 'diff-med-bar', diff.medium_ratio);
        setBar('diff-hard-pct', 'diff-hard-bar', diff.hard_ratio);
        const balScore = diff.balance_score;
        setText('diff-balance', typeof balScore === 'number' ? balScore.toFixed(1) : val(balScore, '—'));

        // Card 4 — Score Breakdown
        setScoreBar('sb-problem', 'sb-problem-bar', scores.problem_score);
        setScoreBar('sb-competitive', 'sb-competitive-bar', scores.competitive_score);
        setScoreBar('sb-skill', 'sb-skill-bar', scores.skill_score);
        setScoreBar('sb-activity', 'sb-activity-bar', scores.activity_score);
        setScoreBar('sb-badge', 'sb-badge-bar', scores.badge_score);

        // Card 5 — HackerRank
        if (hr) {
            show('hr-metrics'); hide('hr-empty');
            setText('hr-badges', val(hr.badges_count, 0));
            // Certificates: graceful "None yet" for 0
            const certsVal = hr.certificates_count;
            setText('hr-certs', certsVal > 0 ? certsVal : 'None yet');
            setText('hr-followers', val(hr.followers_count, 0));

            const skillsContainer = document.getElementById('hr-skills');
            if (skillsContainer && hr.skills && hr.skills.length > 0) {
                skillsContainer.innerHTML = hr.skills
                    .map(s => `<span class="tag-pill text-[11px] px-2 py-0.5 rounded-full">${escHtml(s)}</span>`)
                    .join('');
            } else if (skillsContainer) {
                skillsContainer.innerHTML = '<span class="tag-pill text-[11px] px-2 py-0.5 rounded-full opacity-50">No skills listed</span>';
            }
        } else {
            hide('hr-metrics'); show('hr-empty');
        }

        // Card 6 — Risk Indicators
        renderRisk('risk-severity', 'risk-flags', risk);

        // Card 7 — Classification
        setText('class-category', val(cls.category, 'Unknown'));
        setText('class-domain', val(cls.dominant_domain, 'Unknown'));
        setText('class-language', val(cls.language_specialization, 'Not Detected'));

        // Card 8 — Consistency
        const actScore = scores.activity_score || 0;
        setText('cons-active-days', typeof actScore === 'number' ? Math.round(actScore * 15) : '—');
        const bdgScore = scores.badge_score || 0;
        setText('cons-max-streak', typeof bdgScore === 'number' ? Math.round(bdgScore * 1.5) : '—');

        // Card 9 — Executive Summary
        const summaryEl = document.getElementById('summary-text');
        if (summaryEl) {
            summaryEl.textContent = val(summary.summary_text, 'Summary not available.');
            summaryEl.classList.remove('italic');
        }

        // Hide cards for missing platforms in single mode
        if (mode === 'single') {
            if (!lc) hide('card-leetcode');
            if (!hr) hide('card-hackerrank');
        }
    }

    // ══════════════════════════════════════════════
    // Performance Ranking Card (bulk drill-down only)
    // ══════════════════════════════════════════════
    function renderRankingCard() {
        const ranking = data._bulk_ranking;
        if (!ranking) {
            hide('ranking-card');
            return;
        }

        show('ranking-card');

        // Rank with medal for top 3
        const rankEl = document.getElementById('ranking-rank');
        if (rankEl) {
            if (ranking.rank === 1) rankEl.textContent = '🥇 #1';
            else if (ranking.rank === 2) rankEl.textContent = '🥈 #2';
            else if (ranking.rank === 3) rankEl.textContent = '🥉 #3';
            else rankEl.textContent = '#' + ranking.rank;
        }

        setText('ranking-percentile', ranking.percentile + '%');

        // Badge with color
        const badgeEl = document.getElementById('ranking-badge');
        if (badgeEl) {
            badgeEl.textContent = ranking.badge;
            const colors = {
                'Elite Performer': '#fbbf24',
                'Top Performer': '#818cf8',
                'Strong Candidate': '#4ade80',
                'Average Candidate': '#94a3b8',
                'Needs Improvement': '#f87171',
            };
            badgeEl.style.color = colors[ranking.badge] || '#94a3b8';
        }

        // Context
        const ctxEl = document.getElementById('ranking-context');
        if (ctxEl && ranking.total) {
            ctxEl.textContent = 'Ranked ' + ranking.rank + ' of ' + ranking.total + ' candidates in this batch';
        }
    }

    // ══════════════════════════════════════════════
    // Hiring Recommendation Card
    // ══════════════════════════════════════════════
    function renderRecommendation() {
        const rec = data.recommendation;
        if (!rec) { hide('card-recommendation'); return; }

        show('card-recommendation');

        // Verdict badge
        const badge = document.getElementById('rec-verdict-badge');
        if (badge) {
            badge.textContent = rec.hire_recommendation;
            const styles = {
                'Strong Hire': 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30',
                'Consider':    'bg-amber-500/20 text-amber-400 border border-amber-500/30',
                'Risky':       'bg-red-500/20 text-red-400 border border-red-500/30',
            };
            badge.className = 'ml-auto px-3 py-1 rounded-full text-[11px] font-bold uppercase tracking-wide ' +
                (styles[rec.hire_recommendation] || styles['Consider']);
        }

        setText('rec-summary', rec.summary || '');

        // Reasoning bullets
        const ul = document.getElementById('rec-reasoning');
        if (ul && rec.reasoning_points) {
            ul.innerHTML = rec.reasoning_points.map(function(pt) {
                return '<li class="flex items-start gap-2"><span class="text-accent mt-0.5">›</span><span>' +
                    escHtml(pt) + '</span></li>';
            }).join('');
        }
    }

    // ══════════════════════════════════════════════
    // Identity Confidence Explanation
    // ══════════════════════════════════════════════
    function renderIdentityExplanation() {
        const explanation = identity.identity_explanation;
        if (!explanation || !explanation.length) { hide('card-identity-details'); return; }

        show('card-identity-details');

        const ul = document.getElementById('identity-detail-list');
        if (ul) {
            ul.innerHTML = explanation.map(function(item) {
                var icon = '🔍';
                if (item.toLowerCase().includes('match')) icon = '✅';
                else if (item.toLowerCase().includes('differ')) icon = '⚠️';
                else if (item.toLowerCase().includes('missing')) icon = '❓';
                else if (item.toLowerCase().includes('conclusion')) icon = '📋';
                return '<li class="flex items-start gap-2"><span>' + icon + '</span><span>' +
                    escHtml(item) + '</span></li>';
            }).join('');
        }
    }

    // ══════════════════════════════════════════════
    // Score Composition (doughnut chart)
    // ══════════════════════════════════════════════
    function renderScoreComposition() {
        const comp = data.score_composition;
        if (!comp) { hide('card-score-composition'); return; }

        show('card-score-composition');

        const canvas = document.getElementById('chart-score-composition');
        if (!canvas || typeof Chart === 'undefined') return;

        // Destroy previous
        var existing = Chart.getChart(canvas);
        if (existing) existing.destroy();

        new Chart(canvas, {
            type: 'doughnut',
            data: {
                labels: ['Problem Solving', 'Contest', 'Consistency', 'Risk Penalty'],
                datasets: [{
                    data: [
                        comp.problem_solving_weight || 0,
                        comp.contest_weight || 0,
                        comp.consistency_weight || 0,
                        comp.risk_penalty || 0,
                    ],
                    backgroundColor: [
                        'rgba(99, 102, 241, 0.7)',
                        'rgba(168, 85, 247, 0.7)',
                        'rgba(34, 197, 94, 0.7)',
                        'rgba(239, 68, 68, 0.5)',
                    ],
                    borderColor: 'rgba(15, 15, 35, 0.8)',
                    borderWidth: 2,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                cutout: '55%',
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            color: '#94a3b8',
                            font: { size: 10 },
                            padding: 12,
                            usePointStyle: true,
                            pointStyleWidth: 8,
                        },
                    },
                    tooltip: {
                        backgroundColor: 'rgba(10, 10, 26, 0.9)',
                        titleColor: '#f1f5f9',
                        bodyColor: '#94a3b8',
                        borderColor: 'rgba(255,255,255,0.1)',
                        borderWidth: 1,
                        cornerRadius: 8,
                        callbacks: {
                            label: function(ctx) {
                                return ctx.label + ': ' + ctx.parsed.toFixed(1) + '%';
                            },
                        },
                    },
                },
            },
        });
    }

    // ══════════════════════════════════════════════
    // Comparison Matrix (for comparison mode)
    // ══════════════════════════════════════════════
    function renderComparisonMatrix() {
        const tbody = document.getElementById('matrix-body');
        if (!tbody) return;

        const lcSb = data.lc_score_breakdown || {};
        const hrSb = data.hr_score_breakdown || {};
        const lcRi = data.lc_risk_analysis || {};
        const hrRi = data.hr_risk_analysis || {};
        const lcCl = data.lc_classification || {};
        const hrCl = data.hr_classification || {};
        const lcM = data.leetcode_metrics || {};
        const hrM = data.hackerrank_metrics || {};

        // Column headers
        var colA = document.getElementById('matrix-col-a');
        var colB = document.getElementById('matrix-col-b');
        if (colA) colA.textContent = identity.primary_name || 'LeetCode';
        if (colB) colB.textContent = identity.secondary_name || 'HackerRank';

        var rows = [
            ['Overall Score', (lcSb.overall_score || 0).toFixed(1), (hrSb.overall_score || 0).toFixed(1)],
            ['Problem Score', (lcSb.problem_score || 0).toFixed(1), (hrSb.problem_score || 0).toFixed(1)],
            ['Competitive Score', (lcSb.competitive_score || 0).toFixed(1), (hrSb.competitive_score || 0).toFixed(1)],
            ['Skill Score', (lcSb.skill_score || 0).toFixed(1), (hrSb.skill_score || 0).toFixed(1)],
            ['Risk Level', (lcRi.severity_level || 'N/A').toUpperCase(), (hrRi.severity_level || 'N/A').toUpperCase()],
            ['Category', lcCl.category || 'N/A', hrCl.category || 'N/A'],
            ['Domain', lcCl.dominant_domain || 'N/A', hrCl.dominant_domain || 'N/A'],
            ['Total Solved', lcM.total_solved || '—', hrM.total_challenges_solved || '—'],
            ['Hard Solved', lcM.hard_solved || '—', '—'],
            ['Badges', '—', hrM.badges_count || '—'],
        ];

        tbody.innerHTML = rows.map(function(r) {
            var aVal = parseFloat(r[1]);
            var bVal = parseFloat(r[2]);
            var aClass = '', bClass = '';
            if (!isNaN(aVal) && !isNaN(bVal)) {
                if (aVal > bVal) { aClass = 'text-emerald-400 font-bold'; bClass = 'text-slate-400'; }
                else if (bVal > aVal) { bClass = 'text-emerald-400 font-bold'; aClass = 'text-slate-400'; }
            }
            return '<tr><td class="py-2 px-3 text-slate-300">' + escHtml(r[0]) +
                '</td><td class="py-2 px-3 text-center ' + aClass + '">' + escHtml(String(r[1])) +
                '</td><td class="py-2 px-3 text-center ' + bClass + '">' + escHtml(String(r[2])) +
                '</td></tr>';
        }).join('');
    }

    // ══════════════════════════════════════════════
    // PDF Export
    // ══════════════════════════════════════════════
    function setupPDFExport() {
        const btn = document.getElementById('btn-export-pdf');
        if (!btn) return;

        btn.classList.remove('hidden');
        btn.addEventListener('click', async function() {
            btn.disabled = true;
            btn.textContent = 'Generating…';

            try {
                const rec = data.recommendation || {};
                const comp = data.score_composition || {};
                const ranking = data._bulk_ranking || {};

                const payload = {
                    candidate_name: (data.profile_overview || {}).candidate_display_name || 'Unknown',
                    overall_score: scores.overall_score || 0,
                    risk_level: (data.risk_analysis || {}).severity_level || 'low',
                    identity_status: identity.identity_status || 'single',
                    badge: ranking.badge || '',
                    recommendation: rec.hire_recommendation || 'Consider',
                    recommendation_summary: rec.summary || '',
                    score_composition: comp,
                };

                const apiBase = window.__DEVSCOPE_API || '';
                const resp = await fetch(apiBase + '/export-candidate-pdf', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload),
                });

                if (!resp.ok) throw new Error('Export failed');

                const blob = await resp.blob();
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = 'devscope_report.pdf';
                a.click();
                URL.revokeObjectURL(url);
            } catch (e) {
                console.error('PDF export error:', e);
                alert('PDF export failed. Is the backend running?');
            } finally {
                btn.disabled = false;
                btn.innerHTML = '<svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75V16.5M16.5 12 12 16.5m0 0L7.5 12m4.5 4.5V3" /></svg> Export PDF Report';
            }
        });
    }

    // ══════════════════════════════════════════════
    // Comparison Mode Renderer
    // ══════════════════════════════════════════════
    function renderComparisonMode() {
        hide('merged-view');
        show('comparison-view');
        show('identity-banner');

        // Header
        const lcName = val(identity.primary_name, 'LeetCode User');
        const hrName = val(identity.secondary_name, 'HackerRank User');
        setText('dashboard-title', `${lcName} vs ${hrName}`);
        setText('dashboard-subtitle', 'Side-by-side comparison — different identities detected');

        // Identity banner
        setText('identity-confidence', `${val(identity.confidence_score, 0)}% match`);
        setText('identity-detail',
            `"${lcName}" (LeetCode) and "${hrName}" (HackerRank) appear to be different people.`
        );

        // Column names
        setText('cmp-lc-name', `${lcName} — LeetCode`);
        setText('cmp-hr-name', `${hrName} — HackerRank`);

        // ── LeetCode column ──────────────────────
        const lcScores = data.lc_score_breakdown || scores;
        const lcCls = data.lc_classification || cls;
        const lcRisk = data.lc_risk_analysis || risk;
        const lcSum = data.lc_executive_summary || summary;

        // LC Score ring
        const lcOverall = val(lcScores.overall_score, 0);
        setText('cmp-lc-score', Math.round(lcOverall));
        setText('cmp-lc-label', scoreLabel(lcOverall));
        animateRing('cmp-lc-ring', lcOverall, scoreColor(lcOverall));

        // LC Metrics
        if (lc) {
            setText('cmp-lc-total', val(lc.total_solved, 0));
            setText('cmp-lc-easy', val(lc.easy_solved, 0));
            setText('cmp-lc-medium', val(lc.medium_solved, 0));
            setText('cmp-lc-hard', val(lc.hard_solved, 0));
            const accRate = lc.acceptance_rate;
            setText('cmp-lc-accept', typeof accRate === 'number' ? accRate.toFixed(1) + '%' : '—');
            setText('cmp-lc-rank', lc.ranking ? '#' + Number(lc.ranking).toLocaleString() : 'N/A');
        }

        // LC Classification
        setText('cmp-lc-category', val(lcCls.category, 'Unknown'));
        setText('cmp-lc-domain', val(lcCls.dominant_domain, 'Unknown'));
        setText('cmp-lc-lang', val(lcCls.language_specialization, 'Not Detected'));

        // LC Risk
        renderRisk('cmp-lc-severity', 'cmp-lc-risks', lcRisk);

        // LC Summary
        const lcSumEl = document.getElementById('cmp-lc-summary');
        if (lcSumEl) {
            lcSumEl.textContent = val(lcSum.summary_text, 'Summary not available.');
        }

        // ── HackerRank column ────────────────────
        const hrScores = data.hr_score_breakdown || {};
        const hrCls = data.hr_classification || {};
        const hrRisk = data.hr_risk_analysis || {};
        const hrSum = data.hr_executive_summary || {};

        // HR Score ring
        const hrOverall = val(hrScores.overall_score, 0);
        setText('cmp-hr-score', Math.round(hrOverall));
        setText('cmp-hr-label', scoreLabel(hrOverall));
        animateRing('cmp-hr-ring', hrOverall, '#10b981');

        // HR Metrics
        if (hr) {
            setText('cmp-hr-badges', val(hr.badges_count, 0));
            const certsVal = hr.certificates_count;
            setText('cmp-hr-certs', certsVal > 0 ? certsVal : 'None yet');
            setText('cmp-hr-followers', val(hr.followers_count, 0));

            const skillsContainer = document.getElementById('cmp-hr-skills');
            if (skillsContainer && hr.skills && hr.skills.length > 0) {
                skillsContainer.innerHTML = hr.skills
                    .map(s => `<span class="tag-pill text-[11px] px-2 py-0.5 rounded-full">${escHtml(s)}</span>`)
                    .join('');
            } else if (skillsContainer) {
                skillsContainer.innerHTML = '<span class="tag-pill text-[11px] px-2 py-0.5 rounded-full opacity-50">No skills listed</span>';
            }
        }

        // HR Classification
        setText('cmp-hr-category', val(hrCls.category, 'Unknown'));
        setText('cmp-hr-domain', val(hrCls.dominant_domain, 'Unknown'));
        setText('cmp-hr-lang', val(hrCls.language_specialization, 'Not Detected'));

        // HR Risk
        renderRisk('cmp-hr-severity', 'cmp-hr-risks', hrRisk);

        // HR Summary
        const hrSumEl = document.getElementById('cmp-hr-summary');
        if (hrSumEl) {
            hrSumEl.textContent = val(hrSum.summary_text, 'Summary not available.');
        }
    }

    // ══════════════════════════════════════════════
    // Shared utility functions
    // ══════════════════════════════════════════════

    function setText(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    }

    function show(id) {
        const el = document.getElementById(id);
        if (el) el.classList.remove('hidden');
    }

    function hide(id) {
        const el = document.getElementById(id);
        if (el) el.classList.add('hidden');
    }

    function animateRing(ringId, score, color) {
        const ring = document.getElementById(ringId);
        if (ring) {
            const deg = (score / 100) * 360;
            ring.style.background = `conic-gradient(${color} ${deg}deg, rgba(255,255,255,0.06) ${deg}deg)`;
        }
    }

    function setBar(labelId, barId, ratio) {
        const pctValue = ratio != null ? (ratio * 100).toFixed(1) : '0.0';
        setText(labelId, pctValue + '%');
        const bar = document.getElementById(barId);
        if (bar) {
            requestAnimationFrame(() => { bar.style.width = pctValue + '%'; });
        }
    }

    function setScoreBar(labelId, barId, score) {
        const s = score != null ? Math.round(score) : 0;
        setText(labelId, s);
        const bar = document.getElementById(barId);
        if (bar) {
            requestAnimationFrame(() => { bar.style.width = s + '%'; });
        }
    }

    function renderRisk(severityId, flagsId, riskData) {
        const severityEl = document.getElementById(severityId);
        const severity = (riskData.severity_level || 'low').toLowerCase();
        if (severityEl) {
            severityEl.textContent = severity.charAt(0).toUpperCase() + severity.slice(1);
            severityEl.className = severityEl.className
                .replace(/badge-\w+/g, '')
                .trim() + ' badge-' + severity;
        }
        const flagsList = document.getElementById(flagsId);
        if (flagsList) {
            const flags = riskData.risk_flags || [];
            if (flags.length === 0) {
                flagsList.innerHTML = '<li class="text-sm text-emerald-400/80">✓ No risks detected</li>';
            } else {
                flagsList.innerHTML = flags.map(f =>
                    `<li class="text-sm text-slate-300 flex items-start gap-2">
                        <span class="text-amber-400 mt-0.5">⚠</span>
                        <span>${escHtml(f)}</span>
                    </li>`
                ).join('');
            }
        }
    }

    function scoreLabel(score) {
        if (score >= 80) return 'Exceptional';
        if (score >= 60) return 'Strong';
        if (score >= 40) return 'Moderate';
        if (score >= 20) return 'Emerging';
        return 'Early Stage';
    }

    function scoreColor(score) {
        if (score >= 80) return '#22c55e';
        if (score >= 60) return '#6366f1';
        if (score >= 40) return '#f59e0b';
        if (score >= 20) return '#f97316';
        return '#ef4444';
    }

    function formatTimestamp(iso) {
        if (!iso) return '';
        try {
            return new Date(iso).toLocaleString();
        } catch {
            return iso;
        }
    }

    function escHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }
})();
