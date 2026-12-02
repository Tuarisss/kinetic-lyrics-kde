
function overrides(raw) {
    try {
        return JSON.parse(raw || "{}") || {};
    } catch (error) {
        return {};
    }
}

function options(raw) {
    const saved = overrides(raw);
    if ("idlewallpaper" in saved && !("restoreonpause" in saved))
        saved.restoreonpause = saved.idlewallpaper !== "kinetic";
    if (saved.karaoke === true)
        saved.letterreveal = true;
    delete saved.karaoke;
    return Object.assign({}, defaults, saved);
}

function show(field, values) {
    if (!field.condition)
        return true;
    const match = /^(\w+)\.value\s*(==|!=)\s*(?:'([^']*)'|(true|false))$/.exec(field.condition);
    if (!match)
        return true;
    const target = match[3] === undefined ? match[4] === "true" : match[3];
    return (values[match[1]] === target) === (match[2] === "==");
}

function parseColor(value) {
    const [red, green, blue] = String(value).split(/\s+/).map(Number);
    return Qt.rgba(red, green, blue, 1);
}

function colorString(color) {
    return [color.r, color.g, color.b].map(value => Number(value.toFixed(5))).join(" ");
}

function bounds(outputs) {
    const monitors = Object.values(outputs);
    if (!monitors.length)
        return { left: 0, top: 0, width: 0, height: 0 };
    const left = Math.min(...monitors.map(screen => screen.x));
    const top = Math.min(...monitors.map(screen => screen.y));
    return {
        left, top,
        width: Math.max(...monitors.map(screen => screen.x + screen.width)) - left,
        height: Math.max(...monitors.map(screen => screen.y + screen.height)) - top,
    };
}

function payload(options, outputs, connector) {
    const values = Object.assign({}, options);
    const monitors = Object.values(outputs);
    if (values.layoutmode === "multi") {
        if (monitors.length < 2 || !outputs[connector]) {
            values.layoutmode = "single";
        } else if (!values.monitors) {
            values.monitors = monitors.map(screen => {
                return screen.width + "x" + screen.height + "@" + screen.x + "," +
                    screen.y + (screen.primary ? ":main" : "");
            }).join("; ");
        }
    }
    if (values.role === "auto") {
        const monitor = outputs[connector];
        values.role = !monitor || monitor.primary ? "main" :
            monitor.height > monitor.width ? "feed" : "cover";
    }
    const result = {};
    for (const key of Object.keys(values))
        result[key] = { value: values[key] };
    return result;
}
