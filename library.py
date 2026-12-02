"""Private per-user lyric imports and style presets."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import threading
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

STYLE_FIELDS = frozenset('''
preset layout transition chaos choreo carry camera camamount bgmode bgcolor dim autoaccent
accent invert reactivity lighting flashes wordglow moodon letterreveal steadyball spotlightglide annotations
'''.split())
LINE_TAG = re.compile(r'\[(\d{1,4}):(\d{2}(?:\.\d+)?)\]')
LIMIT = 512 * 1024


def track_keys(media):
    if not media.get('track'):
        return '', ''
    title, artist, album = media['track']
    def identity(parts):
        normalized = [value.strip().casefold() for value in parts]
        return hashlib.sha256(json.dumps(normalized, ensure_ascii=False).encode()).hexdigest()
    return (media.get('spotify_id') or identity([title, artist, album]),
            identity([artist, album]) if album else '')


def read_lrc(text):
    if not any(LINE_TAG.search(line) and LINE_TAG.sub('', line).strip() for line in text.splitlines()):
        raise ValueError('LRC: no timestamped lines found.')
    offset = re.search(r'^\s*\[offset:([+-]?\d+)\]', text, re.M | re.I)
    return {'lrc': text, 'offset': int(offset[1]) / 1000 if offset else 0}


def read_ttml(text):
    if re.search(r'<!DOCTYPE|<!ENTITY', text, re.I):
        raise ValueError('TTML: XML document type declarations are unsupported.')
    root = ElementTree.fromstring(text)
    fps = float(root.attrib.get('{http://www.w3.org/ns/ttml#parameter}frameRate', 30))
    tick = float(root.attrib.get('{http://www.w3.org/ns/ttml#parameter}tickRate', 1))

    def seconds(value):
        if not value:
            return None
        clock = re.fullmatch(r'(?:(\d+):)?(\d{1,3}):(\d{2}(?:\.\d+)?)(?::(\d+)(?:\.(\d+))?)?', value)
        if clock:
            h, m, s, f, sub = clock.groups()
            return int(h or 0) * 3600 + int(m) * 60 + float(s) + (float((f or '0') + '.' + (sub or '0')) / fps)
        metric = re.fullmatch(r'(\d+(?:\.\d+)?)(ms|h|m|s|f|t)', value)
        if metric:
            return float(metric[1]) * {'ms':.001, 'h':3600, 'm':60, 's':1, 'f':1/fps, 't':1/tick}[metric[2]]
        return None

    def attribute(node, name):
        return next((value for key, value in node.attrib.items()
                     if key.rsplit('}',1)[-1] == name), '')

    def is_translation(node):
        return attribute(node, 'role') in ('translation', 'x-translation', 'x-trans')

    def content(node):
        return (node.text or '') + ''.join(
            ('' if is_translation(child) else content(child)) + (child.tail or '')
            for child in node
        )

    def bounds(node, base, enclosing_end):
        start = base + (seconds(node.get('begin')) or 0)
        end = seconds(node.get('end'))
        duration = seconds(node.get('dur'))
        ceiling = base + end if end is not None else (start + duration if duration is not None else enclosing_end)
        return start, min(ceiling, enclosing_end)

    def syllables(node, node_start, node_end):
        for child in node:
            if is_translation(child):
                continue
            start, end = bounds(child, node_start, node_end)
            if child.get('begin') and not any(grandchild.get('begin') for grandchild in child):
                lyric = content(child)
                if lyric.strip() and start <= end:
                    suffix = child.tail or ''
                    yield {'Text': lyric, 'StartTime': start,
                           'EndTime': min(end, start + 5),
                           'IsPartOfWord': not bool(re.search(r'^\s', suffix))
                                           and not lyric.endswith(' ')}
            else:
                yield from syllables(child, start, end)

    def paragraphs(node, base=0, enclosing_end=36000):
        start, end = bounds(node, base, enclosing_end)
        if node.tag.rsplit('}',1)[-1] == 'p':
            if not node.get('begin') or start > end:
                return
            lyric = ' '.join(content(node).split())
            if not lyric:
                return
            translation = ' '.join(''.join(child.itertext()).strip()
                                   for child in node.iter() if is_translation(child)).strip()
            timings = [time for child in node if not is_translation(child)
                       if (time := seconds(child.get('begin'))) is not None]
            absolute = (start > 0 and timings and min(timings) >= start - .01 and
                        max(timings) <= end and
                        (abs(min(timings) - start) < .15 or max(timings) > end - start))
            parts = list(syllables(node, 0 if absolute else start, end))
            vocal = {'StartTime': start, 'TranslatedText': translation}
            if parts and ''.join(re.sub(r'\s','', part['Text']) for part in parts) == re.sub(r'\s','',lyric):
                vocal['Syllables'] = parts
            else:
                vocal['Text'] = lyric
            yield {'Type':'Vocal','Lead':vocal}
            return
        cursor = start
        for child in node:
            yield from paragraphs(child, cursor if node.get('timeContainer') == 'seq' else start, end)
            if node.get('timeContainer') == 'seq':
                _, cursor = bounds(child, cursor, end)

    lines = list(paragraphs(root))
    if not lines:
        raise ValueError('TTML: no timestamped lines found.')
    return {'body': {'Type': 'Syllable', 'Content': lines}}


class Library:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        try:
            self.data = json.loads(path.read_text())
        except (OSError, ValueError):
            self.data = {}

    def record(self, media):
        track, album = track_keys(media)
        with self.lock:
            data = self.data
            lyrics = data.get('lyrics', {}).get(track)
            presets = data.get('presets', {})
            style = presets.get('track:' + track) or presets.get('album:' + album) or {}
            migrated = {key: value for key, value in style.items() if key in STYLE_FIELDS}
            if style.get('karaoke') is True:
                migrated['letterreveal'] = True
            return lyrics, migrated

    def change(self, action, media, request):
        track, album = track_keys(media)
        if not track or request.get('track') != track:
            raise ValueError('The track changed. Try again for the current track.')
        if action == 'import':
            parsed = urlsplit(request.get('file', ''))
            if parsed.scheme != 'file' or parsed.netloc:
                raise ValueError('Choose a local LRC or TTML file.')
            source = Path(unquote(parsed.path))
            reader = {'.lrc':read_lrc, '.ttml':read_ttml}.get(source.suffix.lower())
            if not reader or not source.is_file() or source.stat().st_size > LIMIT:
                raise ValueError('Choose an LRC or TTML file smaller than 512 KB.')
            payload = reader(source.read_text(encoding='utf-8-sig'))
            payload['label'] = source.name
            payload['revision'] = hashlib.sha256(json.dumps(payload).encode()).hexdigest()[:16]
        elif action in ('save-style', 'remove-style'):
            scope = request.get('scope')
            key = {'track':track, 'album':album}.get(scope)
            if not key:
                raise ValueError('This track does not have the selected preset scope.')
            key = scope + ':' + key
            style = request.get('style', {})
            if not isinstance(style, dict):
                raise ValueError('Invalid preset.')
            payload = {field:value for field,value in style.items() if field in STYLE_FIELDS
                       and isinstance(value,(bool,int,float,str)) and len(str(value)) <= 100}
        elif action != 'remove-lyrics':
            raise ValueError('Unknown action.')
        with self.lock:
            updated = {key:dict(value) for key,value in self.data.items()}
            if action in ('import','remove-lyrics'):
                group = updated.setdefault('lyrics', {})
                if action == 'import':
                    group[track] = payload
                else:
                    group.pop(track,None)
            else:
                group = updated.setdefault('presets', {})
                if action == 'save-style':
                    group[key] = payload
                else:
                    group.pop(key,None)
            fd, temporary = tempfile.mkstemp(dir=self.path.parent)
            try:
                with os.fdopen(fd,'w') as stream:
                    json.dump(updated,stream,ensure_ascii=False)
                os.replace(temporary,self.path)
            finally:
                Path(temporary).unlink(missing_ok=True)
            self.data = updated
