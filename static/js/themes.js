/* Theme definitions — 15 themes including Catppuccin, Nord, Dracula, etc.
 *
 * Every theme lists the same tokens (see TOKENS) and every value is taken from
 * the official palette of the respective theme. Themes.apply() publishes each
 * colour together with an `-rgb` triplet, so the stylesheets can build
 * translucent variants — rgba(var(--bg-surface-rgb), 0.7) — and dialogs,
 * tiles, toasts and accent tints all follow the active theme.
 */
const Themes = {
    DEFAULT: 'catppuccin-mocha',

    /* Tokens every theme defines; mirrors :root in static/css/base.css. */
    TOKENS: [
        '--bg-base', '--bg-surface', '--bg-overlay',
        '--text-primary', '--text-secondary', '--text-muted',
        '--accent', '--accent-hover', '--border',
        '--success', '--warning', '--error',
    ],

    /* Fills in tokens a hand-written theme leaves out (Catppuccin Mocha). */
    FALLBACKS: {
        '--bg-base': '#1e1e2e',
        '--bg-surface': '#313244',
        '--bg-overlay': '#45475a',
        '--text-primary': '#cdd6f4',
        '--text-secondary': '#a6adc8',
        '--text-muted': '#6c7086',
        '--accent': '#cba6f7',
        '--accent-hover': '#b4befe',
        '--border': '#585b70',
        '--success': '#a6e3a1',
        '--warning': '#f9e2af',
        '--error': '#f38ba8',
    },

    list: {
        'catppuccin-mocha': {
            name: 'Catppuccin Mocha',
            type: 'dark',
            colors: {
                '--bg-base': '#1e1e2e',        // base
                '--bg-surface': '#313244',     // surface0
                '--bg-overlay': '#45475a',     // surface1
                '--text-primary': '#cdd6f4',   // text
                '--text-secondary': '#a6adc8', // subtext0
                '--text-muted': '#6c7086',     // overlay0
                '--accent': '#cba6f7',         // mauve
                '--accent-hover': '#b4befe',   // lavender
                '--border': '#585b70',         // surface2
                '--success': '#a6e3a1',        // green
                '--warning': '#f9e2af',        // yellow
                '--error': '#f38ba8',          // red
            },
            palette: ['#f38ba8', '#fab387', '#f9e2af', '#a6e3a1', '#94e2d5', '#89b4fa', '#b4befe', '#f5c2e7'],
        },
        'catppuccin-macchiato': {
            name: 'Catppuccin Macchiato',
            type: 'dark',
            colors: {
                '--bg-base': '#24273a',
                '--bg-surface': '#363a4f',
                '--bg-overlay': '#494d64',
                '--text-primary': '#cad3f5',
                '--text-secondary': '#a5adcb',
                '--text-muted': '#6e738d',
                '--accent': '#c6a0f6',
                '--accent-hover': '#b7bdf8',
                '--border': '#5b6078',
                '--success': '#a6da95',
                '--warning': '#eed49f',
                '--error': '#ed8796',
            },
        },
        'catppuccin-frappe': {
            name: 'Catppuccin Frappé',
            type: 'dark',
            colors: {
                '--bg-base': '#303446',
                '--bg-surface': '#414559',
                '--bg-overlay': '#51576d',
                '--text-primary': '#c6d0f5',
                '--text-secondary': '#a5adce',
                '--text-muted': '#838ba7',     // overlay1 (overlay0 is too faint for hints)
                '--accent': '#ca9ee6',
                '--accent-hover': '#babbf1',
                '--border': '#626880',
                '--success': '#a6d189',
                '--warning': '#e5c890',
                '--error': '#e78284',
            },
        },
        'catppuccin-latte': {
            name: 'Catppuccin Latte',
            type: 'light',
            colors: {
                '--bg-base': '#eff1f5',
                '--bg-surface': '#e6e9ef',
                '--bg-overlay': '#dce0e8',
                '--text-primary': '#4c4f69',
                '--text-secondary': '#5c5f77',
                '--text-muted': '#7c7f93',     // overlay2 (overlay0 is too faint for hints)
                '--accent': '#8839ef',
                '--accent-hover': '#7287fd',
                '--border': '#ccd0da',
                '--success': '#40a02b',
                '--warning': '#df8e1d',
                '--error': '#d20f39',
            },
        },
        'nord': {
            name: 'Nord',
            type: 'dark',
            colors: {
                '--bg-base': '#2e3440',        // nord0
                '--bg-surface': '#3b4252',     // nord1
                '--bg-overlay': '#434c5e',     // nord2
                '--text-primary': '#eceff4',   // nord6
                '--text-secondary': '#d8dee9', // nord4
                '--text-muted': '#838994',     // nord4 @ 50% over nord0 (nord3 is unreadable as text)
                '--accent': '#88c0d0',         // nord8
                '--accent-hover': '#81a1c1',   // nord9
                '--border': '#4c566a',         // nord3
                '--success': '#a3be8c',        // nord14
                '--warning': '#ebcb8b',        // nord13
                '--error': '#bf616a',          // nord11
            },
        },
        'nord-light': {
            name: 'Nord Light',
            type: 'light',
            colors: {
                '--bg-base': '#eceff4',
                '--bg-surface': '#e5e9f0',
                '--bg-overlay': '#d8dee9',
                '--text-primary': '#2e3440',
                '--text-secondary': '#3b4252',
                '--text-muted': '#4c566a',
                '--accent': '#5e81ac',
                '--accent-hover': '#81a1c1',
                '--border': '#d8dee9',
                '--success': '#a3be8c',
                '--warning': '#ebcb8b',
                '--error': '#bf616a',
            },
        },
        'dracula': {
            name: 'Dracula',
            type: 'dark',
            colors: {
                '--bg-base': '#282a36',        // background
                '--bg-surface': '#44475a',     // current line / selection
                '--bg-overlay': '#6272a4',     // comment
                '--text-primary': '#f8f8f2',   // foreground
                '--text-secondary': '#f8f8f2',
                '--text-muted': '#6272a4',     // comment
                '--accent': '#bd93f9',         // purple
                '--accent-hover': '#ff79c6',   // pink
                '--border': '#44475a',
                '--success': '#50fa7b',        // green
                '--warning': '#f1fa8c',        // yellow
                '--error': '#ff5555',          // red
            },
        },
        'tokyo-night': {
            name: 'Tokyo Night',
            type: 'dark',
            colors: {
                '--bg-base': '#1a1b26',        // night background
                '--bg-surface': '#24283b',     // storm background
                '--bg-overlay': '#414868',     // terminal black
                '--text-primary': '#c0caf5',
                '--text-secondary': '#a9b1d6', // editor foreground
                '--text-muted': '#787c99',     // sidebar foreground (comments are too faint)
                '--accent': '#7aa2f7',         // blue
                '--accent-hover': '#bb9af7',   // purple
                '--border': '#3b4261',
                '--success': '#9ece6a',        // green
                '--warning': '#e0af68',        // yellow
                '--error': '#f7768e',          // red
            },
        },
        'gruvbox-dark': {
            name: 'Gruvbox Dark',
            type: 'dark',
            colors: {
                '--bg-base': '#282828',        // dark0
                '--bg-surface': '#3c3836',     // dark1
                '--bg-overlay': '#504945',     // dark2
                '--text-primary': '#ebdbb2',   // light1
                '--text-secondary': '#d5c4a1', // light2
                '--text-muted': '#7c6f64',     // dark4 (dark3 is too faint for hints)
                '--accent': '#fabd2f',         // bright yellow
                '--accent-hover': '#fe8019',   // bright orange
                '--border': '#504945',
                '--success': '#b8bb26',        // bright green
                '--warning': '#fabd2f',
                '--error': '#fb4934',          // bright red
            },
        },
        'gruvbox-light': {
            name: 'Gruvbox Light',
            type: 'light',
            colors: {
                '--bg-base': '#fbf1c7',        // light0
                '--bg-surface': '#ebdbb2',     // light1
                '--bg-overlay': '#d5c4a1',     // light2
                '--text-primary': '#3c3836',   // dark1
                '--text-secondary': '#504945', // dark2
                '--text-muted': '#928374',     // gray
                '--accent': '#d65d0e',         // neutral orange
                '--accent-hover': '#af3a03',   // faded orange
                '--border': '#d5c4a1',
                '--success': '#79740e',        // faded green
                '--warning': '#b57614',        // faded yellow
                '--error': '#9d0006',          // faded red
            },
        },
        'solarized-dark': {
            name: 'Solarized Dark',
            type: 'dark',
            colors: {
                '--bg-base': '#002b36',        // base03
                '--bg-surface': '#073642',     // base02
                '--bg-overlay': '#586e75',     // base01
                '--text-primary': '#fdf6e3',   // base3
                '--text-secondary': '#eee8d5', // base2
                '--text-muted': '#657b83',     // base00
                '--accent': '#268bd2',         // blue
                '--accent-hover': '#2aa198',   // cyan
                '--border': '#073642',
                '--success': '#859900',        // green
                '--warning': '#b58900',        // yellow
                '--error': '#dc322f',          // red
            },
        },
        'one-dark': {
            name: 'One Dark',
            type: 'dark',
            colors: {
                '--bg-base': '#282c34',        // syntax background
                '--bg-surface': '#2c313c',
                '--bg-overlay': '#3e4452',
                '--text-primary': '#abb2bf',   // mono-1
                '--text-secondary': '#828997', // mono-2
                '--text-muted': '#828997',     // mono-2 (mono-3 is too faint for hints)
                '--accent': '#61afef',         // hue-2 blue
                '--accent-hover': '#c678dd',   // hue-3 purple
                '--border': '#3e4452',
                '--success': '#98c379',        // hue-4 green
                '--warning': '#e5c07b',        // hue-6-2 yellow
                '--error': '#e06c75',          // hue-5 red
            },
        },
        'rose-pine': {
            name: 'Rosé Pine',
            type: 'dark',
            colors: {
                '--bg-base': '#191724',        // base
                '--bg-surface': '#1f1d2e',     // surface
                '--bg-overlay': '#26233a',     // overlay
                '--text-primary': '#e0def4',   // text
                '--text-secondary': '#908caa', // subtle
                '--text-muted': '#6e6a86',     // muted
                '--accent': '#c4a7e7',         // iris
                '--accent-hover': '#ebbcba',   // rose
                '--border': '#26233a',
                '--success': '#9ccfd8',        // foam
                '--warning': '#f6c177',        // gold
                '--error': '#eb6f92',          // love
            },
        },
        'ayu-dark': {
            name: 'Ayu Dark',
            type: 'dark',
            colors: {
                '--bg-base': '#0d1017',
                '--bg-surface': '#131721',
                '--bg-overlay': '#1c212b',
                '--text-primary': '#bfbdb6',
                '--text-secondary': '#9b9689',
                '--text-muted': '#565b66',
                '--accent': '#e6b450',
                '--accent-hover': '#ffb454',
                '--border': '#1c212b',
                '--success': '#7fd962',
                '--warning': '#e6b450',
                '--error': '#d95757',
            },
        },
        'midnight': {
            name: 'Midnight',
            type: 'dark',
            colors: {
                '--bg-base': '#0f0f1a',
                '--bg-surface': '#1a1a2e',
                '--bg-overlay': '#25253d',
                '--text-primary': '#e0e0f0',
                '--text-secondary': '#a0a0c0',
                '--text-muted': '#6a6a8c',
                '--accent': '#7c3aed',
                '--accent-hover': '#a855f7',
                '--border': '#25253d',
                '--success': '#34d399',
                '--warning': '#fbbf24',
                '--error': '#f43f5e',
            },
        },
    },

    /* ─── Runtime state ─────────────────────────────────────────────────── */

    currentId: 'catppuccin-mocha',
    type: 'dark',
    colors: null,   // tokens of the active theme (fallbacks already merged in)
    accent: '#cba6f7',

    /* ─── Applying ──────────────────────────────────────────────────────── */

    /**
     * Publish a theme on <html>.
     * @param {string} themeName  id from `list`
     * @param {string} [accent]   custom accent (`#rrggbb`); anything else —
     *                            including '' — means "use the theme's own"
     */
    apply(themeName, accent) {
        const id = Object.prototype.hasOwnProperty.call(this.list, themeName) ? themeName : this.DEFAULT;
        const theme = this.list[id];
        const root = document.documentElement;
        const colors = { ...this.FALLBACKS, ...theme.colors };

        this.currentId = id;
        this.type = theme.type === 'light' ? 'light' : 'dark';
        this.colors = colors;

        // Palette tokens + the triplets translucent variants are built from
        for (const token of this.TOKENS) {
            root.style.setProperty(token, colors[token]);
            root.style.setProperty(`${token}-rgb`, rgbTriplet(colors[token]));
        }
        // The stylesheets call the error colour `--danger`
        root.style.setProperty('--danger', colors['--error']);
        root.style.setProperty('--danger-rgb', rgbTriplet(colors['--error']));

        // Hooks for CSS: [data-theme-type] lets light themes soften shadows
        root.setAttribute('data-theme', id);
        root.setAttribute('data-theme-type', theme.type === 'light' ? 'light' : 'dark');

        // The <select> chevron is an SVG data URI: its stroke can't be a var()
        root.style.setProperty('--select-arrow', chevronUrl(colors['--text-secondary']));

        this.setAccent(accent);
        return id;
    },

    /**
     * Publish the accent colour (and everything derived from it) without
     * touching the rest of the theme.
     */
    setAccent(color) {
        const root = document.documentElement;
        const colors = this.colors || this.FALLBACKS;
        const custom = normalizeHex(color);
        const accent = custom || colors['--accent'];

        this.accent = accent;

        root.style.setProperty('--accent', accent);
        root.style.setProperty('--accent-rgb', rgbTriplet(accent));
        // Text sitting on an accent fill: the theme's own dark/light text when
        // it is readable, otherwise near-black / white
        root.style.setProperty('--on-accent', readableTextColor(accent, [colors['--bg-base'], colors['--text-primary']]));
        // A custom accent has no palette hover colour: derive one in its family
        // (lighter on dark themes, darker on light ones)
        root.style.setProperty('--accent-hover', custom
            ? mixColors(accent, this.type === 'light' ? '#000000' : '#ffffff', 0.18)
            : colors['--accent-hover']);
    },

    getThemeList() {
        return Object.entries(this.list).map(([id, t]) => ({
            id,
            name: t.name,
            type: t.type,
            colors: t.colors,
            palette: t.palette || [],
        }));
    },
};

/** Themed chevron for .setting-select (see controls.css). */
function chevronUrl(hex) {
    const stroke = encodeURIComponent(normalizeHex(hex) || '#a6adc8');
    return `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 24 24' fill='none' stroke='${stroke}' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E")`;
}
