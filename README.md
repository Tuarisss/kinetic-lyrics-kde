# Kinetic Lyrics for KDE Plasma

Animated Spotify lyrics on the KDE Plasma desktop. This independent adapter bundles the original Kinetic Lyrics web wallpaper and preview by **Il-Kikkinu**, with permission to redistribute them. Steam, Wallpaper Engine and Spicetify are unnecessary.

![Letter-by-letter lyrics and animated transitions on the Plasma desktop](docs/demo.gif)

Original wallpaper and preview by **Il-Kikkinu**. [Original preview](workshop/preview.gif).

## Features

- Letter-by-letter lyric reveal with a mix of original and added transitions.
- Adjustable track card, screen-safe annotations, and separate controls for moving light, pulsing, and text glow.
- Monitor roles for the animated scene, portrait lyric feed, translation when the source provides it, or cover with progress.
- Local LRC and TTML imports, per-track styles and album presets.
- A smooth return to the previous wallpaper on Spotify pause or stop.

## Install on Arch Linux with Plasma 6

Install the runtime dependencies:

```bash
sudo pacman -Syu --needed python-dbus qt6-webengine qt6-webchannel qt6-tools kpackage kdeclarative libpulse
```

Open a terminal in the extracted or cloned repository and run as your desktop user:

```bash
bash install.sh
```

Select **Kinetic Lyrics** in Plasma's wallpaper settings, then play a track in desktop Spotify. The installer copies the bundled wallpaper into your user data and enables the local service. Keep the original account in the normal Spotify client. The adapter only needs the track information exposed through MPRIS.

For the version installed through KDE Store, run the one-time setup command shown in the wallpaper settings.

## Update an existing installation

### KDE Store or a downloaded wallpaper package

Open Plasma's wallpaper settings and use **Get New Plugins…** to update Kinetic Lyrics. For a manual update, download the latest bundled archive and run this command from the directory containing it:

```bash
kpackagetool6 --type Plasma/Wallpaper --upgrade ./kinetic-lyrics-kde-store-1.6.4-bundled.tar.gz
```

Run the setup script again as your desktop user. It updates the local lyrics service.

```bash
bash "${XDG_DATA_HOME:-$HOME/.local/share}/plasma/wallpapers/local.kineticlyrics/contents/setup/install.sh"
```

In Plasma's wallpaper settings, switch to **Image** and click **Apply**, then switch back to **Kinetic Lyrics** and click **Apply**. Repeat on each screen using the plugin. This reloads the updated page if it was already open.

### GitHub source checkout

From the repository directory, update the checkout and rerun the installer as your desktop user:

```bash
git pull --ff-only
bash install.sh
```

If you extracted a source archive, extract the new version and run `bash install.sh` from its directory instead. In Plasma's wallpaper settings, switch to **Image** and click **Apply**, then switch back to **Kinetic Lyrics** and click **Apply**. Repeat on each screen using the plugin. This reloads the updated page if it was already open.

## Settings and privacy

Open **Lyrics and sync** to change the reveal mode or offset. Use **Local lyrics and presets** to import a timed file or save a style for the current song or album. The adapter tries a local import before looking online. Optional Spicy Lyrics support needs a separate API key. [Spicy Lyrics developer documentation](https://developers.spicylyrics.org/docs/keys)

The renderer and audio spectrum run locally. Online lyrics providers receive the metadata needed to match a song. User settings, presets, imported lyrics, and any API keys stay outside this repository.

## Credits and rights

- **Il-Kikkinu** created the original wallpaper, its typography engine, and the preview. [Original Steam Workshop item](https://steamcommunity.com/sharedfiles/filedetails/?id=3837239839)
- The Plasma adapter is an independent integration. Bundled Workshop files remain separate from any license selected for the adapter code.
