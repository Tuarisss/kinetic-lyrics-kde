(() => {
    const listeners = {};
    for (const [hook, key] of Object.entries({
        MediaStatus: 'status',
        MediaProperties: 'track',
        MediaThumbnail: 'cover',
        MediaPlayback: 'playback',
        MediaTimeline: 'timeline',
        Audio: 'audio',
    })) {
        window['wallpaperRegister' + hook + 'Listener'] = listener => {
            listeners[key] = listener;
        };
    }
    window.wallpaperMediaIntegration = {
        PLAYBACK_STOPPED: 0,
        PLAYBACK_PLAYING: 1,
        PLAYBACK_PAUSED: 2,
    };
    const screen = new URLSearchParams(location.search).get('screen');
    const originalFetch = window.fetch.bind(window);
    const local = '/'+location.pathname.split('/')[1]+'/';
    const hosts = new Set([
        'lrclib.net', 'music.163.com', 'lyrics.kugou.com',
        'api.deezer.com', 'ws.audioscrobbler.com',
    ]);
    window.fetch = (input, options) => {
        if (typeof input === 'string') {
            const query = new URL(input, location.href);
            if (hosts.has(query.hostname))
                return originalFetch(local + 'provider?url=' + encodeURIComponent(query.href), options);
        }
        return originalFetch(input, options);
    };

    let lastTrack;
    let lastPlayback;
    let lastCover;
    let lastPosition;
    let lastDuration;
    const dispatch = (name, value) => listeners[name]?.(value);
    const stream = new EventSource(local + 'stream');
    stream.onopen = () => dispatch('status', { enabled: true });
    stream.onmessage = ({ data }) => {
        const { media, audio } = JSON.parse(data);
        if (media) {
            const track = JSON.stringify([media.track_key, media.local_revision, ...(media.track || [])]);
            if (track !== lastTrack) {
                lastTrack = track;
                lastPosition = undefined;
                const [title = '', artist = '', albumTitle = ''] = media.track || [];
                dispatch('track', { title, artist, albumTitle, spotifyId: media.spotify_id,
                    trackKey: media.track_key, localRevision: media.local_revision });
            }
            if (media.state !== lastPlayback) {
                lastPlayback = media.state;
                dispatch('playback', { state: media.state === 'Playing' ? 1 :
                    media.state === 'Paused' ? 2 : 0 });
            }
            if (media.cover && media.art !== lastCover) {
                lastCover = media.art;
                dispatch('cover', { thumbnail: local + 'art?url=' + encodeURIComponent(media.art) });
            } else if (!media.art) {
                lastCover = undefined;
            }
            const position = media.position;
            if (Number.isFinite(position) && (position !== lastPosition || lastDuration !== media.duration)) {
                lastPosition = position;
                lastDuration = media.duration;
                dispatch('timeline', { position, duration: media.duration });
            }
        }
        if (audio)
            dispatch('audio', audio);
    };

    if (screen) {
        setInterval(() => {
            if (typeof S === 'undefined')
                return;
            const values = new URLSearchParams({
                screen, width: innerWidth, height: innerHeight,
                playing: S.playing, lyricLines: S.lines?.length || 0,
                timeline: S.tlCount || 0, audio: S.audioN || 0,
                layout: S.layoutMode, role: S.role, monitors: S.mons?.length || 0,
                lighting: !document.documentElement.classList.contains('kde-no-light'),
                flashes: !document.documentElement.classList.contains('kde-no-flashes'),
                wordglow: !document.documentElement.classList.contains('kde-no-glow'),
                fps: window.kineticKde.settings.fps,
                transition: S.cur?.th || '',
                transitionMode: S.theme,
                syncHidden: getComputedStyle(document.getElementById('sync')).display === 'none',
                cardPosition: document.documentElement.dataset.kdeCard || 'bottom-left',
                cardTop: getComputedStyle(document.getElementById('info')).top,
                cardRight: getComputedStyle(document.getElementById('info')).right,
                letterreveal: window.kineticKde.settings.letterreveal,
                lightGlide: getComputedStyle(document.getElementById('light')).transitionDuration,
                annotation: document.getElementById('kde-annotation')?.textContent || '',
                steadyBall: window.kineticKde.settings.steadyball,
                ballOpacity: getComputedStyle(document.getElementById('light')).opacity,
                source: S.src || '',
                layoutRole: document.documentElement.dataset.kdeRole || '',
                letters: S.cur?.spans.reduce((count, span) => count + (span.letters?.nodes.length || 0), 0) || 0,
                cover: document.getElementById('art')?.naturalWidth || 0,
            });
            originalFetch(local + 'render?' + values).catch(() => {});
        }, 4000);
    }
})();
