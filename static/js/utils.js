/* Shared helpers — loaded before every other module. */

/**
 * Escape a value for safe interpolation into an HTML template string.
 * Every piece of user-controlled data (shortcut titles, notes, countdowns,
 * search history, file names…) must go through this before hitting innerHTML.
 */
function esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, (c) => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;',
    }[c]));
}

/** Only hex colours reach a style attribute; anything else falls back. */
function safeColor(value, fallback = 'var(--accent)') {
    const text = String(value || '').trim();
    return /^#[0-9a-fA-F]{3,8}$/.test(text) ? text : fallback;
}

/* ─── Colour maths (shared by themes.js and the dynamic colour pass) ─────── */

/** Parse `#rgb` / `#rrggbb` (or `rgb(r, g, b)`) into [r, g, b]; null for anything else. */
function hexToRgb(value) {
    const text = String(value || '').trim();
    const match = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(text);
    if (match) {
        let hex = match[1];
        if (hex.length === 3) hex = hex.replace(/./g, '$&$&');
        return [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16));
    }
    // Hand-written themes sometimes use rgb(); accept the plain form too
    const rgb = /^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*[\d.]+\s*)?\)$/i.exec(text);
    return rgb ? rgb.slice(1, 4).map((c) => Math.min(parseInt(c, 10), 255)) : null;
}

/** Normalise a user-supplied colour to lowercase `#rrggbb`, or null. */
function normalizeHex(value) {
    const rgb = hexToRgb(value);
    if (!rgb) return null;
    return `#${rgb.map((c) => c.toString(16).padStart(2, '0')).join('')}`;
}

/** `"r, g, b"` — the form CSS wants inside `rgba(var(--token-rgb), a)`. */
function rgbTriplet(value) {
    return (hexToRgb(value) || [0, 0, 0]).join(', ');
}

/** WCAG relative luminance: 0 for black, 1 for white. */
function luminance(value) {
    const rgb = hexToRgb(value) || [0, 0, 0];
    const [r, g, b] = rgb.map((c) => {
        const s = c / 255;
        return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio between two hex colours (1 … 21). */
function contrastRatio(a, b) {
    const la = luminance(a);
    const lb = luminance(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/** Blend two hex colours: `amount` is how much of `b` ends up in the result. */
function mixColors(a, b, amount) {
    const from = hexToRgb(a);
    const to = hexToRgb(b);
    if (!from || !to) return normalizeHex(a) || '#000000';
    const k = Math.min(Math.max(amount, 0), 1);
    return `#${from.map((c, i) => Math.round(c + (to[i] - c) * k).toString(16).padStart(2, '0')).join('')}`;
}

/**
 * Text colour that stays readable on top of `bg`.
 * `preferred` (e.g. the theme's own dark/light text) wins as long as it
 * reaches `min` contrast; otherwise plain near-black / white is used.
 */
function readableTextColor(bg, preferred = [], min = 4.5) {
    const best = (list) => list.reduce((a, b) => (contrastRatio(bg, b) > contrastRatio(bg, a) ? b : a));
    const palette = preferred.filter((c) => hexToRgb(c));
    if (palette.length && contrastRatio(bg, best(palette)) >= min) return best(palette);
    return best([...palette, '#11111b', '#ffffff']);
}

/**
 * Nudge a colour towards black/white until it is readable on `bg`.
 * Used for wallpaper-derived accents, which are often nearly black.
 */
function readableOn(bg, color, min = 3) {
    const start = normalizeHex(color);
    if (!start || contrastRatio(start, bg) >= min) return start;
    const target = luminance(bg) > 0.5 ? '#000000' : '#ffffff';
    for (let step = 0.1; step <= 1.0001; step += 0.1) {
        const mixed = mixColors(start, target, step);
        if (contrastRatio(mixed, bg) >= min) return mixed;
    }
    return target;
}

/** Escape for use inside a CSS url("…") / attribute value. */
function safeUrl(value) {
    const text = String(value || '').trim();
    // Relative path inside /static only
    if (!text || /^[a-zA-Z][\w+.-]*:/.test(text) || text.includes('..')) return '';
    return text.replace(/["'()\\<>\s]/g, '');
}

/**
 * Apply colours declared as data-bg="…" attributes.
 *
 * Strict CSP forbids style="…" in generated markup, so colours travel as data
 * attributes and are applied through CSSOM (which CSP does not block).
 * Call this after every innerHTML assignment that rendered such elements.
 */
function applyDynamicColors(root) {
    const scope = root || document;
    scope.querySelectorAll('[data-bg]').forEach((el) => {
        el.style.backgroundColor = safeColor(el.dataset.bg, 'var(--accent)');
    });
    scope.querySelectorAll('[data-fg]').forEach((el) => {
        // Foreground for a data-bg fill, e.g. the letter on a shortcut tile
        el.style.color = safeColor(el.dataset.fg, 'var(--on-accent)');
    });
    scope.querySelectorAll('[data-bg-var]').forEach((el) => {
        // data-bg-var="--accent" → value lives in a CSS custom property
        const name = el.dataset.bgVar;
        if (/^--[\w-]+$/.test(name || '')) {
            el.style.backgroundColor = `var(${name})`;
        }
    });
}

/** Tiny stable hash — used to cache-bust generated stylesheets. */
function hashString(value) {
    let hash = 5381;
    const text = String(value ?? '');
    for (let i = 0; i < text.length; i++) {
        hash = ((hash << 5) + hash + text.charCodeAt(i)) | 0;
    }
    return (hash >>> 0).toString(36);
}

const Utils = {
    esc, safeColor, safeUrl, applyDynamicColors, hashString,
    hexToRgb, normalizeHex, rgbTriplet, luminance, contrastRatio, mixColors,
    readableTextColor, readableOn,
};
