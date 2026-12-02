import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import org.kde.kquickcontrols as KQuickControls
import "settings.js" as Settings

ColumnLayout {
    id: root
    property string cfg_Options: "{}"
    property string cfg_OptionsDefault: "{}"
    readonly property var values: Settings.options(cfg_Options)
    readonly property var categories: Settings.properties.filter(field => field.type === "group")
    signal configurationChanged()

    property var configDialog
    property var wallpaperConfiguration
    property var parentLayout
    spacing: 6

    Controls.Label {
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        visible: !Settings.base
        text: qsTr("Run install.sh from the adapter source, or use the standalone package for an installation without Steam.")
    }

    property var trackInfo: ({})
    property string libraryMessage: ""
    property bool libraryBusy: false

    function refreshTrack() {
        const request = new XMLHttpRequest()
        request.open("GET", Settings.base + "library")
        request.onreadystatechange = function() {
            if (root && request.readyState === XMLHttpRequest.DONE)
                root.trackInfo = request.status === 200 ? JSON.parse(request.responseText) : ({})
        }
        request.send()
    }

    function libraryAction(action, scope, file, track) {
        const request = new XMLHttpRequest()
        request.open("POST", Settings.base + "library")
        request.setRequestHeader("Content-Type", "application/json")
        libraryBusy = true
        request.onreadystatechange = function() {
            if (!root || request.readyState !== XMLHttpRequest.DONE)
                return
            root.libraryBusy = false
            const result = request.status === 200 ? JSON.parse(request.responseText) : ({})
            root.libraryMessage = result.ok ? "Done" : (result.error || "Wallpaper service is unavailable")
            root.refreshTrack()
        }
        const values = Object.assign({}, root.values)
        delete values.lastfmkey
        request.send(JSON.stringify({action, scope, file, track, style: values}))
    }

    Timer {
        interval: 1800
        repeat: true
        running: !!Settings.base && root.visible
        onTriggered: root.refreshTrack()
    }

    Component {
        id: libraryControls
        ColumnLayout {
        Layout.fillWidth: true

        Controls.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: root.trackInfo.title || "Play a song in Spotify"
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: !!root.trackInfo.imported
            wrapMode: Text.Wrap
            text: "Local lyrics: " + (root.trackInfo.imported || "")
        }
        RowLayout {
            Controls.Button {
                text: "Import LRC or TTML"
                enabled: !!root.trackInfo.track && !root.libraryBusy
                onClicked: {
                    lyricsFile.track = root.trackInfo.track
                    lyricsFile.open()
                }
            }
            Controls.Button {
                text: "Remove local lyrics"
                visible: !!root.trackInfo.imported
                enabled: !root.libraryBusy
                onClicked: root.libraryAction("remove-lyrics", "", "", root.trackInfo.track)
            }
        }
        RowLayout {
            Controls.ComboBox {
                id: presetScope
                readonly property string scope: currentIndex === 1 ? "album" : "track"
                model: ["For this track", "For this album"]
            }
            Controls.Button {
                text: "Save current style"
                enabled: !!root.trackInfo.track && !root.libraryBusy
                         && (presetScope.scope !== "album" || !!root.trackInfo.canAlbum)
                onClicked: root.libraryAction("save-style", presetScope.scope, "", root.trackInfo.track)
            }
            Controls.Button {
                text: "Remove preset"
                enabled: !!root.trackInfo.track && !root.libraryBusy
                         && (presetScope.scope !== "album" || !!root.trackInfo.canAlbum)
                onClicked: root.libraryAction("remove-style", presetScope.scope, "", root.trackInfo.track)
            }
        }
        Controls.Label {
            Layout.fillWidth: true
            visible: !!root.libraryMessage
            wrapMode: Text.Wrap
            text: root.libraryMessage
        }
        FileDialog {
            id: lyricsFile
            property string track: ""
            title: "Lyrics for this track"
            nameFilters: ["Timed lyrics (*.lrc *.ttml)"]
            onAccepted: root.libraryAction("import", "", selectedFile.toString(), track)
        }
    }
    }

    function change(key, value) {
        const next = Settings.overrides(cfg_Options)
        next[key] = value
        cfg_Options = JSON.stringify(next)
        configurationChanged()
    }

    Repeater {
        model: Settings.properties
        delegate: Loader {
            id: row
            required property var modelData
            readonly property var field: modelData
            readonly property var value: root.values[field.key]
            Layout.fillWidth: true
            Layout.fillHeight: false
            visible: Settings.show(field, root.values)
            active: visible
            sourceComponent: field.key === "g_library" ? librarySection :
                             field.type === "group" ? heading : controls

            Component {
                id: heading
                Controls.Label {
                    text: row.field.text
                    font.bold: true
                    topPadding: 16
                    bottomPadding: 2
                    Accessible.role: Accessible.Heading
                }
            }

            Component {
                id: librarySection
                ColumnLayout {
                    Controls.Label {
                        text: row.field.text
                        font.bold: true
                        topPadding: 16
                        bottomPadding: 2
                        Accessible.role: Accessible.Heading
                    }
                    Loader {
                        Layout.fillWidth: true
                        sourceComponent: libraryControls
                    }
                }
            }

            Component {
                id: controls
                RowLayout {
                    spacing: 14
                    Controls.Label {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 265
                        wrapMode: Text.Wrap
                        text: row.field.text
                        Controls.ToolTip.visible: labelMouse.containsMouse && row.field.key === "spicy"
                        Controls.ToolTip.text: "Uses a local Spicy Lyrics API key; other providers are the fallback."
                        MouseArea { id: labelMouse; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                    }
                    Loader {
                        Layout.preferredWidth: Math.max(130, Math.min(380, root.width * .48))
                        sourceComponent: ({
                            bool: checkControl, combo: comboControl, slider: sliderControl,
                            color: colorControl, textinput: textControl, image: imageControl
                        })[row.field.type]
                    }
                }
            }
            Component {
                id: checkControl
                Controls.CheckBox {
                    checked: !!row.value
                    onToggled: root.change(row.field.key, checked)
                }
            }
            Component {
                id: comboControl
                Controls.ComboBox {
                    model: row.field.options
                    textRole: "label"
                    valueRole: "value"
                    currentIndex: row.field.options.findIndex(item => item.value === row.value)
                    popup.width: Math.max(width, Math.min(560, implicitContentWidth + 44))
                    onActivated: root.change(row.field.key, currentValue)
                }
            }
            Component {
                id: sliderControl
                RowLayout {
                    Controls.Slider {
                        id: slider
                        Layout.fillWidth: true
                        from: row.field.min
                        to: row.field.max
                        stepSize: row.field.step ?? (row.field.fraction ? 0.1 : 1)
                        value: Number(row.value)
                        onMoved: root.change(row.field.key, value)
                    }
                    Controls.Label {
                        Layout.minimumWidth: 42
                        text: Number(slider.value).toFixed(row.field.fraction ? 1 : 0)
                    }
                }
            }
            Component {
                id: colorControl
                KQuickControls.ColorButton {
                    color: Settings.parseColor(row.value)
                    onColorChanged: {
                        const next = Settings.colorString(color)
                        if (next !== Settings.colorString(Settings.parseColor(row.value)))
                            root.change(row.field.key, next)
                    }
                }
            }
            Component {
                id: imageControl
                RowLayout {
                    Controls.Button {
                        Layout.fillWidth: true
                        text: "Choose…"
                        onClicked: picker.open()
                    }
                    Controls.ToolButton {
                        icon.name: "edit-clear"
                        visible: !!row.value
                        text: "Clear"
                        onClicked: root.change(row.field.key, "")
                    }
                    FileDialog {
                        id: picker
                        title: "Idle wallpaper"
                        nameFilters: ["Images (*.jpg *.jpeg *.png *.webp *.avif *.svg *.gif)"]
                        onAccepted: root.change(row.field.key, selectedFile.toString())
                    }
                }
            }
            Component {
                id: textControl
                Controls.TextField {
                    text: String(row.value)
                    placeholderText: row.field.key === "monitors" ? "Use Plasma screen arrangement" : ""
                    echoMode: row.field.key === "lastfmkey" ? TextInput.Password : TextInput.Normal
                    onEditingFinished: root.change(row.field.key, text)
                }
            }
        }
    }
}
