"""Adapt the installed Workshop page without altering its source files."""


def wallpaper_html(source):
    source = source.replace(
        '<head>', '<head><link rel="stylesheet" href="wallpaper-extra.css">'
        '<script src="wallpaper-extra.js"></script><script src="adapter.js"></script>', 1,
    ).replace('<body>', '<body><div id="kde-lyrics-credit"></div>', 1)
    source = source.replace('<div id="rib"></div></div></div>', '<div id="rib"></div></div>'
        '<section id="kde-companion"><div id="kde-companion-current"></div>'
        '<div id="kde-companion-translation"></div><div id="kde-companion-next"></div></section></div>', 1)
    source = source.replace('<div id="enext" class="f-black"></div>', '<div id="enext" class="f-black"></div>'
        '<progress id="kde-cover-progress" max="1" value="0"></progress>', 1)
    annotation_start = source.find('function addAdlib(')
    annotation_end = source.find('/* ---------- mood:', annotation_start)
    if annotation_start >= 0 and annotation_end > annotation_start:
        source = (source[:annotation_start] +
                  'function addAdlib(c,text,t0){kineticKde.annotation(text,c,S.screens)}\n' +
                  source[annotation_end:])
    patches = {
        'function retire(c){\n  if(!c)return;':
            'function retire(c){\n  if(!c)return;\n  c.annotation?.classList.remove("is-visible");',
        "if(c.spans)for(const sp of c.spans)sp.el.classList.add('on')":
            "if(c.spans)for(const sp of c.spans){kineticKde.revealLetters(sp,Infinity);sp.el.classList.add('on')}",
        "if(c)for(const sp of c.spans)sp.el.classList.add('on');":
            "if(c)for(const sp of c.spans){kineticKde.revealLetters(sp,Infinity);sp.el.classList.add('on')}",
        '  const c=S.cur;if(!c)return;\n  const kickNow=':
            '  const c=S.cur;if(!c)return;\n'
            '  c.annotation?.classList.toggle("is-visible",p>=c.start);\n  const kickNow=',
        "  if(!VIS.main){retire(S.cur);S.cur=null}":
            "  kineticKde.positionOverlays(VIS.main?S.hud:null);"
            "if(!VIS.main){retire(S.cur);S.cur=null}",
        "L.style.transform=`translate(${x.toFixed(0)}px,${y.toFixed(0)}px)`;":
            'kineticKde.moveLight(L,x,y,S.screens);',

        "const ROLE={screen:'screen'": "const ROLE={cover:'echo',translation:'ribbon',screen:'screen'",
        "S.ghost=S.role==='echo';if(S.ghost)rect.main=full;":
            "S.ghost=S.role==='echo'&&document.documentElement.dataset.kdeRole!=='cover';if(S.ghost)rect.main=full;",
        "  if(VIS.ribbon)ribTick(p);":
            "  if(VIS.ribbon&&document.documentElement.dataset.kdeRole!=='translation')ribTick(p);"
            "kineticKde.updateCompanion(S.lines,i,p,S.dur);",
        'if(VIS.ribbon)ribSet(i);':
            'if(VIS.ribbon&&document.documentElement.dataset.kdeRole!=="translation")ribSet(i);',

        'ev.kick=0;pulse(': 'ev.kick=0;if(S.flashes&&kineticKde.settings.lighting&&!kineticKde.settings.steadyball)pulse(',
        "const id=++S.reqId,key=S.artist+'|'+S.title;":
            "kineticKde.credit(null);const id=++S.reqId,key=S.artist+'|'+S.title;",
        "  // this song's lyrics were picked before:":
            """  const imported = await kineticKde.localLyrics();
  if (id !== S.reqId) return;
  if (imported) {
    S.lines = prepLines(imported);
    S.idx = -99;
    S.src = 'Local lyrics';
    status(S.src);
    return;
  }
  const spicy = await kineticKde.lyrics();
  if (id !== S.reqId) return;
  if (spicy) {
    S.lines = prepLines(spicy.lines);
    S.idx = -99;
    S.src = 'Spicy Lyrics API';
    status(S.src);
    kineticKde.credit(spicy.body);
    return;
  }
  // this song's lyrics were picked before:""",
        'setTrack(e.title,e.artist,e.albumTitle)':
            'setTrack(e.title,e.artist,e.albumTitle,kineticKde.setTrack(e.spotifyId,e.trackKey,e.localRevision))',
        'function setTrack(title,artist,album){':
            'function setTrack(title,artist,album,newRelease){',
        'const changed=title!==S.title||artist!==S.artist;':
            'const changed=newRelease||title!==S.title||artist!==S.artist;',
        "if(re)try{layout()}catch(e){}":
            "if(kineticKde.apply(p)&&S.title)fetchLyrics();\n  if(re)try{layout()}catch(e){}",
        "if(p.bgmode)setBgMode(p.bgmode.value);":
            "if(String(p.transition?.value).startsWith('kde-'))S.theme=p.transition.value;"
            "if(p.bgmode)setBgMode(p.bgmode.value);",
        'const THEME_SETS={':
            'const KDE_TRANSITIONS=kineticKde.newTransitions(()=>W,()=>H);'
            'const KDE_TRANSITION_NAMES=Object.keys(KDE_TRANSITIONS);'
            'Object.assign(THEMES,KDE_TRANSITIONS);const THEME_SETS={',
        "if(THEMES[S.theme]&&S.theme!=='glitch')return S.theme;":
            "if(THEMES[S.theme]&&S.theme!=='glitch')return S.theme;"
            "if(S.theme==='kde-mixed'||(S.theme==='mixed'&&Math.random()<.30)){"
            "const choices=KDE_TRANSITION_NAMES.filter(t=>t!==S.lastTheme);"
            "return S.lastTheme=pick(choices)}",
        "if(th==='wipe'||th==='rise'||th==='split'||th==='iris')":
            "if(th==='wipe'||th==='rise'||th==='split'||th==='iris'||"
            "['kde-shutter','kde-diagonal','kde-aperture'].includes(th))",
        'function build(words,times,lineT,lineDur,custom){':
            'function build(words,times,lineT,lineDur,custom,lyric){\n'
            '  const lineEnd=lineDur>0?lineT+lineDur:(S.dur>lineT&&lineT>=0?S.dur:Infinity);',
        'if(TH.letters&&!u.deco){':
            'if(TH.letters&&!u.deco&&!(lyric&&kineticKde.settings.letterreveal)){',
        'spans.push({el:sp,t:times[id],w:words[id],i:id,next:times[id+1]??null})':
            'const nextWord=times[id+1]>times[id]?times[id+1]:Infinity;'
            'const span={el:sp,t:times[id],w:words[id],i:id,next:Math.min(nextWord,lineEnd)};'
            'if(lyric)kineticKde.prepareLetters(span,lyric.lt?.[id]);spans.push(span)',
        'S.cur=build(words,times,t0,i>=0&&S.lines[i+1]?S.lines[i+1].t-t0:0)':
            'S.cur=build(words,times,t0,i>=0&&S.lines[i+1]?S.lines[i+1].t-t0:0,undefined,S.lines[i])',
        "s.el.classList.toggle('on',vis);":
            "kineticKde.revealLetters(s,p);s.el.classList.toggle('on',vis);",
        'return{el:sp,t:times[j]}});':
            'const nextWord=times[j+1]>times[j]?times[j+1]:Infinity;'
            'const lineEnd=nx?.t??(S.dur>L.t?S.dur:Infinity);'
            'return{el:sp,t:times[j],w,next:Math.min(nextWord,lineEnd),hint:L.lt?.[j]}});',
        'for(const sp of L.spans){const on=p>=sp.t;':
            'for(const sp of L.spans){'
            'if(kineticKde.settings.letterreveal&&p>=sp.t&&!sp.lettersChecked)kineticKde.prepareLetters(sp,sp.hint);'
            'kineticKde.revealLetters(sp,p);const on=p>=sp.t;',
        'pv.wt=(pv.wt&&L0.wt)?pv.wt.concat(L0.wt):null;':
            'pv.wt=(pv.wt&&L0.wt)?pv.wt.concat(L0.wt):null;pv.lt=(pv.lt&&L0.lt)?pv.lt.concat(L0.lt):null;',
        'if(L.wt)L.wt=null}else':
            'if(L.wt)L.wt=null;L.lt=null}else',
        'wt:L.wt&&L.wt.length===w.length?L.wt.slice(0,h):null':
            'lt:L.lt&&L.lt.length===w.length?L.lt.slice(0,h):null,wt:L.wt&&L.wt.length===w.length?L.wt.slice(0,h):null',
        'wt:L.wt&&L.wt.length===w.length?L.wt.slice(h):null':
            'lt:L.lt&&L.lt.length===w.length?L.lt.slice(h):null,wt:L.wt&&L.wt.length===w.length?L.wt.slice(h):null',
        "  requestAnimationFrame(frame);":
            "  requestAnimationFrame(frame);\n  if (!kineticKde.allowFrame(now)) return;",
    }
    for old, new in patches.items():
        source = source.replace(old, new, 1)
    source = source.replace(
        'S.fxOn=true;\n  if(S.cur', 'S.fxOn=true;\n  if(kineticKde.settings.lighting&&S.cur', 1,
    )
    source = source.replace(
        'if(S.flashes!==false)', 'if(S.flashes!==false&&kineticKde.settings.lighting&&!kineticKde.settings.steadyball)',
    ).replace(
        "sc.cut==='burst'&&S.flashes!==false", "sc.cut==='burst'&&kineticKde.settings.lighting&&!kineticKde.settings.steadyball&&S.flashes!==false",
    ).replace(
        'if(S.flashes){S.fxAnim', 'if(S.flashes&&kineticKde.settings.lighting&&!kineticKde.settings.steadyball){S.fxAnim',
    ).replace(
        'if(heat>.3&&S.flashes', 'if(kineticKde.settings.lighting&&!kineticKde.settings.steadyball&&heat>.3&&S.flashes',
    )
    source = source.replace(
        'const bg=Math.min(1,(.42+AU.low*.25*R+heat*.2*R)',
        'const bg=Math.min(1,(.42+(kineticKde.settings.lighting?AU.low*.25*R+heat*.2*R:0))',
        1,
    )
    source = source.replace(
        'S.fxOn=true;\n  if(kineticKde.settings.lighting&&S.cur',
        "S.fxOn=true;document.documentElement.classList.add('kde-ball-active');\n"
        "  if(kineticKde.settings.lighting&&S.cur", 1,
    ).replace(
        "if(!R||!S.playing||S.clockMode){if(S.fxOn){",
        "if(!R||!S.playing||S.clockMode){document.documentElement.classList.remove('kde-ball-active');if(S.fxOn){",
        1,
    )
    return source
