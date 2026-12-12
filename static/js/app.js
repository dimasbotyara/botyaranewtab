/* Main Application Controller */
const App = {
    settings: {},
    saveTimers: {},

    async init() {
        // 1. Load initial settings
        try {
            const resp = await fetch('/api/settings');
            this.settings = await resp.json();
            const vResp = await fetch('/api/settings/version');
            this.lastSyncAt = (await vResp.json()).version || 0;
        } catch (e) {
            console.error('Failed to load settings from server, using fallback', e);
            this.settings = {};
            this.lastSyncAt = 0;
        }

        // 2. Init UI Modules
        await I18n.init();
        Toast.init();
        Confetti.init();
        Background.init();
        Search.init();
        Shortcuts.init();
        Widgets.init();
        Settings.init();
        Hotkeys.init();

        // 3. Apply appearance & layouts
        this.applySettings(this.settings);

        // 4. First run onboarding flow
        if (this.settings.first_run) {
            this.showFirstRunModal();
        }

        // 5. Cross-tab sync: poll the settings version instead of holding
        //    a server thread per tab (SSE starved the WSGI thread pool)
        this.initSync();

        // 6. Service worker registration
        if ('serviceWorker' in navigator && this.settings.pwa_enabled !== false) {
            navigator.serviceWorker.register('/sw.js').catch(err => {
                console.log('SW registration skipped:', err);
            });
        }

        // 7. Dynamic title updates
        Widgets.updateGreeting();
    },

    /** Theme actually shown: auto theme (light by day, dark by night) or the pick. */
    resolveTheme(s) {
        if (s.auto_theme) {
            const hour = new Date().getHours();
            const isDay = hour >= 7 && hour < 19;
            return isDay ? (s.auto_theme_light || 'catppuccin-latte') : (s.auto_theme_dark || 'catppuccin-mocha');
        }
        return s.theme || Themes.DEFAULT;
    },

    /**
     * Accent actually shown. An empty `accent_color` means "whatever the theme
     * uses"; a wallpaper-derived accent wins while it is switched on.
     */
    resolveAccent(s) {
        if (s.bg_adaptive_color && s.bg_source === 'image') return Background.adaptiveAccent;
        return s.accent_color;
    },

    applySettings(s) {
        const root = document.documentElement;

        // The wallpaper accent is cached by Background: forget it as soon as it
        // no longer applies, otherwise it would stick around as a stale override
        if (!(s.bg_adaptive_color && s.bg_source === 'image')) Background.adaptiveAccent = null;

        // Theme & accent (both go through Themes so every derived token —
        // -rgb triplets, --on-accent, --select-arrow — stays in sync)
        Themes.apply(this.resolveTheme(s), this.resolveAccent(s));

        // Font Family
        if (s.font_family) {
            let fontStack = `'${s.font_family}', 'SymbolsNerdFont', system-ui, sans-serif`;
            if (s.font_family === 'System') fontStack = `system-ui, -apple-system, BlinkMacSystemFont, sans-serif, 'SymbolsNerdFont'`;
            if (s.font_family === 'Monospace') fontStack = `'Courier New', monospace, 'SymbolsNerdFont'`;
            root.style.setProperty('--font-main', fontStack);
        }

        // Font Sizes
        if (s.font_size_global) root.style.setProperty('--font-size-global', `${s.font_size_global}px`);
        if (s.font_size_clock) root.style.setProperty('--font-size-clock', `${s.font_size_clock}px`);
        if (s.font_size_greeting) root.style.setProperty('--font-size-greeting', `${s.font_size_greeting}px`);
        if (s.font_size_shortcuts) root.style.setProperty('--font-size-shortcuts', `${s.font_size_shortcuts}px`);

        // Corner Radius, Opacity, Blur
        if (s.border_radius !== undefined) root.style.setProperty('--radius', `${s.border_radius}px`);
        if (s.element_opacity !== undefined) root.style.setProperty('--element-opacity', s.element_opacity);
        if (s.backdrop_blur !== undefined) root.style.setProperty('--backdrop-blur', `${s.backdrop_blur}px`);

        // Layout (center / left / right)
        const main = document.getElementById('main-content');
        if (main) {
            main.className = `main-content layout-${s.layout || 'center'}`;
            if (s.compact_mode) main.classList.add('compact-mode');
            if (s.animation_type) main.classList.add(`anim-${s.animation_type}`);
        }

        // Background
        Background.apply(s);

        // Widgets
        Widgets.update(s);

        // Shortcuts
        Shortcuts.render();

        // Settings Button appearance & position
        this.updateSettingsButton(s);

        // Custom CSS arrives as a stylesheet (CSP: no inline <style>).
        // Only touch the href when the content really changed, otherwise the
        // browser would re-parse the sheet on every sync tick.
        // Re-point the stylesheet only when the CSS really changed, otherwise
        // the browser re-parses it on every settings write. dataset.* is a
        // property write (not an attribute), so there is no CSP concern.
        const customLink = document.getElementById('custom-css-link');
        if (customLink) {
            const href = `/api/custom.css?v=${hashString(s.custom_css || '')}`;
            if (customLink.dataset.version !== href) {
                customLink.dataset.version = href;
                customLink.setAttribute('href', href);
            }
        }

        // Focus & Zen modes
        if (s.focus_mode) document.body.classList.add('mode-focus');
        else document.body.classList.remove('mode-focus');

        if (s.zen_mode) document.body.classList.add('mode-zen');
        else document.body.classList.remove('mode-zen');

        // Apply translations
        I18n.applyAll();
    },

    updateSetting(key, value, sync = true) {
        this.settings[key] = value;
        this.applySettings(this.settings);

        if (sync) {
            clearTimeout(this.saveTimers[key]);
            this.saveTimers[key] = setTimeout(() => {
                delete this.saveTimers[key];
                fetch('/api/settings', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ [key]: value })
                })
                    .then(r => r.json())
                    .then(data => {
                        if (data.updated_at) this.lastSyncAt = data.updated_at;
                    })
                    .catch(() => {});
            }, 250);
        }
    },

    updateSettingsButton(s) {
        const btn = document.getElementById('settings-btn');
        if (!btn) return;

        const style = s.settings_button_style || 'icon_corner';
        const pos = s.settings_button_position || 'bottom-right';

        btn.className = `settings-btn pos-${pos} style-${style}`;
        if (style === 'hidden') {
            btn.classList.add('hidden');
        } else {
            btn.classList.remove('hidden');
        }

        if (style === 'text_only') {
            btn.innerHTML = `<span data-i18n="settings">${I18n.t('settings')}</span>`;
        } else if (style === 'icon_text') {
            btn.innerHTML = `<span class="nf">󰒓</span> <span data-i18n="settings">${I18n.t('settings')}</span>`;
        } else {
            btn.innerHTML = `<span class="nf">󰒓</span>`;
        }

        btn.onclick = () => Settings.toggle();

        // Right-click background open
        window.oncontextmenu = (e) => {
            if (s.settings_right_click && (e.target.id === 'bg-layer' || e.target.id === 'bg-overlay' || e.target.tagName === 'MAIN' || e.target.id === 'main-content')) {
                e.preventDefault();
                Settings.open();
            }
        };

        // Click greeting open
        const greetingEl = document.getElementById('widget-greeting');
        if (greetingEl) {
            greetingEl.style.cursor = s.settings_click_greeting ? 'pointer' : 'default';
            greetingEl.onclick = () => {
                if (s.settings_click_greeting) Settings.open();
            };
        }

        // Icon inside search bar
        const searchSettingsBtn = document.getElementById('search-settings-btn');
        if (searchSettingsBtn) {
            if (s.settings_in_search) {
                searchSettingsBtn.classList.remove('hidden');
                searchSettingsBtn.innerHTML = '<span class="nf">󰒓</span>';
                searchSettingsBtn.onclick = () => Settings.open();
            } else {
                searchSettingsBtn.classList.add('hidden');
            }
        }
    },

    toggleFocusMode() {
        const current = !this.settings.focus_mode;
        this.updateSetting('focus_mode', current);
        Toast.info(`${I18n.t('focus_mode')}: ${current ? I18n.t('enabled') : I18n.t('disabled')}`);
    },

    toggleZenMode() {
        const current = !this.settings.zen_mode;
        this.updateSetting('zen_mode', current);
        Toast.info(`${I18n.t('zen_mode')}: ${current ? I18n.t('enabled') : I18n.t('disabled')}`);
    },

    showFirstRunModal() {
        const modal = document.getElementById('first-run-modal');
        const input = document.getElementById('first-run-name');
        const goBtn = document.getElementById('first-run-go');
        const skipBtn = document.getElementById('first-run-skip');

        if (!modal) return;
        modal.classList.remove('hidden');

        const finish = (name = '') => {
            modal.classList.add('hidden');
            this.updateSetting('username', String(name || '').trim());
            this.updateSetting('first_run', false);
            Widgets.updateGreeting();
            Confetti.fire(3000);
            Toast.success(I18n.t('welcome'));
        };

        goBtn.onclick = () => finish(input.value);
        skipBtn.onclick = () => finish('');
        input.onkeydown = (e) => {
            if (e.key === 'Enter') finish(input.value);
        };
    },

    initSync() {
        if (this.settings.sync_enabled === false) return;
        setInterval(() => this.syncSettings(), 2000);
    },

    async syncSettings() {
        if (this._syncInFlight) return;
        this._syncInFlight = true;
        try {
            const vResp = await fetch('/api/settings/version');
            const { version } = await vResp.json();
            if (!version || version === this.lastSyncAt) return;

            const sResp = await fetch('/api/settings');
            const remote = await sResp.json();
            this.lastSyncAt = version;

            // Merge remote changes, but never clobber keys that have a
            // local save still pending in a debounce timer
            let changed = false;
            for (const [k, v] of Object.entries(remote)) {
                if (this.saveTimers[k]) continue;
                if (JSON.stringify(this.settings[k]) !== JSON.stringify(v)) {
                    this.settings[k] = v;
                    changed = true;
                }
            }
            if (changed) {
                this.applySettings(this.settings);
                Search.updatePlaceholder();
            }
        } catch (e) {
            // Server unreachable — retry on the next tick
        } finally {
            this._syncInFlight = false;
        }
    }
};

document.addEventListener('DOMContentLoaded', () => App.init());
