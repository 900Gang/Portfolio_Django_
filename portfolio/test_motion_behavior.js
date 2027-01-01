const assert = require('node:assert/strict');

const motionPath = require.resolve('../static/js/motion.js');
const PAGE_GLOBALS = ['window', 'document', 'IntersectionObserver', 'getComputedStyle'];
const originalGlobals = Object.fromEntries(PAGE_GLOBALS.map(name => [name, global[name]]));

// motion.js is a browser script: it reads window, document and friends as
// globals, both when it loads and later inside its event callbacks. Each
// page() therefore installs its fake browser objects as Node globals and
// keeps them in place until the next page() replaces them, so callbacks
// fired by the assertions below still see the page they belong to.
// Loading the file with require() (not vm or eval) keeps the test free of
// dynamic code execution.
function loadMotion(pageGlobals) {
    Object.assign(global, pageGlobals);
    delete require.cache[motionPath];
    require(motionPath);
    delete require.cache[motionPath];
}

function restoreGlobals() {
    PAGE_GLOBALS.forEach(name => {
        if (originalGlobals[name] === undefined) delete global[name];
        else global[name] = originalGlobals[name];
    });
}

function page(readyState = 'complete', intro = false) {
    const classes = new Set(intro ? ['motion-ready', 'intro-playing'] : ['motion-ready']);
    const listeners = {};
    function listen(key, callback) {
        if (!listeners[key]) listeners[key] = [];
        listeners[key].push(callback);
    }
    const frames = new Map();
    const timers = new Map();
    const observers = [];
    let nextId = 0;
    const preference = {
        matches: false,
        addEventListener(name, callback) { listen('motion:' + name, callback); },
        removeEventListener() { /* the test never removes this listener */ },
    };
    const score = { textContent: '0.99', getAttribute: () => '0.99' };
    const stat = { textContent: '04', getAttribute: () => '4' };
    const word = { style: {} };
    const photo = { style: {} };
    const hero = {};
    const scene = {
        querySelectorAll: () => [{ decode: () => new Promise(() => { /* never loads */ }) }],
        addEventListener(name, callback) { listen('scene:' + name, callback); },
        removeEventListener(name, callback) {
            listeners['scene:' + name] = (listeners['scene:' + name] || []).filter(item => item !== callback);
        },
    };
    const document = {
        readyState,
        documentElement: { classList: {
            contains: name => classes.has(name),
            add: name => classes.add(name),
            remove: (...names) => names.forEach(name => classes.delete(name)),
        } },
        querySelector(selector) {
            return {
                '.hero-detect-score': score, '.hero': hero,
                '.hero-word-wrap': word, '.hero-parallax': photo,
                '.intro': intro ? scene : null,
            }[selector] || null;
        },
        querySelectorAll(selector) { return selector === '[data-count]' ? [stat] : []; },
        addEventListener(name, callback) { listen('document:' + name, callback); },
        removeEventListener() { /* the test never removes document listeners */ },
    };
    class IntersectionObserver {
        constructor(callback) { this.callback = callback; this.disconnected = false; observers.push(this); }
        observe() { /* the test calls this.callback directly */ }
        unobserve() { /* nothing to stop: the test drives callbacks itself */ }
        disconnect() { this.disconnected = true; }
    }
    const window = {
        matchMedia: () => preference, innerWidth: 1200, scrollY: 100,
        IntersectionObserver,
        requestAnimationFrame(callback) { const id = ++nextId; frames.set(id, callback); return id; },
        cancelAnimationFrame(id) { frames.delete(id); },
        setTimeout(callback, delay) { const id = ++nextId; timers.set(id, { callback, delay }); return id; },
        clearTimeout(id) { timers.delete(id); },
        addEventListener(name, callback) { listen(name, callback); },
        removeEventListener(name, callback) {
            listeners[name] = (listeners[name] || []).filter(item => item !== callback);
        },
    };
    loadMotion({
        window, document, IntersectionObserver,
        getComputedStyle: () => ({ getPropertyValue: () => '' }),
    });
    return {
        classes, scene, preference, score, stat, word, photo, frames, timers, observers, listeners,
        dispatch(name) { (listeners[name] || []).slice().forEach(callback => callback()); },
        reduce() { preference.matches = true; this.dispatch('motion:change'); },
    };
}

const running = page();
assert.equal(running.score.textContent, '0.00');
assert.equal(running.stat.textContent, '00');
running.observers[0].callback([{ isIntersecting: true, target: running.stat }]);
running.dispatch('scroll');
const queued = [...running.frames.values()];
running.frames.clear();
queued.forEach(callback => callback(0));
assert.notEqual(running.word.style.transform, '');
running.reduce();
assert.equal(running.classes.has('motion-ready'), false);
assert.equal(running.score.textContent, '0.99');
assert.equal(running.stat.textContent, '04');
assert.equal(running.word.style.transform, '');
assert.equal(running.photo.style.transform, '');
assert.equal(running.frames.size, 0);
assert.equal(running.timers.size, 0);
assert.ok(running.observers.every(observer => observer.disconnected));
queued.forEach(callback => callback(1000));
running.observers[0].callback([{ isIntersecting: true, target: running.stat }]);
running.dispatch('scroll');
assert.equal(running.stat.textContent, '04');
assert.equal(running.frames.size, 0);

const beforeReady = page('loading');
beforeReady.reduce();
beforeReady.dispatch('document:DOMContentLoaded');
assert.equal(beforeReady.classes.has('motion-ready'), false);
assert.equal(beforeReady.score.textContent, '0.99');
assert.equal(beforeReady.stat.textContent, '04');
assert.equal(beforeReady.observers.length, 0);

// The intro holds the hero's counters back, starts even if a picture never
// loads, and ends with its own animation but not with a beat inside it.
const played = page('complete', true);
assert.equal(played.score.textContent, '0.99');
const [hold] = [...played.timers.values()];
hold.callback();
assert.ok(played.classes.has('intro-ready'));
played.listeners['scene:animationend'].forEach(callback => callback({ target: {} }));
assert.ok(played.classes.has('intro-playing'));
played.listeners['scene:animationend'].slice().forEach(callback => callback({ target: played.scene }));
assert.equal(played.classes.has('intro-playing'), false);
assert.equal(played.score.textContent, '0.00');

// Any interaction skips it, even before it has started.
['pointerdown', 'keydown', 'wheel', 'touchmove', 'scroll'].forEach(name => {
    const skipped = page('complete', true);
    skipped.dispatch(name);
    assert.equal(skipped.classes.has('intro-playing'), false);
    assert.equal(skipped.classes.has('motion-ready'), true);
    assert.equal(skipped.score.textContent, '0.00');
});

restoreGlobals();
