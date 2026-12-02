import QtQuick
import QtWebEngine
import org.kde.plasma.plasmoid
import "settings.js" as Settings

WallpaperItem {
    id: root
    readonly property string connector: Screen.name
    readonly property var options: Settings.options(configuration.Options)
    property var outputs: ({})
    property bool playing: false
    property var trackStyle: ({})
    property var fullscreenScreens: []
    readonly property bool covered: options.pausefullscreen && fullscreenScreens.includes(connector)
    property bool loaded: false
    readonly property bool showKinetic: !covered && (playing || !options.restoreonpause)
    readonly property var activeOutput: outputs[connector]
    readonly property bool spanning: options.layoutmode === "multi" && !!activeOutput && Object.keys(outputs).length > 1
    readonly property var bounds: Settings.bounds(outputs)

    function pushOptions() {
        if (!loaded || !renderer.item)
            return
        const props = Settings.payload(Object.assign({}, options, trackStyle), outputs, connector)
        renderer.item.runJavaScript("window.wallpaperPropertyListener?.applyUserProperties(" + JSON.stringify(props) + ")")
    }

    function fetchState(route, complete) {
        const request = new XMLHttpRequest()
        request.open("GET", Settings.base + route)
        request.onreadystatechange = function() {
            if (request.readyState !== XMLHttpRequest.DONE)
                return
            complete(request.status === 200 ? JSON.parse(request.responseText) : null)
        }
        request.send()
    }

    onOptionsChanged: pushOptions()
    onTrackStyleChanged: pushOptions()
    onConnectorChanged: pushOptions()
    onOutputsChanged: pushOptions()
    onShowKineticChanged: {
        if (!showKinetic)
            retry.stop()
    }

    Rectangle {
        anchors.fill: parent
        color: "#101019"
        clip: true

        Text {
            anchors.centerIn: parent
            width: Math.min(parent.width * .76, 550)
            visible: !Settings.base
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            color: "#e5e3ee"
            font.pixelSize: 17
            text: qsTr("Kinetic Lyrics by Il-Kikkinu. Run install.sh from the adapter source to connect your Workshop copy.")
        }

        Image {
            anchors.fill: parent
            source: root.options.idleimage || root.activeOutput?.previousImage || ""
            asynchronous: true
            autoTransform: true
            fillMode: root.options.idleimage ? Image.PreserveAspectCrop :
                Number(root.activeOutput?.previousFill ?? Image.PreserveAspectCrop)
            sourceSize.width: Math.max(1, Math.ceil(width * Screen.devicePixelRatio))
            sourceSize.height: Math.max(1, Math.ceil(height * Screen.devicePixelRatio))
        }

        Loader {
            id: renderer
            active: root.showKinetic || opacity > 0
            opacity: root.showKinetic && root.loaded ? 1 : 0
            Behavior on opacity {
                NumberAnimation { duration: 650; easing.type: Easing.InOutCubic }
            }
            onActiveChanged: {
                if (!active) {
                    root.loaded = false
                }
            }
            x: root.spanning ? root.bounds.left - root.activeOutput.x : 0
            y: root.spanning ? root.bounds.top - root.activeOutput.y : 0
            width: root.spanning ? root.bounds.width : root.width
            height: root.spanning ? root.bounds.height : root.height

            sourceComponent: WebEngineView {
                backgroundColor: "#101019"
                url: Settings.base + "wallpaper?screen=" + encodeURIComponent(root.connector)
                settings.javascriptCanOpenWindows: false
                settings.localContentCanAccessFileUrls: false
                settings.showScrollBars: false
                onLoadingChanged: function(info) {
                    root.loaded = info.status === WebEngineView.LoadSucceededStatus
                    if (root.loaded)
                        root.pushOptions()
                    if (info.status === WebEngineView.LoadFailedStatus)
                        retry.restart()
                }
                onNavigationRequested: function(request) {
                    const url = request.url.toString()
                    if (url.startsWith(Settings.base))
                        return
                    request.reject()
                    if (request.navigationType === WebEngineNavigationRequest.LinkClickedNavigation
                        && /^https:\/\/spicylyrics\.org\/uid\/[A-Za-z0-9_-]+\/?$/.test(url))
                        Qt.openUrlExternally(request.url)
                }
                onRenderProcessTerminated: retry.restart()
            }
        }
    }

    Timer {
        id: retry
        interval: 1800
        onTriggered: renderer.item?.reload()
    }
    Timer {
        interval: 600
        repeat: true
        running: !!Settings.base
        triggeredOnStart: true
        onTriggered: root.fetchState("playback", state => {
            root.playing = state?.playing ?? false
            const outputs = state?.fullscreen || []
            if (JSON.stringify(root.fullscreenScreens) !== JSON.stringify(outputs))
                root.fullscreenScreens = outputs
            const style = state?.style || ({})
            if (JSON.stringify(root.trackStyle) !== JSON.stringify(style))
                root.trackStyle = style
        })
    }
    Timer {
        interval: 5000
        repeat: true
        running: !!Settings.base
        triggeredOnStart: true
        onTriggered: root.fetchState("screens", state => {
            if (state && JSON.stringify(root.outputs) !== JSON.stringify(state))
                root.outputs = state
        })
    }
}
