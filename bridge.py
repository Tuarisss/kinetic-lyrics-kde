#!/usr/bin/env python3
"""Serve the Workshop page and the local KDE media integration."""
import array
import concurrent.futures
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import dbus

import fullscreen
from library import Library, track_keys

from render import wallpaper_html

ROOT = Path(__file__).resolve().parent
LIBRARY = Library(ROOT / 'library.json')
PROJECT = Path(sys.argv[1])
TOKEN = (ROOT / 'token').read_text().strip()
BASE = '/' + TOKEN + '/'
PREFIX = 'org.mpris.MediaPlayer2.'
PLAYER = PREFIX + 'Player'
SPOTIFY = PREFIX + 'spotify'
PLASMA = 'org.kde.plasmashell'
PLASMA_WALLPAPERS = '''
print(JSON.stringify(desktops().filter(d => d.wallpaperPlugin === 'local.kineticlyrics'
    && d.screen >= 0).map(d => {
    const rect = screenGeometry(d.screen);
    d.currentConfigGroup = ['Wallpaper', 'org.kde.image', 'General'];
    return [rect.x, rect.y, rect.width, rect.height, d.readConfig('Image', ''),
            d.readConfig('FillMode', 2)];
})));
'''
PATH = '/org/mpris/MediaPlayer2'
AUDIO = (0, [0] * 128)
MEDIA = {}
SCREENS = {}
RENDERS = {}
ART = None
ART_CACHE = {}
ARM = threading.Event()
STREAM_LOCK = threading.Lock()
STREAMS = 0
PROVIDER_LOCK = threading.Lock()
PROVIDER_CACHE = {}
PROVIDER_REQUESTS = {}

PROVIDERS = {
    'lrclib.net': {'/api/search', '/api/get'},
    'music.163.com': {'/api/search/get', '/api/song/lyric/v1'},
    'lyrics.kugou.com': {'/search', '/download'},
    'api.deezer.com': {'/search'},
    'ws.audioscrobbler.com': {'/2.0/'},
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


DIRECT = urllib.request.build_opener(NoRedirect())


def capture_cover(url):
    global ART
    try:
        if not url:
            ART = None
            return
        if url in ART_CACHE:
            ART = ART_CACHE[url]
            return
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme == 'file' and not parsed.netloc:
            path = Path(urllib.parse.unquote(parsed.path))
            if not path.is_file():
                return
            with path.open('rb') as file:
                data = file.read(2_000_001)
        elif parsed.scheme == 'https' and parsed.hostname and not parsed.username:
            with DIRECT.open(url, timeout=5) as response:
                data = response.read(2_000_001)
        else:
            return
        if data.startswith(b'\xff\xd8\xff'):
            mime = 'image/jpeg'
        elif data.startswith(b'\x89PNG\r\n\x1a\n'):
            mime = 'image/png'
        elif data.startswith(b'RIFF') and data[8:12] == b'WEBP':
            mime = 'image/webp'
        elif data.startswith((b'GIF87a', b'GIF89a')):
            mime = 'image/gif'
        else:
            return
        if len(data) <= 2_000_000:
            ART = (url, mime, data)
            if len(ART_CACHE) >= 12:
                ART_CACHE.pop(next(iter(ART_CACHE)))
            ART_CACHE[url] = ART
    except (OSError, ValueError):
        pass


def media_loop():
    global MEDIA
    bus = dbus.SessionBus()
    active = None
    cover = ''
    props = {}
    refresh = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as artwork:
        while True:
            try:
                now = time.monotonic()
                if now >= refresh:
                    candidates = {}
                    for name in bus.list_names():
                        if name != SPOTIFY and not name.startswith(SPOTIFY + '.'):
                            continue
                        prop = dbus.Interface(bus.get_object(name, PATH),
                                              'org.freedesktop.DBus.Properties')
                        try:
                            values = prop.GetAll(PLAYER, timeout=0.25)
                        except dbus.DBusException:
                            continue
                        meta = values.get('Metadata', {})
                        if meta.get('xesam:title') and not str(meta.get('xesam:url', '')).startswith(
                            ('spotify:episode:', 'https://open.spotify.com/episode/'),
                        ):
                            candidates[name] = (prop, values)
                    active = max(candidates, key=lambda name: (
                        candidates[name][1].get('PlaybackStatus') == 'Playing',
                        name == active, name == SPOTIFY,
                    ), default=None)
                    props = candidates.get(active, (None, {}))
                    refresh = now + 0.8
                if active:
                    prop, values = props
                    meta = values['Metadata']
                    url = str(meta.get('mpris:artUrl', ''))
                    if url != cover:
                        cover = url
                        artwork.submit(capture_cover, url)
                    position = values.get('Position')
                    if values.get('PlaybackStatus') == 'Playing':
                        try:
                            position = prop.Get(PLAYER, 'Position', timeout=0.25)
                        except dbus.DBusException:
                            pass
                    track_url = str(meta.get('xesam:url', ''))
                    track_id = re.fullmatch(
                        r'(?:spotify:track:|https://open\.spotify\.com/track/)([A-Za-z0-9]{22})(?:\?.*)?',
                        track_url,
                    )
                    MEDIA = {
                        'spotify_id': track_id[1] if track_id else '',
                        'track': [str(meta['xesam:title']),
                                  ', '.join(meta.get('xesam:artist', [])),
                                  str(meta.get('xesam:album', ''))],
                        'state': str(values.get('PlaybackStatus', 'Stopped')),
                        'position': None if position is None else float(position) / 1e6,
                        'duration': float(meta.get('mpris:length', 0)) / 1e6,
                        'art': url,
                        'cover': bool(ART and ART[0] == url),
                    }
                else:
                    MEDIA = {}
            except dbus.DBusException:
                active = None
                refresh = 0
                MEDIA = {}
            time.sleep(0.23)


def image_uri(value, width, height):
    if not value:
        return ''
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme and (parsed.scheme != 'file' or parsed.netloc):
        return ''
    path = Path(urllib.parse.unquote(parsed.path) if parsed.scheme else value).expanduser()
    if not path.is_absolute():
        path = Path('/usr/share/wallpapers') / path.name
    if path.is_file():
        return path.as_uri()
    images = path / 'contents/images'
    candidates = []
    for image in images.glob('*'):
        size = re.fullmatch(r'(\d+)x(\d+)', image.stem)
        if size and image.is_file():
            candidates.append((int(size[1]), int(size[2]), image))
    if not candidates or width <= 0 or height <= 0:
        return ''
    _, _, best = min(candidates, key=lambda item: (
        abs(math.log((item[0] / item[1]) / (width / height))),
        item[0] < width or item[1] < height,
        abs(item[0] * item[1] - width * height),
    ))
    return best.as_uri()


def previous_wallpapers(bus):
    try:
        plasma = bus.get_object(PLASMA, '/PlasmaShell')
        raw = plasma.evaluateScript(PLASMA_WALLPAPERS, dbus_interface='org.kde.PlasmaShell',
                                    timeout=2)
        return {tuple(row[:4]): row[4:] for row in json.loads(raw)}
    except (dbus.DBusException, ValueError, TypeError):
        return {}


def default_wallpaper():
    config = Path('/usr/share/plasma/look-and-feel/org.kde.breeze.desktop/contents/defaults')
    try:
        match = re.search(r'^\[Wallpaper\]\s*\nImage=([^\r\n]+)', config.read_text(), re.M)
        return match[1] if match else 'Next'
    except OSError:
        return 'Next'


def screens_loop():
    global SCREENS
    bus = dbus.SessionBus()
    default_image = default_wallpaper()
    while True:
        try:
            result = subprocess.check_output(['kscreen-doctor', '-j'], timeout=3)
            outputs = sorted(json.loads(result)['outputs'], key=lambda screen: screen['priority'])
            screens = {}
            previous = previous_wallpapers(bus)
            for screen in outputs:
                if not screen['enabled'] or not screen['connected']:
                    continue
                scale = screen['scale']
                screens[screen['name']] = {
                    'x': screen['pos']['x'], 'y': screen['pos']['y'],
                    'width': round(screen['size']['width'] / scale),
                    'height': round(screen['size']['height'] / scale),
                    'primary': screen['priority'] == 1,
                }
                output = screens[screen['name']]
                geometry = tuple(output[key] for key in ('x', 'y', 'width', 'height'))
                image, fill = previous.get(geometry, ('', 2))
                output['previousImage'] = image_uri(image, *geometry[2:]) or image_uri(
                    default_image, *geometry[2:],
                )
                output['previousFill'] = fill
            SCREENS = screens
        except (OSError, KeyError, ValueError, subprocess.SubprocessError):
            pass
        time.sleep(5)


def audio_loop():
    global AUDIO
    size = 1024
    indices = [int(f'{i:010b}'[::-1], 2) for i in range(size)]
    window = [(0.5 - 0.5 * math.cos(2 * math.pi * i / (size - 1))) / size
              for i in indices]
    weights = []
    for span in (2 ** exponent for exponent in range(1, 11)):
        weights.append([complex(math.cos(-2 * math.pi * i / span),
                                math.sin(-2 * math.pi * i / span))
                        for i in range(span // 2)])
    bins = [max(1, min(size // 2 - 1, round(47 * (16000 / 47) ** (i / 63) * size / 48000)))
            for i in range(64)]

    def fft(samples, channel):
        data = [samples[index * 2 + channel] * coefficient
                for index, coefficient in zip(indices, window)]
        span = 2
        for stage in weights:
            half = span // 2
            for start in range(0, size, span):
                for offset, weight in enumerate(stage):
                    lo = start + offset
                    hi = lo + half
                    first = data[lo]
                    second = weight * data[hi]
                    data[lo] = first + second
                    data[hi] = first - second
            span *= 2
        return [round(min(4, abs(data[index]) * 12), 5) for index in bins]

    while True:
        ARM.wait()
        if MEDIA.get('state') != 'Playing':
            time.sleep(0.25)
            continue
        try:
            process = subprocess.Popen(
                ['parec', '--device=@DEFAULT_MONITOR@', '--raw', '--rate=48000',
                 '--format=float32le', '--channels=2', '--latency-msec=35'],
                stdout=subprocess.PIPE,
            )
            with process:
                try:
                    while ARM.is_set() and MEDIA.get('state') == 'Playing':
                        raw = process.stdout.read(size * 8)
                        if len(raw) != size * 8:
                            break
                        samples = array.array('f', raw)
                        AUDIO = (AUDIO[0] + 1, fft(samples, 0) + fft(samples, 1))
                finally:
                    if process.poll() is None:
                        process.terminate()
        except OSError:
            pass
        AUDIO = (AUDIO[0] + 1, [0] * 128)
        time.sleep(2)


def provider_target(value):
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme not in ('http', 'https') or parsed.netloc != parsed.hostname:
        return None
    paths = PROVIDERS.get(parsed.hostname, ())
    if parsed.path not in paths:
        if parsed.hostname != 'api.deezer.com' or not (
            parsed.path.startswith('/track/') and parsed.path[7:].isdigit()
        ):
            return None
    return parsed._replace(scheme='https', fragment='').geturl()


def provider_data(target, key=None):
    cache_key = (target, key)
    with PROVIDER_LOCK:
        stored = PROVIDER_CACHE.get(cache_key)
        if stored and time.monotonic() - stored[0] < 180:
            return stored[1]
        promise = PROVIDER_REQUESTS.get(cache_key)
        leader = promise is None
        if leader:
            promise = concurrent.futures.Future()
            PROVIDER_REQUESTS[cache_key] = promise
    if not leader:
        return promise.result(timeout=11)
    try:
        headers = {'User-Agent': 'KineticLyricsKDE/2.0'}
        if key:
            headers['Authorization'] = f'Bearer {key}'
        request = urllib.request.Request(target, headers=headers)
        with DIRECT.open(request, timeout=8) as response:
            data = response.read(4_000_001)
        if len(data) > 4_000_000:
            raise ValueError('Provider response too large')
        json.loads(data)
        with PROVIDER_LOCK:
            if len(PROVIDER_CACHE) >= 48:
                PROVIDER_CACHE.pop(next(iter(PROVIDER_CACHE)))
            PROVIDER_CACHE[cache_key] = (time.monotonic(), data)
        promise.set_result(data)
        return data
    except Exception as error:
        promise.set_exception(error)
        raise
    finally:
        with PROVIDER_LOCK:
            PROVIDER_REQUESTS.pop(cache_key, None)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_data(self, code, mime, data, cache='no-store'):
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cache-Control', cache)
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, data):
        self.send_data(200, 'application/json', json.dumps(data).encode())

    def do_GET(self):
        try:
            self.handle_get()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def handle_get(self):
        path = urllib.parse.urlsplit(self.path)
        if self.headers.get('Host') != '127.0.0.1:39373' or not path.path.startswith(BASE):
            self.send_error(404)
            return
        route = path.path[len(BASE):]
        args = urllib.parse.parse_qs(path.query)
        if route == 'wallpaper':
            try:
                source = (PROJECT / 'index.html').read_text(encoding='utf-8-sig')
            except FileNotFoundError:
                source = (ROOT / 'workshop-fallback.html').read_text(encoding='utf-8-sig')
            self.send_data(200, 'text/html; charset=utf-8', wallpaper_html(source).encode())
        elif route in ('adapter.js', 'wallpaper-extra.js'):
            self.send_data(200, 'text/javascript; charset=utf-8', (ROOT / route).read_bytes())
        elif route == 'wallpaper-extra.css':
            self.send_data(200, 'text/css; charset=utf-8', (ROOT / route).read_bytes())
        elif route == 'spicy':
            self.spicy(args.get('id', [''])[0])
        elif route == 'playback':
            media = MEDIA
            _, style = LIBRARY.record(media)
            self.send_json({'playing': media.get('state') == 'Playing', 'style': style,
                            'fullscreen': fullscreen.OUTPUTS, 'fullscreenReady': fullscreen.READY})
        elif route == 'library':
            media = MEDIA
            key, album = track_keys(media)
            lyrics, _ = LIBRARY.record(media)
            self.send_json({'track': key, 'canAlbum': bool(album),
                            'title': (media.get('track') or [''])[0],
                            'imported': lyrics['label'] if lyrics else ''})
        elif route == 'local-lyrics':
            media = MEDIA
            key, _ = track_keys(media)
            lyrics, _ = LIBRARY.record(media)
            if args.get('track') == [key] and lyrics:
                self.send_json(lyrics)
            else:
                self.send_error(404)
        elif route == 'screens':
            self.send_json(SCREENS)
        elif route == 'art' and ART and args.get('url') == [ART[0]]:
            self.send_data(200, ART[1], ART[2], 'private, max-age=86400')
        elif route == 'stream':
            self.stream()
        elif route == 'render':
            tag = args.get('screen', [''])[0][:80]
            if tag:
                RENDERS[tag] = (time.monotonic(),
                                {key: values[0][:80] for key, values in args.items()})
            self.send_json(True)
        elif route == 'health':
            current_audio = AUDIO
            self.send_json({
                'state': MEDIA.get('state'), 'position': MEDIA.get('position'),
                'fullscreen': fullscreen.OUTPUTS, 'fullscreenReady': fullscreen.READY,
                'cover': MEDIA.get('cover'), 'audio_frames': current_audio[0],
                'audio_peak': max(current_audio[1]), 'screens': SCREENS,
                'renders': {tag: value for tag, (timestamp, value) in RENDERS.copy().items()
                            if time.monotonic() - timestamp <= 12},
            })
        elif route == 'provider':
            self.provider(args.get('url', [''])[0])
        else:
            self.send_error(404)

    def do_POST(self):
        if (self.path != BASE + 'library' or self.headers.get('Host') != '127.0.0.1:39373'
            or self.headers.get('Content-Type', '').partition(';')[0] != 'application/json'):
            self.send_error(404)
            return
        try:
            count = int(self.headers.get('Content-Length', 0))
            if not 0 < count <= 12 * 1024:
                self.send_error(400)
                return
            request = json.loads(self.rfile.read(count))
            if not isinstance(request, dict):
                self.send_error(400)
                return
            LIBRARY.change(request.get('action'), MEDIA, request)
            self.send_json({'ok': True})
        except (OSError, ValueError, TypeError, ArithmeticError, SyntaxError, RecursionError) as error:
            self.send_json({'ok': False, 'error': str(error)})

    def spicy(self, track_id):
        # The local endpoint only looks up the current track. The key stays in the user service.
        if not re.fullmatch(r'[A-Za-z0-9]{22}', track_id) or track_id != MEDIA.get('spotify_id'):
            self.send_error(404)
            return
        try:
            key = (ROOT / 'spicy-key').read_text().strip()
        except OSError:
            self.send_error(503)
            return
        if not re.fullmatch(r'sl_pk_[A-Za-z0-9_-]+', key):
            self.send_error(503)
            return
        try:
            data = provider_data('https://api.spicylyrics.org/v1/lyrics/' + track_id, key)
            self.send_data(200, 'application/json; charset=utf-8', data)
        except urllib.error.HTTPError as error:
            self.send_error(error.code)
        except (OSError, ValueError):
            self.send_error(502)

    def provider(self, value):
        try:
            target = provider_target(value)
            if not target:
                self.send_error(403)
                return
            data = provider_data(target)
            self.send_data(200, 'application/json; charset=utf-8', data)
        except urllib.error.HTTPError as error:
            self.send_error(error.code)
        except (OSError, ValueError):
            self.send_error(502)

    def stream(self):
        global STREAMS
        with STREAM_LOCK:
            STREAMS += 1
            ARM.set()
        try:
            self.send_stream()
        finally:
            with STREAM_LOCK:
                STREAMS -= 1
                if STREAMS == 0:
                    ARM.clear()

    def send_stream(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        last_media = None
        last_audio = 0
        while True:
            current_media = MEDIA
            key, _ = track_keys(current_media)
            lyrics, _ = LIBRARY.record(current_media)
            if key:
                current_media = {**current_media, 'track_key': key,
                                 'local_revision': lyrics['revision'] if lyrics else ''}
            current_audio = AUDIO
            event = {}
            if current_media != last_media:
                event['media'] = current_media
                last_media = current_media
            if current_audio[0] != last_audio:
                event['audio'] = current_audio[1]
                last_audio = current_audio[0]
            line = 'data: ' + json.dumps(event, separators=(',', ':')) if event else ': waiting'
            self.wfile.write((line + '\n\n').encode())
            self.wfile.flush()
            time.sleep(1 / 28)


if __name__ == '__main__':
    os.umask(0o077)
    threading.Thread(target=fullscreen.run, args=(ROOT,), daemon=True).start()
    for worker in (media_loop, screens_loop, audio_loop):
        threading.Thread(target=worker, daemon=True).start()
    with ThreadingHTTPServer(('127.0.0.1', 39373), Handler) as server:
        server.serve_forever()
