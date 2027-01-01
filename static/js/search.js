/* Search module */
const Search = {
    input: null,
    preview: null,
    autocomplete: null,
    engineBtn: null,
    engineIcon: null,
    addBtn: null,
    engines: {
        google: { icon: '󰊭', type: 'nf' },
        yandex: { icon: 'Y', type: 'text' },
        duckduckgo: { icon: '󰇥', type: 'nf' }
    },
    debounceTimer: null,
    // Fallback used only when /api/search/parse cannot be reached
    engineUrls: {
        google: 'https://www.google.com/search?q=',
        yandex: 'https://yandex.ru/search/?text=',
        duckduckgo: 'https://duckduckgo.com/?q='
    },
    // The easter egg already fired for this exact text: the next Enter must
    // behave like an ordinary search instead of firing it again.
    eggSearched: '',
    // Bang list for the hint panel (fetched once)
    bangs: null,
    bangsLoading: false,

    init() {
        this.input = document.getElementById('search-input');
        this.preview = document.getElementById('search-preview');
        this.autocomplete = document.getElementById('search-autocomplete');
        this.engineBtn = document.getElementById('search-engine-btn');
        this.engineIcon = document.getElementById('search-engine-icon');
        this.addBtn = document.getElementById('search-add-btn');

        this.updatePlaceholder();
        this.bindEvents();
    },

    bindEvents() {
        this.input.addEventListener('input', () => {
            // Any edit re-arms the easter egg: type the nickname again and it
            // fires again (but Enter alone never re-fires it).
            this.eggSearched = '';
            clearTimeout(this.debounceTimer);
            this.debounceTimer = setTimeout(() => this.onInput(), 150);
        });

        this.input.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                this.submit();
            } else if (e.key === 'Escape') {
                this.clear();
            } else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
                this.navigateAutocomplete(e);
            }
        });

        this.engineBtn.addEventListener('click', () => this.cycleEngine());
        this.addBtn.addEventListener('click', () => this.quickAdd());

        document.addEventListener('click', (e) => {
            if (!e.target.closest('.search-container')) {
                this.hideAutocomplete();
                this.hidePreview();
            }
        });
    },

    updatePlaceholder() {
        const engine = App.settings.search_engine || 'google';
        const names = { google: 'Google', yandex: 'Yandex', duckduckgo: 'DuckDuckGo' };
        this.input.placeholder = I18n.t('or_type_url', `Search ${names[engine]} or enter URL…`);

        // Same box for every engine: font icons and the letter "Y" used to be
        // 20px vs 17.6px, so the button wobbled when cycling engines.
        const engineData = this.engines[engine] || this.engines.google;
        this.engineIcon.className = engineData.type === 'nf'
            ? 'nf search-engine-icon-nf'
            : 'search-engine-icon-text';
        this.engineIcon.textContent = engineData.icon;
    },

    cycleEngine() {
        const order = ['google', 'yandex', 'duckduckgo'];
        const current = App.settings.search_engine || 'google';
        const idx = (order.indexOf(current) + 1) % order.length;
        App.updateSetting('search_engine', order[idx]);
        this.updatePlaceholder();
        // No toast: the icon and the placeholder already say which engine is on
        this.input.focus();
    },

    async onInput() {
        const q = this.input.value.trim();
        // Requests race the network, not just the debounce timer: tag this
        // call so a slower, now-stale response can never clobber what a
        // faster, more recent one (or an empty query) already rendered.
        const seq = (this.inputSeq = (this.inputSeq || 0) + 1);

        if (!q) {
            this.hidePreview();
            this.hideAutocomplete();
            this.addBtn.classList.add('hidden');
            return;
        }

        if (this.isUrl(q)) {
            this.addBtn.classList.remove('hidden');
        } else {
            this.addBtn.classList.add('hidden');
        }

        try {
            // One parser, server-side: the same query that previews here is
            // the one Enter navigates with.
            const resp = await fetch(`/api/search/parse?q=${encodeURIComponent(q)}&engine=${App.settings.search_engine || 'google'}`);
            const result = await resp.json();
            if (seq !== this.inputSeq) return;

            this.previewType = result.type;

            if (result.type === 'calculator' && App.settings.search_calculator) {
                this.showPreview(`<div class="preview-calc"><span class="preview-expr">${esc(result.expression)}</span><span class="preview-eq">=</span><span class="preview-result">${esc(result.result)}</span></div>`);
            } else if (result.type === 'color' && App.settings.search_color_preview) {
                this.showPreview(`<div class="preview-color"><div class="color-swatch" data-bg="${safeColor(result.color)}"></div><span>${esc(result.color)}</span></div>`);
            } else if (result.type === 'conversion' && App.settings.search_unit_converter) {
                this.showPreview(this.renderConversion(result));
            } else if (result.type === 'bang_hint' && App.settings.search_bangs) {
                this.showBangHint(q, seq);
            } else {
                this.hidePreview();
            }
        } catch (e) {
            if (seq === this.inputSeq) this.hidePreview();
        }

        if (App.settings.search_autocomplete && q.length >= 2) {
            try {
                const resp = await fetch(`/api/search/autocomplete?q=${encodeURIComponent(q)}`);
                const suggestions = await resp.json();
                if (seq !== this.inputSeq) return;
                if (suggestions.length > 0) {
                    this.showAutocomplete(suggestions);
                } else {
                    this.hideAutocomplete();
                }
            } catch (e) {
                if (seq === this.inputSeq) this.hideAutocomplete();
            }
        } else {
            this.hideAutocomplete();
        }
    },

    /**
     * Conversion preview: the result big and readable, the category and the
     * unit rate underneath (a temperature offset has no meaningful rate, so
     * the server sends rate=null for it).
     */
    renderConversion(r) {
        const category = I18n.t(`unit_${r.category}`, r.category || '');
        const rate = r.rate && r.rate !== '1'
            ? `<span class="preview-rate">1 ${esc(r.from_unit)} = ${esc(r.rate)} ${esc(r.to_unit)}</span>`
            : '';
        return `
            <div class="preview-conv">
                <div class="preview-conv-main">
                    <span class="preview-value">${esc(r.value)}</span>
                    <span class="preview-unit">${esc(r.from_unit)}</span>
                    <span class="preview-eq">=</span>
                    <span class="preview-result">${esc(r.result)}</span>
                    <span class="preview-unit-accent">${esc(r.to_unit)}</span>
                </div>
                <div class="preview-conv-meta">
                    <span class="preview-tag">${esc(category)}</span>
                    ${rate}
                </div>
            </div>`;
    },

    /**
     * Bang hint panel: shown while the query is a bare "!something".
     * Lists the matching services (or the whole catalog once the user typed
     * nothing but "!") so the 60+ bangs are discoverable instead of folklore.
     */
    async loadBangs() {
        if (this.bangs || this.bangsLoading) return this.bangs;
        this.bangsLoading = true;
        try {
            const resp = await fetch('/api/search/bangs');
            const list = await resp.json();
            this.bangs = Array.isArray(list) ? list : [];
        } catch (e) {
            this.bangs = [];
        } finally {
            this.bangsLoading = false;
        }
        return this.bangs;
    },

    async showBangHint(query, seq) {
        const all = await this.loadBangs();
        if (seq !== undefined && seq !== this.inputSeq) return;
        if (!all.length) {
            this.showPreview(this.renderEngineHint());
            return;
        }

        const token = String(query || '').trim().toLowerCase();
        const exact = token.length > 1;
        const matches = exact
            ? all.filter(b => b.bang === token || (b.aliases || []).includes(token)
                || b.name.toLowerCase().startsWith(token.slice(1)))
            : all;

        if (!matches.length) {
            this.showPreview(`<div class="preview-bang-empty">${esc(I18n.t('bang_none'))}
                <span class="preview-bang-keys">${this.renderEngineHint()}</span></div>`);
            return;
        }

        const shown = matches.slice(0, 12);
        const rows = shown.map(b => `
            <button type="button" class="bang-item" data-bang="${esc(b.bang)}">
                <code>${esc(b.bang)}</code>
                <span>${esc(b.name)}</span>
            </button>`).join('');

        const more = matches.length > shown.length
            ? `<span class="preview-bang-more">+${matches.length - shown.length}</span>`
            : '';

        this.showPreview(`
            <div class="preview-bang">
                <div class="preview-bang-head">${esc(I18n.t('bang_title'))} ${more}</div>
                <div class="preview-bang-grid">${rows}</div>
            </div>`);

        // Clicking a service fills the field with its bang and lets the user
        // type the query — no navigation, nothing is lost.
        this.preview.querySelectorAll('.bang-item').forEach(el => {
            el.addEventListener('click', () => {
                this.input.value = `${el.dataset.bang} `;
                this.input.focus();
                this.onInput();
            });
        });
    },

    renderEngineHint() {
        const engine = App.settings.search_engine || 'google';
        const names = { google: 'Google', yandex: 'Yandex', duckduckgo: 'DuckDuckGo' };
        // The hint names the engine that Enter will actually use, so switching
        // engine is visible without a toast.
        return esc(I18n.t('bang_hint', `Enter — search ${names[engine] || engine}`));
    },

    async submit() {
        const q = this.input.value.trim();
        if (!q) return;

        try {
            const resp = await fetch(`/api/search/parse?q=${encodeURIComponent(q)}&engine=${App.settings.search_engine || 'google'}`);
            const result = await resp.json();

            if (result.type === 'command') {
                if (result.action === '__settings__') Settings.open();
                else if (result.action === '__confetti__') { Confetti.fire(); Toast.success(I18n.t('toast_confetti')); }
                else if (result.action === '__focus__') App.toggleFocusMode();
                else if (result.action === '__zen__') App.toggleZenMode();
                this.clear();
                return;
            }

            if (result.type === 'bang_hint') {
                // A naked "!w": the hint panel is already listing everything.
                // Give the field back instead of searching for "!w".
                this.input.focus();
                return;
            }

            if (result.type === 'easter_egg' && this.eggSearched !== q.toLowerCase()) {
                // 🎉 Fire and forget: the typed text stays exactly where it is
                // (that was the bug — the field was cleared and the second
                // Enter had nothing left to search for).
                Confetti.fire(5000);
                Toast.success(I18n.t('easter_egg_triggered'));
                this.eggSearched = q.toLowerCase();
                this.hideAutocomplete();
                this.showPreview(`<div class="preview-egg">
                    <span class="preview-egg-text">${esc(I18n.t('easter_egg_hint'))}</span>
                </div>`);
                this.input.focus();
                return;
            }

            // ── Real navigation ──
            const target = result.navigate === false
                // The query is a real URL: open it, not a search for it
                ? result.url
                // Server-computed search URL, in the engine the user picked;
                // if the payload has none, build it client-side for that engine
                : (result.search_url || result.url || this.fallbackSearchUrl(q));

            if (!target) return;
            this.saveHistory(q);
            window.location.href = target;
        } catch (e) {
            // The API is unreachable: still search, in the engine the user picked
            window.location.href = this.fallbackSearchUrl(q);
        }
    },

    /** Search URL for the currently selected engine (no server needed). */
    fallbackSearchUrl(query) {
        const engine = App.settings.search_engine || 'google';
        return (this.engineUrls[engine] || this.engineUrls.google) + encodeURIComponent(query);
    },

    saveHistory(query) {
        if (!App.settings.search_history_enabled) return;
        fetch('/api/search/history', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query, engine: App.settings.search_engine })
        }).catch(() => {});
    },

    clear() {
        this.input.value = '';
        this.hidePreview();
        this.hideAutocomplete();
        this.addBtn.classList.add('hidden');
        this.input.blur();
    },

    showPreview(html) {
        this.preview.innerHTML = html;
        applyDynamicColors(this.preview);
        this.preview.classList.remove('hidden');
    },
    hidePreview() { this.preview.classList.add('hidden'); },

    showAutocomplete(items) {
        this.autocomplete.innerHTML = items.map((item, i) =>
        `<div class="autocomplete-item${i === 0 ? ' selected' : ''}" data-query="${esc(item)}">${esc(item)}</div>`
        ).join('');
        this.autocomplete.classList.remove('hidden');

        this.autocomplete.querySelectorAll('.autocomplete-item').forEach(el => {
            el.addEventListener('click', () => {
                this.input.value = el.dataset.query;
                this.hideAutocomplete();
                this.submit();
            });
        });
    },

    hideAutocomplete() { this.autocomplete.classList.add('hidden'); },

    navigateAutocomplete(e) {
        const items = this.autocomplete.querySelectorAll('.autocomplete-item');
        if (!items.length) return;
        e.preventDefault();
        const current = this.autocomplete.querySelector('.autocomplete-item.selected');
        let next;
        if (e.key === 'ArrowDown') next = current?.nextElementSibling || items[0];
        else next = current?.previousElementSibling || items[items.length - 1];
        items.forEach(i => i.classList.remove('selected'));
        next.classList.add('selected');
        this.input.value = next.dataset.query;
    },

    isUrl(text) {
        const value = String(text || '').trim();
        if (!value || /\s/.test(value)) return false;
        if (/^https?:\/\/\S+$/i.test(value)) return true;
        const host = value.split('/')[0].replace(/:\d{1,5}$/, '');
        if (/^(\d{1,3}\.){3}\d{1,3}$/.test(host)) return true;
        if (host.toLowerCase() === 'localhost') return true;
        return /^([\w-]+\.)+[a-zA-Z]{2,}(:\d+)?(\/.*)?$/.test(value);
    },

    async quickAdd() {
        const url = this.input.value.trim();
        if (!url) return;
        try {
            const resp = await fetch('/api/shortcuts', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url })
            });
            if (!resp.ok) {
                const data = await resp.json().catch(() => ({}));
                Toast.error(data.error || I18n.t('toast_error'));
                return;
            }
            Toast.success(I18n.t('toast_shortcut_added'));
            Shortcuts.load();
            this.clear();
        } catch (e) {
            Toast.error(I18n.t('toast_error'));
        }
    },

    focus() { this.input.focus(); }
};
