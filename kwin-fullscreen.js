const watched = new WeakSet();

function reportFullscreen() {
    const covered = new Set();
    if (!workspace.showingDesktop) {
        for (const window of workspace.windowList()) {
            const output = window.output;
            if (!output || !window.fullScreen || window.minimized ||
                (window.activities.length && !window.activities.includes(workspace.currentActivity)))
                continue;
            const desktop = workspace.currentDesktopForScreen(output);
            if (window.desktops.length && !window.desktops.some(item => item.id === desktop?.id))
                continue;
            covered.add(output.name);
        }
    }
    callDBus("org.kde.KineticLyrics", "/Playback", "org.kde.KineticLyrics.Playback",
             "SetFullscreen", JSON.stringify([...covered]));
}

function watch(window) {
    if (watched.has(window))
        return;
    watched.add(window);
    for (const signal of ["fullScreenChanged", "minimizedChanged", "outputChanged",
                          "desktopsChanged", "activitiesChanged", "windowShown", "windowHidden"])
        window[signal]?.connect(reportFullscreen);
}

workspace.windowList().forEach(watch);
workspace.windowAdded.connect(window => { watch(window); reportFullscreen(); });
workspace.windowRemoved.connect(reportFullscreen);
workspace.currentDesktopChanged.connect(reportFullscreen);
workspace.currentActivityChanged.connect(reportFullscreen);
workspace.showingDesktopChanged?.connect(reportFullscreen);
reportFullscreen();
