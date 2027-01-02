/**
 * About section: each picture sharpens from large pixels into focus the first
 * time it is on screen, one after another, and its word turns red.
 *
 * Nothing depends on this file: words, pictures and text are all visible
 * without it, and it does nothing when motion is off (see theme.js).
 */
(function () {
    'use strict';

    var COLUMNS = [8, 12, 20, 32, 56, 110];
    var STEP_MS = 120;
    var GAP_MS = 350;
    var root = document.documentElement;

    function moving() {
        return root.classList.contains('motion-ready');
    }

    // Draws the same centred crop that object-fit: cover shows.
    function paint(canvas, small, image, columns) {
        var ratio = canvas.height / canvas.width;
        var width = Math.min(image.naturalWidth, image.naturalHeight / ratio);
        var height = width * ratio;
        small.width = columns;
        small.height = Math.max(1, Math.round(columns * ratio));
        small.getContext('2d').drawImage(image,
            (image.naturalWidth - width) / 2, (image.naturalHeight - height) / 2,
            width, height, 0, 0, small.width, small.height);
        var context = canvas.getContext('2d');
        context.imageSmoothingEnabled = false;
        context.drawImage(small, 0, 0, canvas.width, canvas.height);
    }

    function sharpen(frame, delay) {
        var image = frame.querySelector('img');
        var canvas = document.createElement('canvas');
        var small = document.createElement('canvas');
        canvas.className = 'about-pixels';
        canvas.setAttribute('aria-hidden', 'true');

        function finish() {
            canvas.remove();
            frame.classList.remove('is-waiting');
        }

        image.loading = 'eager';
        image.decode().then(function () {
            canvas.width = image.clientWidth;
            canvas.height = image.clientHeight;
            if (!moving() || !canvas.width || !canvas.height) {
                finish();
                return;
            }
            var step = 0;
            paint(canvas, small, image, COLUMNS[0]);
            image.parentNode.appendChild(canvas);
            function next() {
                step += 1;
                if (step === COLUMNS.length || !moving()) {
                    finish();
                    return;
                }
                frame.classList.remove('is-waiting');
                paint(canvas, small, image, COLUMNS[step]);
                window.setTimeout(next, STEP_MS);
            }
            window.setTimeout(next, delay + STEP_MS);
        }).catch(finish);
    }

    function init() {
        var frames = Array.from(document.querySelectorAll('[data-about-frame]'));
        if (!frames.length || !moving() || !('IntersectionObserver' in window)) {
            return;
        }
        var observer = new IntersectionObserver(function (entries) {
            entries.filter(function (entry) {
                return entry.isIntersecting;
            }).forEach(function (entry, index) {
                observer.unobserve(entry.target);
                sharpen(entry.target.closest('[data-about-frame]'), index * GAP_MS);
            });
        }, { threshold: 0.3 });
        frames.forEach(function (frame) {
            frame.classList.add('is-waiting');
            // The picture, not the frame: at high zoom a frame can be too
            // tall for 30% of it ever to be on screen.
            observer.observe(frame.querySelector('.about-picture'));
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
