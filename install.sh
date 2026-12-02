#!/usr/bin/env bash
set -euo pipefail

umask 077
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
data_home=${XDG_DATA_HOME:-"$HOME/.local/share"}
config_home=${XDG_CONFIG_HOME:-"$HOME/.config"}
app="$data_home/kinetic-lyrics-kde"
unit_dir="$config_home/systemd/user"

if (( $# > 1 || EUID == 0 )); then
    printf '%s\n' 'Usage as your desktop user: bash install.sh [Workshop item directory]' >&2
    exit 2
fi

if (( $# == 1 )); then
    project=$1
elif [[ -f "$src/workshop/index.html" && -f "$src/workshop/project.json" ]]; then
    project="$src/workshop"
else
    item=steamapps/workshop/content/431960/3837239839
    for library in "$data_home/Steam" "$HOME/.steam/steam" \
                   "$HOME/.var/app/com.valvesoftware.Steam/.local/share/Steam"; do
        if [[ -f "$library/$item/index.html" && -f "$library/$item/project.json" ]]; then
            project="$library/$item"
            break
        fi
    done
fi
if [[ ! -f "${project:-}/index.html" || ! -f "${project:-}/project.json" ]]; then
    printf '%s\n' 'The Kinetic Lyrics files are missing. Unpack the whole archive or pass a folder containing index.html and project.json.' >&2
    exit 1
fi
project=$(cd -- "$project" && pwd -P)

for command in python kpackagetool6 kscreen-doctor parec systemctl; do
    command -v "$command" >/dev/null || {
        printf 'Missing dependency: %s\n' "$command" >&2
        exit 1
    }
done
python -c 'import dbus; from gi.repository import GLib'

stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
cp -R -- "$src/plasma" "$stage/plasma"
install -d -m 700 -- "$app"
install -d -- "$unit_dir"

python - "$src" "$app" "$stage" "$project" <<'PY'
import json
import secrets
import sys
from pathlib import Path

src, app, stage, project = map(Path, sys.argv[1:])
manifest = json.loads((project / 'project.json').read_text(encoding='utf-8-sig'))
if str(manifest.get('workshopid')) != '3837239839' or manifest.get('file') != 'index.html':
    raise SystemExit('The selected Workshop folder is not the Kinetic Lyrics web project.')
if project == src / 'workshop':
    installed_project = app / 'workshop'
    installed_project.mkdir(mode=0o700, exist_ok=True)
    for name in ('index.html', 'project.json'):
        (installed_project / name).write_bytes((project / name).read_bytes())
    project = installed_project
properties = manifest['general']['properties']
properties['transition']['value'] = 'mixed'
properties['transition']['options'].extend([
    {'label': 'New transitions only', 'value': 'kde-mixed'},
    *json.loads((src / 'kde-transitions.json').read_text()),
])
properties['layoutmode']['value'] = 'single'
properties['role']['value'] = 'auto'
properties['role']['options'].extend([
    {'label': 'Lyrics and translation when available', 'value': 'translation'},
    {'label': 'Cover and progress only', 'value': 'cover'},
])
properties['role']['options'].insert(
    0, {'label': 'Auto by screen orientation', 'value': 'auto'})
schema = json.loads((src / 'kde-fields.json').read_text())
properties.update(schema['extra'])
# This generic Wallpaper Engine property is unused by the original page.
properties.pop('schemecolor', None)
fields = []
group = ''
for key, field in sorted(properties.items(), key=lambda entry: entry[1]['order']):
    if field['type'] == 'group':
        group = key
    fields.append({'key': key, **field, 'group': group,
                   'text': schema['labels'].get(key, field['text'])})
defaults = {key: field['value'] for key, field in properties.items() if 'value' in field}
token_path = app / 'token'
if not token_path.exists():
    with token_path.open('x') as file:
        file.write(secrets.token_urlsafe(27) + '\n')
token_path.chmod(0o600)
base = 'http://127.0.0.1:39373/' + token_path.read_text().strip() + '/'
generated = stage / 'plasma/contents/ui/settings.js'
with generated.open('w') as file:
    file.write('.pragma library\n')
    for key, value in (('base', base), ('properties', fields), ('defaults', defaults)):
        file.write(f'var {key} = {json.dumps(value, ensure_ascii=False)};\n')
    file.write((src / 'settings-base.js').read_text())

def systemd_arg(path):
    return json.dumps(str(path).replace('%', '%%'), ensure_ascii=False)

(stage / 'kinetic-lyrics-kde.service').write_text(f'''[Unit]
Description=Kinetic Lyrics for Plasma media and audio integration
PartOf=graphical-session.target

[Service]
Type=simple
ExecStart=:/usr/bin/python {systemd_arg(app / 'bridge.py')} {systemd_arg(project)}
Restart=on-failure
RestartSec=2s
NoNewPrivileges=yes
UMask=0077

[Install]
WantedBy=graphical-session.target
''')
PY

install -m 600 -- "$src/"{bridge.py,adapter.js,render.py,wallpaper-extra.js,wallpaper-extra.css,library.py,fullscreen.py,kwin-fullscreen.js} "$app/"
install -m 600 -- "$project/index.html" "$app/workshop-fallback.html"
install -m 644 -- "$stage/kinetic-lyrics-kde.service" "$unit_dir/"

if [[ -d "$data_home/plasma/wallpapers/local.kineticlyrics" ]]; then
    kpackagetool6 --type Plasma/Wallpaper --upgrade "$stage/plasma"
else
    kpackagetool6 --type Plasma/Wallpaper --install "$stage/plasma"
fi
systemctl --user daemon-reload
systemctl --user enable kinetic-lyrics-kde.service
systemctl --user restart kinetic-lyrics-kde.service
systemctl --user is-active kinetic-lyrics-kde.service
