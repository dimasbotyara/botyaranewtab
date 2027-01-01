/* Background manager */
const Background = {
    bgLayer: null,
    bgOverlay: null,
    bgVignette: null,
    parallaxHandler: null,
    kenBurnsInterval: null,
    rotateInterval: null,
    backgrounds: [],
    backgroundsLoadedAt: 0,
    adaptiveAccent: null,   // dominant colour of the current wallpaper, see applyImage()
    applyToken: 0,          // guards against a slow fetch overwriting a newer apply()

    init() {
        this.bgLayer = document.getElementById('bg-layer');
        this.bgOverlay = document.getElementById('bg-overlay');
        this.bgVignette = document.getElementById('bg-vignette');
    },

    async apply(settings) {
        if (!this.bgLayer) this.init();
        const s = settings;
        const token = ++this.applyToken;

        // Reset
        this.bgLayer.style.cssText = '';
        this.bgLayer.className = 'bg-layer';
        this.removeParallax();
        this.removeKenBurns();
        this.removeRotate();

        const source = s.bg_source || 'theme';

        if (source === 'theme') {
            this.bgLayer.style.background = `var(--bg-base)`;
        } else if (source === 'solid') {
            this.bgLayer.style.background = s.bg_solid_color || '#1e1e2e';
        } else if (source === 'gradient') {
            const from = s.bg_gradient_from || '#1e1e2e';
            const to = s.bg_gradient_to || '#313244';
            const angle = s.bg_gradient_angle || 135;
            this.bgLayer.style.background = `linear-gradient(${angle}deg, ${from}, ${to})`;
        } else if (source === 'image') {
            await this.applyImage(s, token);
            if (token !== this.applyToken) return;   // superseded while fetching
        }

        // Effects
        this.applyEffects(s);

        // Vignette
        if (s.bg_vignette) {
            this.bgVignette.classList.remove('hidden');
        } else {
            this.bgVignette.classList.add('hidden');
        }

        // Parallax
        if (s.bg_parallax && source === 'image') {
            this.enableParallax();
        }

        // Ken Burns
        if (s.bg_ken_burns && source === 'image') {
            this.enableKenBurns();
        }

        // Rotate
        if (s.bg_rotate_enabled && source === 'image') {
            this.enableRotate(s.bg_rotate_interval || 30);
        }
    },

    /**
     * Background list, fetched at most every 30 s — apply() runs on every
     * settings change, and dragging a slider must not fire a request per tick.
     */
    async loadBackgrounds(force = false) {
        const fresh = this.backgroundsLoadedAt > 0 && Date.now() - this.backgroundsLoadedAt < 30000;
        if (!force && fresh) return this.backgrounds;
        try {
            const resp = await fetch('/api/backgrounds');
            this.backgrounds = await resp.json();
            this.backgroundsLoadedAt = Date.now();
        } catch (e) {
            console.error('Failed to load backgrounds:', e);
        }
        return this.backgrounds;
    },

    /** Called by the settings panel once it has fetched a fresh list. */
    setBackgrounds(images) {
        this.backgrounds = images;
        this.backgroundsLoadedAt = Date.now();
    },

    async applyImage(s, token) {
        let imageUrl = '';
        let current = null;
        const bgId = s.bg_image_id;

        if (bgId) {
            let list = await this.loadBackgrounds();
            current = list.find(b => b.id === bgId);
            if (!current) {
                // Not in the cached list: it may have just been uploaded elsewhere
                list = await this.loadBackgrounds(true);
                current = list.find(b => b.id === bgId);
            }
            if (current) {
                imageUrl = `/static/backgrounds/${current.filename}`;
            }
        }

        if (!imageUrl && this.backgrounds.length > 0) {
            // Pick random
            current = this.backgrounds[Math.floor(Math.random() * this.backgrounds.length)];
            imageUrl = `/static/backgrounds/${current.filename}`;
        }

        // A newer apply() already reset the layer — don't paint over it
        if (token !== this.applyToken) return;
        if (!imageUrl) return;

        const scaleMode = s.bg_scale_mode || 'cover';
        const position = s.bg_position || 'center';

        this.bgLayer.style.backgroundImage = `url('${imageUrl}')`;
        this.bgLayer.style.backgroundPosition = position;
        this.bgLayer.style.backgroundRepeat = scaleMode === 'tile' ? 'repeat' : 'no-repeat';

        switch (scaleMode) {
            case 'cover':
                this.bgLayer.style.backgroundSize = 'cover';
                break;
            case 'contain':
                this.bgLayer.style.backgroundSize = 'contain';
                break;
            case 'stretch':
                this.bgLayer.style.backgroundSize = '100% 100%';
                break;
            case 'tile':
                this.bgLayer.style.backgroundSize = 'auto';
                break;
            case 'center':
                this.bgLayer.style.backgroundSize = 'auto';
                break;
            case 'fit-width':
                this.bgLayer.style.backgroundSize = '100% auto';
                break;
            case 'fit-height':
                this.bgLayer.style.backgroundSize = 'auto 100%';
                break;
            case 'fill-blur':
                this.bgLayer.style.backgroundSize = 'cover';
                // Add blurred copy behind
                this.bgLayer.classList.add('bg-fill-blur');
                break;
        }

        // Adaptive color: the wallpaper's dominant colour becomes the accent.
        // It goes through Themes.setAccent() so --accent-rgb / --on-accent
        // follow, and it is cached for App.resolveAccent() — otherwise the next
        // applySettings() would immediately overwrite it with accent_color.
        if (s.bg_adaptive_color && current?.dominant_color) {
            const accent = readableOn(Themes.colors?.['--bg-base'] || '#1e1e2e', current.dominant_color);
            if (accent) {
                this.adaptiveAccent = accent;
                Themes.setAccent(accent);
                Settings.refreshAccentUI?.();
            }
        }
    },

    applyEffects(s) {
        const filters = [];

        if (s.bg_blur > 0) filters.push(`blur(${s.bg_blur}px)`);
        if (s.bg_brightness !== 100) filters.push(`brightness(${s.bg_brightness}%)`);
        if (s.bg_saturation !== 100) filters.push(`saturate(${s.bg_saturation}%)`);
        if (s.bg_grayscale) filters.push('grayscale(100%)');
        if (s.bg_sepia > 0) filters.push(`sepia(${s.bg_sepia}%)`);

        this.bgLayer.style.filter = filters.length ? filters.join(' ') : 'none';

        // Dim overlay
        if (s.bg_dim > 0) {
            this.bgOverlay.style.background = `rgba(0, 0, 0, ${s.bg_dim / 100})`;
            this.bgOverlay.style.display = 'block';
        } else {
            this.bgOverlay.style.display = 'none';
        }
    },

    enableParallax() {
        // Mouse-driven parallax makes no sense on touch screens
        if (!window.matchMedia('(pointer: fine)').matches) return;
        this.parallaxHandler = (e) => {
            const x = (e.clientX / window.innerWidth - 0.5) * 20;
            const y = (e.clientY / window.innerHeight - 0.5) * 20;
            this.bgLayer.style.transform = `translate(${x}px, ${y}px) scale(1.05)`;
        };
        document.addEventListener('mousemove', this.parallaxHandler);
    },

    removeParallax() {
        if (this.parallaxHandler) {
            document.removeEventListener('mousemove', this.parallaxHandler);
            this.parallaxHandler = null;
            if (this.bgLayer) this.bgLayer.style.transform = '';
        }
    },

    enableKenBurns() {
        this.bgLayer.classList.add('ken-burns');
    },

    removeKenBurns() {
        if (this.bgLayer) this.bgLayer.classList.remove('ken-burns');
    },

    removeRotate() {
        if (this.rotateInterval) {
            clearInterval(this.rotateInterval);
            this.rotateInterval = null;
        }
    },

    enableRotate(intervalMin) {
        this.removeRotate();
        this.rotateInterval = setInterval(async () => {
            if (this.backgrounds.length > 1) {
                const bg = this.backgrounds[Math.floor(Math.random() * this.backgrounds.length)];
                this.bgLayer.style.backgroundImage = `url('/static/backgrounds/${bg.filename}')`;
            }
        }, intervalMin * 60 * 1000);
    },

    updatePreview(settings) {
        const preview = document.getElementById('bg-preview');
        if (!preview) return;

        // Clone background styles to preview
        preview.style.cssText = '';
        const s = settings;

        if (s.bg_source === 'theme') {
            preview.style.background = 'var(--bg-base)';
        } else if (s.bg_source === 'solid') {
            preview.style.background = s.bg_solid_color || '#1e1e2e';
        } else if (s.bg_source === 'gradient') {
            preview.style.background = `linear-gradient(${s.bg_gradient_angle || 135}deg, ${s.bg_gradient_from || '#1e1e2e'}, ${s.bg_gradient_to || '#313244'})`;
        } else if (s.bg_source === 'image' && s.bg_image_id) {
            const bg = this.backgrounds.find(b => b.id === s.bg_image_id);
            if (bg) {
                preview.style.backgroundImage = `url('/static/backgrounds/${bg.filename}')`;
                preview.style.backgroundSize = s.bg_scale_mode === 'tile' ? 'auto' : (s.bg_scale_mode || 'cover');
                preview.style.backgroundPosition = s.bg_position || 'center';
                preview.style.backgroundRepeat = s.bg_scale_mode === 'tile' ? 'repeat' : 'no-repeat';
            }
        }

        // Effects on preview
        const filters = [];
        if (s.bg_blur > 0) filters.push(`blur(${Math.max(1, s.bg_blur / 3)}px)`);
        if (s.bg_brightness !== 100) filters.push(`brightness(${s.bg_brightness}%)`);
        if (s.bg_saturation !== 100) filters.push(`saturate(${s.bg_saturation}%)`);
        if (s.bg_grayscale) filters.push('grayscale(100%)');
        if (s.bg_sepia > 0) filters.push(`sepia(${s.bg_sepia}%)`);
        preview.style.filter = filters.join(' ') || 'none';

        if (s.bg_dim > 0) {
            preview.style.boxShadow = `inset 0 0 0 1000px rgba(0,0,0,${s.bg_dim / 100})`;
        }
    }
};
