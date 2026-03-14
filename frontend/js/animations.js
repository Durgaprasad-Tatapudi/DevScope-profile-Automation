/**
 * DevScope — Animations (animations.js)
 * GSAP entrance animations, score count-up, and Vanilla Tilt (desktop only).
 *
 * CDN dependencies (add to dashboard.html if not already present):
 *   - GSAP:         https://cdn.jsdelivr.net/npm/gsap@3.12.5/dist/gsap.min.js
 *   - Vanilla Tilt: https://cdn.jsdelivr.net/npm/vanilla-tilt@1.8.1/dist/vanilla-tilt.min.js
 *
 * This file gracefully degrades if CDNs are unavailable.
 */

(function () {
    'use strict';

    // ── Wait for DOM ─────────────────────────────
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', run);
    } else {
        run();
    }

    function run() {
        animateEntrance();
        countUpScore();
        initTilt();
    }

    // ══════════════════════════════════════════════
    // 1. GSAP Fade-In Entrance Animations
    // ══════════════════════════════════════════════
    function animateEntrance() {
        if (typeof gsap === 'undefined') {
            // Fallback: CSS .fade-in class handles it
            return;
        }

        // Kill the CSS animation so GSAP can take over
        const cards = document.querySelectorAll('.fade-in');
        cards.forEach(el => {
            el.style.animation = 'none';
            el.style.opacity = '0';
            el.style.transform = 'translateY(20px)';
        });

        gsap.to(cards, {
            opacity: 1,
            y: 0,
            duration: 0.6,
            stagger: 0.08,
            ease: 'power3.out',
            delay: 0.15,
        });
    }

    // ══════════════════════════════════════════════
    // 2. Score Count-Up Animation
    // ══════════════════════════════════════════════
    function countUpScore() {
        const el = document.getElementById('score-value');
        if (!el) return;

        const target = parseInt(el.textContent, 10);
        if (isNaN(target) || target <= 0) return;

        el.textContent = '0';
        const duration = 1500; // ms
        const startTime = performance.now();

        function tick(now) {
            const elapsed = now - startTime;
            const progress = Math.min(elapsed / duration, 1);

            // Ease-out cubic
            const eased = 1 - Math.pow(1 - progress, 3);
            el.textContent = Math.round(eased * target);

            if (progress < 1) {
                requestAnimationFrame(tick);
            }
        }

        requestAnimationFrame(tick);
    }

    // ══════════════════════════════════════════════
    // 3. Vanilla Tilt (Desktop Only, screen > 768px)
    // ══════════════════════════════════════════════
    function initTilt() {
        if (typeof VanillaTilt === 'undefined') return;
        if (window.innerWidth <= 768) return; // Mobile/tablet: skip

        const cards = document.querySelectorAll('.glass');
        cards.forEach(card => {
            VanillaTilt.init(card, {
                max: 4,
                speed: 600,
                scale: 1.01,
                glare: true,
                'max-glare': 0.08,
                gyroscope: false,
            });
        });
    }
})();
