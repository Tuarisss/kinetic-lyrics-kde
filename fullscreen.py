"""Listen for window state from the local KWin script."""
import json
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

SERVICE = 'org.kde.KineticLyrics'
INTERFACE = SERVICE + '.Playback'
PLUGIN = 'local.kineticlyrics.fullscreen'
OUTPUTS = []
READY = False


class Fullscreen(dbus.service.Object):
    def __init__(self, bus, name):
        super().__init__(name, '/Playback')
        self.bus = bus

    @dbus.service.method(INTERFACE, in_signature='s', sender_keyword='sender')
    def SetFullscreen(self, serialized, sender=None):
        global OUTPUTS, READY
        if sender != self.bus.get_name_owner('org.kde.KWin'):
            return
        decoded = json.loads(serialized)
        if isinstance(decoded, list):
            OUTPUTS = [value for value in decoded if isinstance(value, str) and len(value) < 70]
            READY = True


def run(root):
    loop = DBusGMainLoop()
    bus = dbus.SessionBus(private=True, mainloop=loop)
    name = dbus.service.BusName(SERVICE, bus)
    listener = Fullscreen(bus, name)
    def start():
        global OUTPUTS, READY
        OUTPUTS, READY = [], False
        try:
            scripting = dbus.Interface(bus.get_object('org.kde.KWin', '/Scripting'),
                                       'org.kde.kwin.Scripting')
            if scripting.isScriptLoaded(PLUGIN, timeout=2):
                scripting.unloadScript(PLUGIN, timeout=2)
            script = bus.call_blocking('org.kde.KWin', '/Scripting', 'org.kde.kwin.Scripting',
                                       'loadScript', 'ss', (str(root / 'kwin-fullscreen.js'), PLUGIN),
                                       timeout=2)
            if script >= 0:
                scripting.start(timeout=2)
        except dbus.DBusException as error:
            print(f'Kinetic Lyrics KWin integration: {error}', flush=True)
        return False

    def owner_changed(_, old, new):
        global OUTPUTS, READY
        if new:
            GLib.idle_add(start)
        elif old:
            OUTPUTS, READY = [], False

    bus.add_signal_receiver(owner_changed, signal_name='NameOwnerChanged',
                            dbus_interface='org.freedesktop.DBus', arg0='org.kde.KWin')
    GLib.idle_add(start)
    GLib.MainLoop().run()
    return listener
