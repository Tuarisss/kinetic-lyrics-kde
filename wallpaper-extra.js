(() => {
    const settings = { lighting: true, wordglow: true, fps: 30, spicy: false, letterreveal: true, annotations: true, steadyball: false };
    let lastFrame;
    let trackId = '';
    let trackKey = '';
    let localRevision = '';
    let companionLines;
    let companionIndex;
    const segmenter = typeof Intl.Segmenter === 'function' ?
        new Intl.Segmenter(undefined, { granularity: 'grapheme' }) : null;
    const graphemes = text => segmenter ?
        Array.from(segmenter.segment(text), item => item.segment) : Array.from(text);

    function setTrack(id, key, revision) {
        const changed = trackId !== (id || '') || trackKey !== (key || '') ||
            localRevision !== (revision || '');
        trackId = id || '';
        trackKey = key || '';
        localRevision = revision || '';
        return changed;
    }

    function allowFrame(now) {
        const interval = 1000 / settings.fps;
        if (lastFrame === undefined || now - lastFrame > interval * 2) {
            lastFrame = now;
            return true;
        }
        if (now - lastFrame < interval - 1)
            return false;
        lastFrame += interval;
        return true;
    }

    function apply(properties) {
        const oldSpicy = settings.spicy;
        const oldLetters = settings.letterreveal;
        const oldAnnotations = settings.annotations;
        for (const key of Object.keys(settings)) {
            if (properties[key])
                settings[key] = properties[key].value;
        }
        document.documentElement.classList.toggle('kde-hide-annotations', !settings.annotations);
        if (properties.spotlightglide) {
            const ms = Number(properties.spotlightglide.value);
            if (Number.isFinite(ms))
                document.documentElement.style.setProperty('--kde-spotlight-glide', Math.max(250, Math.min(1600, ms)) + 'ms');
        }
        document.documentElement.classList.toggle('kde-steady-ball', settings.steadyball);
        if (properties.role && document.documentElement.dataset.kdeRole !== properties.role.value) {
            document.documentElement.dataset.kdeRole = properties.role.value;
            companionLines = undefined;
            S.layoutSig = null;
        }
        if (properties.cardposition) {
            const position = properties.cardposition.value;
            document.documentElement.dataset.kdeCard = /^(top|middle|bottom)-(left|center|right)$/.test(position) ?
                position : 'bottom-left';
        }
        const inset = Number(properties.cardinset?.value);
        if (Number.isFinite(inset)) {
            const fraction = Math.max(0, Math.min(22, inset)) / 100;
            document.documentElement.style.setProperty('--kde-card-inset', fraction);
        }
        document.documentElement.classList.toggle('kde-no-light', !settings.lighting);
        document.documentElement.classList.toggle('kde-no-glow', !settings.wordglow);
        document.documentElement.classList.toggle('kde-no-flashes', properties.flashes?.value === false);
        if (!settings.lighting || settings.steadyball || properties.flashes?.value === false) {
            document.getElementById('light')?.getAnimations().forEach(animation => animation.cancel());
            S.fxAnim = false;
            if (settings.lighting && !settings.steadyball && S.fxBase)
                document.getElementById('light').style.opacity = S.fxBase;
        }
        if (oldAnnotations !== settings.annotations) S.idx = -99;
        if (oldLetters !== settings.letterreveal) {
            S.idx = -99;
            S.ribFor = null;
        }
        return oldSpicy !== settings.spicy;
    }

    function timedLines(body) {
        if (!Array.isArray(body?.Content) || !['Line', 'Syllable'].includes(body.Type))
            return [];
        const lines = [];
        for (const entry of body.Content) {
            if (entry.Type === 'Interlude')
                continue;
            const vocal = entry.Lead || entry;
            const time = vocal.StartTime;
            if (!Number.isFinite(time) || time < 0)
                continue;
            if (typeof vocal.Text === 'string' && vocal.Text.trim()) {
                lines.push({ t: time, text: vocal.Text.trim(), wt: null, translation: vocal.TranslatedText || '' });
                continue;
            }
            if (!Array.isArray(vocal.Syllables))
                continue;
            const words = [];
            let parts = [];
            const finishWord = () => {
                const text = parts.map(part => part.Text).join('').trim();
                if (text) {
                    const times = parts.flatMap(part => {
                        const letters = graphemes(part.Text.trim());
                        const duration = Number.isFinite(part.EndTime) ?
                            Math.max(0, part.EndTime - part.StartTime) : 0;
                        return letters.map((_, index) =>
                            part.StartTime + duration * index / letters.length);
                    });
                    words.push({ text, start: parts[0].StartTime, times });
                }
                parts = [];
            };
            for (const part of vocal.Syllables) {
                if (typeof part.Text !== 'string' || !Number.isFinite(part.StartTime))
                    continue;
                parts.push(part);
                if (!part.IsPartOfWord || /\s$/.test(part.Text))
                    finishWord();
            }
            finishWord();
            if (words.length)
                lines.push({ t: time, text: words.map(word => word.text).join(' '),
                    wt: words.map(word => word.start), lt: words, translation: vocal.TranslatedText || '' });
        }
        return lines.sort((a, b) => a.t - b.t);
    }

    function prepareLetters(span, hint) {
        if (!settings.letterreveal || span.lettersChecked)
            return;
        span.lettersChecked = true;
        if (span.t < 0)
            return;
        const letters = graphemes(span.w);
        if (letters.length < 1)
            return;
        const available = Math.max(0, span.next - span.t);
        // Keep the completed word visible for a frame before the next word or line.
        const end = Number.isFinite(available) ?
            span.t + available - Math.min(available / 3, 1.5 / settings.fps) : Infinity;
        let times;
        if (hint?.text === span.w && hint.times?.length === letters.length &&
            hint.times.every(Number.isFinite)) {
            let previous = span.t;
            times = hint.times.map(time => (previous = Math.max(time, previous)));
            const last = times[times.length - 1];
            if (last > end) {
                const scale = (end - span.t) / (last - span.t);
                times = times.map(time => span.t + (time - span.t) * scale);
            }
        } else {
            const duration = Number.isFinite(end) ? Math.min(1.1, end - span.t) : .26;
            times = letters.map((_, index) => span.t + index * duration / letters.length);
        }
        const fragment = document.createDocumentFragment();
        const nodes = letters.map(letter => {
            const node = document.createElement('span');
            node.className = 'kde-letter';
            node.textContent = letter;
            fragment.append(node);
            return node;
        });
        span.el.replaceChildren(fragment);
        span.letters = { nodes, times, shown: 0 };
    }

    function revealLetters(span, position) {
        if (!span.letters) return;
        const { nodes, times } = span.letters;
        let shown = span.letters.shown;
        while (shown < nodes.length && position >= times[shown])
            nodes[shown++].classList.add('kde-letter-shown');
        while (shown > 0 && position < times[shown - 1])
            nodes[--shown].classList.remove('kde-letter-shown');
        span.letters.shown = shown;
    }

    async function localLyrics() {
        if (!trackKey || !localRevision)
            return null;
        try {
            const url = new URL('local-lyrics?track=' + encodeURIComponent(trackKey), location.href);
            const response = await fetch(url.href, { signal: AbortSignal.timeout(1500) });
            if (!response.ok) return null;
            const data = await response.json();
            const lines = data.lrc ? parseLRC(data.lrc).map(line => ({
                ...line, t: Math.max(0, line.t + data.offset),
                wt: line.wt?.map(time => Math.max(0, time + data.offset)) || null,
            })) : timedLines(data.body);
            return lines.length ? lines : null;
        } catch {
            return null;
        }
    }

    function updateCompanion(lines, index, position, duration) {
        const role = document.documentElement.dataset.kdeRole;
        if (role === 'cover') {
            const bar = document.getElementById('kde-cover-progress');
            bar.value = duration > 0 ? Math.max(0, Math.min(1, position / duration)) : 0;
        }
        if (role === 'translation' && (companionLines !== lines || companionIndex !== index)) {
            companionLines = lines;
            companionIndex = index;
            const line = lines[index];
            const next = index >= 0 ? lines.slice(index + 1).find(item => item.text) :
                lines.find(item => item.text);
            for (const [id, text] of [
                ['kde-companion-current', line?.text || ''],
                ['kde-companion-translation', line?.translation || ''],
                ['kde-companion-next', next?.text || ''],
            ]) {
                const target = document.getElementById(id);
                if (target.textContent !== text) target.textContent = text;
            }
        }
    }

    function newTransitions(width, height) {
        const transition = (enter, leave = '') => ({
            in: (unit, index) => {
                const end = { x: unit.x, y: unit.y, r: unit.r || 0, s: 1 };
                return { ...end, ...enter(unit, index, width(), height(), end.r) };
            },
            out: element => {
                if (leave) element.style.transform = leave;
                element.style.opacity = 0;
            },
        });
        return {
            'kde-shutter': transition(() => ({}), 'scaleY(.08)'),
            'kde-diagonal': transition((u, i, w, h) => ({x: u.x - w * .09, y: u.y + h * .09}), 'translate(7%, -6%)'),
            'kde-accordion': transition((u, i, w) => ({x: u.x + (i % 2 ? 1 : -1) * w * .13,
                ex: 'scaleX(.1)', id: 'scaleX(1)'}), 'scaleX(.12)'),
            'kde-pendulum': transition((u, i, w, h, r) => ({y: u.y - h * .27,
                r: r + (i % 2 ? -44 : 44)}), 'rotate(15deg) translateY(-10%)'),
            'kde-elevator': transition((u, i, w, h) => ({y: u.y + h * .33, s: .9}), 'translateY(-13%)'),
            'kde-glide': transition((u, i, w) => ({x: u.x + (i % 2 ? 1 : -1) * w * .54}), 'translateX(-22%)'),
            'kde-elastic': transition(() => ({ex: 'scale(.32,1.5)', id: 'scale(1,1)'}), 'scale(1.35,.55)'),
            'kde-origami': transition((u, i, w, h) => ({y: u.y + h * .07,
                ex: 'rotateX(-72deg) rotateY(44deg)', id: 'rotateX(0) rotateY(0)'}), 'perspective(1200px) rotateY(-65deg)'),
            'kde-hinge': transition((u, i, w, h, r) => ({x: u.x - w * .1,
                r: r - 28, ex: 'rotateY(-87deg)', id: 'rotateY(0)'}), 'perspective(1200px) rotateY(76deg)'),
            'kde-spread': transition((u, i, w, h) => ({x: w / 2 + (u.x - w / 2) * .2,
                y: h / 2 + (u.y - h / 2) * .2, s: .38}), 'scale(1.18)'),
            'kde-magnet': transition((u, i, w, h) => ({x: w / 2 + (u.x - w / 2) * 1.65,
                y: h / 2 + (u.y - h / 2) * 1.65, s: 1.2}), 'scale(.34)'),
            'kde-drift': transition((u, i, w, h, r) => ({x: u.x - w * .08, y: u.y - h * .10,
                r: r - 8, s: .94}), 'translate(6%, 8%) rotate(5deg)'),
            'kde-boomerang': transition((u, i, w, h, r) => ({x: u.x + w * .19, y: u.y + h * .14,
                r: r + 42, s: .68}), 'translate(-11%, 7%) rotate(-24deg)'),
            'kde-aperture': transition(() => ({s: 1.07}), 'scale(.86)'),
        };
    }

    function annotation(text, line, screens) {
        const part = line?.P[0];
        if (!text || !part || !settings.annotations) return;

        let left = Infinity, right = -Infinity, top = Infinity, bottom = -Infinity;
        for (const word of line.U) {
            if (word.deco || !part.cam.contains(word.el)) continue;
            const angle = word.geo.r * Math.PI / 180;
            const width = word.el.offsetWidth, height = word.el.offsetHeight;
            const halfWidth = (width * Math.abs(Math.cos(angle)) + height * Math.abs(Math.sin(angle))) / 2;
            const halfHeight = (height * Math.abs(Math.cos(angle)) + width * Math.abs(Math.sin(angle))) / 2;
            left = Math.min(left, word.geo.x - halfWidth);
            right = Math.max(right, word.geo.x + halfWidth);
            top = Math.min(top, word.geo.y - halfHeight);
            bottom = Math.max(bottom, word.geo.y + halfHeight);
        }
        if (!Number.isFinite(left)) return;

        const {scr, cam} = part;
        const center = (left + right) / 2;
        const midY = (top + bottom) / 2;
        const screen = screens.find(({x, y, w, h}) =>
            scr.x + center >= x && scr.x + center < x + w &&
            scr.y + midY >= y && scr.y + midY < y + h) || scr;
        const margin = Math.min(24, Math.max(8, Math.min(screen.w, screen.h) * .025));
        const gap = Math.min(22, Math.max(7, screen.h * .018));

        const note = document.createElement('div');
        note.className = 'kde-annotation';
        note.textContent = '(' + text + ')';
        note.style.maxWidth = Math.max(1, Math.min(screen.w * .72, screen.w - 2 * margin)) + 'px';
        note.style.fontSize = Math.min(29, Math.max(13, screen.h * .026)) + 'px';
        cam.appendChild(note);

        const screenLeft = screen.x - scr.x + margin;
        const screenTop = screen.y - scr.y + margin;
        const screenBottom = screen.y - scr.y + screen.h - margin;
        const x = Math.max(screenLeft, Math.min(center - note.offsetWidth / 2,
            screenLeft + screen.w - 2 * margin - note.offsetWidth));
        const desiredTop = bottom + gap;
        const lastTop = screenBottom - note.offsetHeight;
        const lift = Math.min(Math.max(0, desiredTop - lastTop), Math.max(0, top - screenTop));
        // Reserve room below a low composition while keeping its first word on screen.
        if (lift) cam.closest('.box').style.top = (scr.y - lift) + 'px';
        note.style.left = x + 'px';
        note.style.top = Math.min(desiredTop, lastTop + lift) + 'px';
        line.annotation = note;
        // Apply the initial opacity before the timing loop makes it visible.
        note.getBoundingClientRect();
    }

    function positionOverlays(area) {
        const credit = document.getElementById('kde-lyrics-credit');
        const right = area ? Math.max(0, innerWidth - area.x - area.w) : 0;
        const bottom = area ? Math.max(0, innerHeight - area.y - area.h) : 0;
        credit.style.right = (right + 12) + 'px';
        credit.style.bottom = (bottom + 8) + 'px';
        credit.style.maxWidth = Math.max(100, (area?.w || innerWidth) - 24) + 'px';
    }

    function moveLight(light, x, y, screens) {
        let target = [x, y];
        let distance = Infinity;
        for (const screen of screens || []) {
            const margin = Math.min(screen.w, screen.h) * .06;
            const candidate = [
                Math.min(screen.x + screen.w - margin, Math.max(screen.x + margin, x)),
                Math.min(screen.y + screen.h - margin, Math.max(screen.y + margin, y)),
            ];
            const delta = Math.hypot(candidate[0] - x, candidate[1] - y);
            if (delta < distance) {
                target = candidate;
                distance = delta;
            }
        }
        light.style.transform = 'translate(' + target[0].toFixed(1) + 'px,' + target[1].toFixed(1) + 'px)';
    }

    function credit(body) {
        const label = document.getElementById('kde-lyrics-credit');
        label.replaceChildren();
        if (!body) return;
        const names = { spicy_lyrics: 'Spicy Lyrics', apple_music: 'Apple Music', spotify: 'Spotify' };
        label.append(names[body.source] || 'Источник неизвестен');
        if (body.source !== 'spicy_lyrics') return;
        for (const [role, person] of [
            ['загрузил', body.UploadAttribution?.Uploader],
            ['синхронизация', body.UploadAttribution?.Maker],
        ]) {
            if (!person?.username) continue;
            label.append(' · ', role + ' ');
            if (typeof person.url === 'string' && /^https:\/\/spicylyrics\.org\/uid\/[A-Za-z0-9_-]+\/?$/.test(person.url)) {
                const link = document.createElement('a');
                link.href = person.url;
                link.textContent = person.username;
                label.append(link);
            } else {
                label.append(person.username);
            }
        }
    }

    async function lyrics() {
        if (!settings.spicy || !trackId)
            return null;
        const url = new URL('spicy?id=' + encodeURIComponent(trackId), location.href);
        try {
            const response = await fetch(url.href, { signal: AbortSignal.timeout(4200) });
            if (!response.ok) return null;
            const { Body: body } = await response.json();
            const lines = timedLines(body);
            return lines.length ? { body, lines } : null;
        } catch {
            return null;
        }
    }

    window.kineticKde = { settings, setTrack, apply, allowFrame, credit, lyrics, prepareLetters, revealLetters, newTransitions, localLyrics, updateCompanion, annotation, positionOverlays, moveLight };
})();
