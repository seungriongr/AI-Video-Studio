#!/usr/bin/env python3
"""Precision Review Studio — optional, after a video is finished. Never a gate in production.

The finished video is cut into ~2 s REVIEW segments (snapped to real cuts when close). They are only a way to point
at moments: they never change shot lengths, camera moves, audio or the story. The reviewer loops segments, sets an
exact time range (0.1 s), draws boxes on the frame (arrow / subtitle / logo / route / sign / other), writes what to
change, marks a note local or global, and submits all notes at once. The AI then resolves every note to the shots,
texts and graphics involved, fixes only those, proves with `shots.py diff --only` that nothing else changed, and
records a new version with a before/after comparison.

  review_studio.py build <project_dir> --video <mp4> [--spec <spec.json>] [--name v2] [--draft <dir>] [--seg 2.0]
        adds a version to <project_dir>/review_studio/versions.json and (re)writes the page
  review_studio.py serve <project_dir> [--port 8765]     local only (127.0.0.1); notes are saved by the page
  review_studio.py resolve <notes.json> [--spec <spec.json>]   work order: which shots / texts / graphics each note hits
  review_studio.py promote <notes.json> <note_id> <feedback.md>   append a CANDIDATE rule (needs the owner's yes)

Standard library only. The page works offline; without the server it can still copy all notes as text / JSON.
"""
import http.server, json, os, re, shutil, socketserver, sys, time, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import shots as SH  # noqa: E402

TAGS = ["arrow", "subtitle", "title", "logo", "route", "sign", "card", "map", "colour", "sound", "other"]


def segments(duration, cuts, target=2.0, snap=0.9):
    """Review units of ~target s; a boundary moves onto a real cut when one is within `snap` s (so a segment rarely straddles a cut)."""
    b, t = [0.0], 0.0
    while t + target < duration - 0.6:
        t += target
        near = [c for c in cuts if abs(c - t) <= snap and c - b[-1] > 0.8]
        t = min(near, key=lambda c: abs(c - t)) if near else t
        b.append(round(t, 2))
    b.append(round(duration, 2))
    return [{"i": i, "t0": a, "t1": z} for i, (a, z) in enumerate(zip(b, b[1:]))]


def _texts_at(spec, tl, t0, t1):
    out = []
    for o in spec.get("texts", []):
        sp = SH._span(o, tl)
        if sp and sp[0] < t1 and sp[1] > t0:
            out.append(o["text"].replace("\n", " "))
    return out


def build(proj, video, spec_path=None, name=None, draft=None, seg=2.0):
    root = os.path.join(proj, "review_studio")
    os.makedirs(os.path.join(root, "media"), exist_ok=True)
    os.makedirs(os.path.join(root, "notes"), exist_ok=True)
    vf = os.path.join(root, "versions.json")
    V = json.load(open(vf)) if os.path.exists(vf) else {"versions": []}
    name = name or f"v{len(V['versions']) + 1}"
    dst = os.path.join(root, "media", f"{name}.mp4")
    shutil.copyfile(video, dst)
    spec = json.load(open(spec_path)) if spec_path else None
    dur = None
    if spec:
        tl = SH.timeline(spec)
        dur = tl[-1]["t1"]
        cuts = [x["t0"] for x in tl[1:]]
        shots = [{"id": x["id"], "t0": x["t0"], "t1": x["t1"], "role": x["s"].get("role", ""), "beat": x["s"].get("beat", ""),
                  "intent": x["s"].get("intent", "")} for x in tl]
    else:
        tl, cuts, shots = [], [], []
    if dur is None:
        import subprocess
        pr = json.loads(subprocess.run([os.path.join(HERE, "bin", "probe_media"), video], capture_output=True, text=True).stdout)
        dur = pr["durationUs"] / 1e6
    segs = segments(dur, cuts, seg)
    for s in segs:
        s["label"] = (_texts_at(spec, tl, s["t0"], s["t1"]) or [""])[0][:28] if spec else ""
        s["shots"] = [x["id"] for x in shots if x["t0"] < s["t1"] and x["t1"] > s["t0"]]
    V["versions"] = [v for v in V["versions"] if v["name"] != name] + [{
        "name": name, "video": f"media/{name}.mp4", "spec": os.path.abspath(spec_path) if spec_path else None,
        "draft": draft, "duration": round(dur, 2), "segments": segs, "shots": shots, "created": time.strftime("%Y-%m-%d %H:%M")}]
    json.dump(V, open(vf, "w"), ensure_ascii=False, indent=1)
    open(os.path.join(root, "index.html"), "w").write(PAGE.replace("/*DATA*/null", json.dumps(V, ensure_ascii=False)))
    return os.path.join(root, "index.html"), name, len(segs)


class Handler(http.server.SimpleHTTPRequestHandler):
    """Static files with byte ranges (video seeking) + POST /api/notes."""
    def log_message(self, *a): pass

    def do_POST(self):
        if self.path != "/api/notes":
            return self.send_error(404)
        n = int(self.headers.get("Content-Length", 0))
        if n > 5_000_000:
            return self.send_error(413)
        data = json.loads(self.rfile.read(n))
        stamp = time.strftime("%Y%m%d_%H%M%S")
        f = os.path.join("notes", f"notes_{data.get('version', 'v')}_{stamp}.json")
        json.dump(data, open(f, "w"), ensure_ascii=False, indent=1)
        json.dump(data, open(os.path.join("notes", "latest.json"), "w"), ensure_ascii=False, indent=1)
        body = json.dumps({"saved": f}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)

    def send_head(self):
        path = self.translate_path(self.path)
        rng = self.headers.get("Range")
        if not rng or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        m = re.match(r"bytes=(\d*)-(\d*)", rng)
        a = int(m.group(1)) if m.group(1) else 0
        z = int(m.group(2)) if m.group(2) else size - 1
        z = min(z, size - 1)
        f = open(path, "rb"); f.seek(a)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path)); self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {a}-{z}/{size}"); self.send_header("Content-Length", str(z - a + 1))
        self.end_headers()
        self._left = z - a + 1
        return f

    def copyfile(self, src, dst):
        left = getattr(self, "_left", None)
        if left is None:
            return super().copyfile(src, dst)
        while left > 0:
            b = src.read(min(65536, left))
            if not b: break
            dst.write(b); left -= len(b)
        self._left = None


def serve(proj, port=8765):
    os.chdir(os.path.join(proj, "review_studio"))
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", port), Handler) as s:
        print(f"Review Studio: http://127.0.0.1:{port}/   (Ctrl-C to stop; notes -> {os.getcwd()}/notes/)")
        s.serve_forever()


def _text_box(o):
    """approximate normalised box of an editable text (centre x,y in CapCut units, scale = px / 94.5)"""
    import design_kit as K
    px = o.get("scale", 0.6) * 94.5
    lines = str(o.get("text", "")).split("\n")
    w = max(K.text_w(l, px) for l in lines) / 1080; h = px * 1.3 * len(lines) / 1920
    cx, cy = (o.get("x", 0) + 1) / 2, (1 - o.get("y", 0)) / 2
    return [cx - w / 2, cy - h / 2, w, h]


def _overlap(a, b):
    return not (a[0] + a[2] < b[0] or b[0] + b[2] < a[0] or a[1] + a[3] < b[1] or b[1] + b[3] < a[1])


def resolve(notes_path, spec_path=None):
    N = json.load(open(notes_path))
    ver = None
    vf = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(notes_path))), "versions.json")
    if os.path.exists(vf):
        ver = next((v for v in json.load(open(vf))["versions"] if v["name"] == N.get("version")), None)
    spec_path = spec_path or (ver or {}).get("spec")
    spec = json.load(open(spec_path)) if spec_path else None
    tl = SH.timeline(spec) if spec else []
    out = []
    for n in N.get("notes", []):
        t0, t1 = n["t0"], n["t1"]
        r = {"id": n["id"], "t": [t0, t1], "scope": n.get("scope", "local"), "text": n["text"], "boxes": n.get("boxes", []),
             "shots": [], "texts": [], "graphics": [], "map": []}
        for x in tl:
            if x["t0"] < t1 and x["t1"] > t0:
                src = spec["sources"][x["s"].get("file", 0)]["path"]
                r["shots"].append({"id": x["id"], "role": x["s"].get("role", ""), "src": src,
                                   "src_t": [round(x["s"]["src"] + max(0, t0 - x["t0"]) * x["s"].get("speed", 1), 2),
                                             round(x["s"]["src"] + (min(t1, x["t1"]) - x["t0"]) * x["s"].get("speed", 1), 2)]})
                if os.path.basename(src).endswith("_map.mp4"):
                    r["map"].append({"video": src, "map_t": r["shots"][-1]["src_t"],
                                     "fix": "edit the scene generator for this map time (layers with in/out covering it), re-render the map"})
        if spec:
            for o in spec.get("texts", []):
                sp = SH._span(o, tl)
                if not sp or not (sp[0] < t1 and sp[1] > t0): continue
                box = _text_box(o)
                hit = any(_overlap(box, [b["x"], b["y"], b["w"], b["h"]]) for b in r["boxes"]) if r["boxes"] else True
                if hit: r["texts"].append({"text": o["text"], "at": round(sp[0], 2), "box": [round(v, 3) for v in box]})
            for o in spec.get("graphics", []):
                sp = SH._span(o, tl)
                if sp and sp[0] < t1 and sp[1] > t0: r["graphics"].append(os.path.basename(o.get("png", "")))
        r["only"] = sorted({s["id"].lstrip("#") for s in r["shots"]}) if r["scope"] == "local" else "all"
        out.append(r)
    md = [f"# Work order — {N.get('version', '?')} ({len(out)} notes)", ""]
    for r in out:
        md.append(f"## {r['id']} · {r['t'][0]:.1f}–{r['t'][1]:.1f}s · {r['scope']}")
        md.append(f"> {r['text']}")
        if r["boxes"]: md.append("- marked: " + ", ".join(f"{b.get('tag', '?')} @ ({b['x']:.2f},{b['y']:.2f})" for b in r["boxes"]))
        md.append("- shots: " + ", ".join(f"{s['id']} ({s['role']}, src {s['src_t'][0]}–{s['src_t'][1]}s)" for s in r["shots"]))
        if r["texts"]: md.append("- texts hit: " + " | ".join(t["text"].replace("\n", " ") for t in r["texts"]))
        if r["graphics"]: md.append("- graphics live: " + ", ".join(r["graphics"][:6]))
        if r["map"]: md.append(f"- map render: map time {r['map'][0]['map_t']} → change the scene, not the cut")
        md.append(f"- guard: `shots.py diff old new --only {','.join(r['only']) if r['only'] != 'all' else '…'}`" if r["scope"] == "local"
                  else "- global: applies to every segment; confirm before it becomes a brand rule")
        md.append("")
    return out, "\n".join(md)


def promote(notes_path, note_id, feedback_md):
    n = next(x for x in json.load(open(notes_path))["notes"] if x["id"] == note_id)
    with open(feedback_md, "a") as f:
        f.write(f"\n- CANDIDATE ({time.strftime('%Y-%m-%d')}, from review note {note_id}, NOT a rule until the owner says so): {n['text']}\n")


PAGE = r"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Review Studio</title><style>
:root{--ink:#141414;--paper:#fff;--bg:#f4f2ee;--brand:#FFC700;--muted:#6b6b6b;--line:#e2ded6;--hot:#e0452b}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 -apple-system,"PingFang TC","Hiragino Sans",sans-serif;background:var(--bg);color:var(--ink)}
header{display:flex;gap:12px;align-items:center;padding:10px 16px;background:var(--paper);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
header b{font-size:15px}select,button,input,textarea{font:inherit}button{border:1px solid var(--line);background:var(--paper);border-radius:8px;padding:6px 10px;cursor:pointer}
button.pri{background:var(--ink);color:var(--paper);border-color:var(--ink)}button.y{background:var(--brand);border-color:var(--brand)}
main{display:grid;grid-template-columns:minmax(300px,420px) 1fr;gap:16px;padding:16px}
#stage{position:relative;background:#000;border-radius:12px;overflow:hidden;aspect-ratio:9/16}
#stage video{width:100%;height:100%;display:block}#draw{position:absolute;left:0;top:0;width:100%;height:100%;cursor:crosshair;touch-action:none}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:8px 0}.row input[type=number]{width:72px}
textarea{width:100%;min-height:70px;border:1px solid var(--line);border-radius:8px;padding:8px}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:10px}
.tile{background:var(--paper);border:2px solid transparent;border-radius:10px;overflow:hidden;cursor:pointer;position:relative}
.tile.sel{border-color:var(--ink)}.tile.has::after{content:attr(data-n);position:absolute;top:6px;right:6px;background:var(--hot);color:#fff;border-radius:9px;padding:0 6px;font-size:12px}
.tile video{width:100%;aspect-ratio:9/16;display:block;background:#222;object-fit:cover}.tile .cap{padding:4px 6px;font-size:11px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tile .tc{font-weight:600;color:var(--ink)}#tl{position:relative;height:34px;background:var(--paper);border-radius:8px;margin:10px 0;border:1px solid var(--line)}
#tl .shot{position:absolute;top:0;bottom:0;border-right:1px solid var(--line);font-size:10px;color:var(--muted);padding:2px 4px;overflow:hidden}
#tl .note{position:absolute;top:22px;height:8px;background:var(--hot);border-radius:4px;opacity:.8}#tl .ph{position:absolute;top:0;bottom:0;width:2px;background:var(--hot)}
.notes{margin-top:10px}.note-i{background:var(--paper);border:1px solid var(--line);border-radius:8px;padding:8px;margin:6px 0;font-size:13px}
.note-i .h{display:flex;justify-content:space-between;color:var(--muted)}.tag{display:inline-block;border:1px solid var(--line);border-radius:6px;padding:0 5px;margin-right:4px;font-size:11px}
#cmp{display:none;grid-template-columns:1fr 1fr;gap:12px;padding:16px}#cmp video{width:100%;border-radius:12px;background:#000}#cmp .lbl{font-weight:600;margin-bottom:4px}
.muted{color:var(--muted)}kbd{border:1px solid var(--line);border-bottom-width:2px;border-radius:4px;padding:0 4px;font-size:12px}
</style></head><body>
<header><b>Review Studio</b><select id="ver"></select><span id="meta" class="muted"></span><span style="flex:1"></span>
<button id="bCmp">Original / Revised</button><button id="bCopy">複製全部修改指令</button><button class="pri" id="bSubmit">提交全部意見</button></header>
<section id="cmp"><div><div class="lbl">Original <select id="cA"></select></div><video id="vA" controls muted playsinline></video></div>
<div><div class="lbl">Revised <select id="cB"></select></div><video id="vB" controls muted playsinline></video></div></section>
<main id="mainv"><div>
<div id="stage"><video id="player" playsinline muted></video><canvas id="draw"></canvas></div>
<div class="row"><button id="bPlay">▶︎ / ❚❚</button><span>範圍</span><input id="t0" type="number" step="0.1" min="0"><span>–</span><input id="t1" type="number" step="0.1" min="0"><span>s</span>
<button id="bNow0" title="set start to playhead">[</button><button id="bNow1" title="set end to playhead">]</button><span id="now" class="muted"></span></div>
<div class="row"><span>圈選物件</span><select id="tag"></select><button id="bClr">清除圈選</button><span class="muted">在畫面上拖曳畫框</span></div>
<textarea id="txt" placeholder="這段要怎麼改？例如：箭頭應該指向左邊／字幕擋住招牌，往上移／這裡太快"></textarea>
<div class="row"><label><input type="radio" name="sc" value="local" checked> 只改這段</label><label><input type="radio" name="sc" value="global"> 全片（字體、配色、字幕…）</label>
<label title="only a suggestion; becomes a rule only after the owner confirms"><input type="checkbox" id="promo"> 建議納入品牌規範</label></div>
<div class="row"><button class="y" id="bAdd">加入意見</button><button id="bOk">通過 → 下一段</button><span class="muted"><kbd>Space</kbd> 播放 <kbd>←</kbd><kbd>→</kbd> 上下段</span></div>
<div class="notes" id="notes"></div></div>
<div><div id="tl"></div><div id="grid"></div></div></main>
<script>
const DATA=/*DATA*/null;const $=s=>document.querySelector(s);let V=null,cur=0,boxes=[],notes=[],okd=new Set();
const TAGS=["arrow","subtitle","title","logo","route","sign","card","map","colour","sound","other"];
TAGS.forEach(t=>$('#tag').append(new Option(t,t)));
DATA.versions.forEach((v,i)=>{for(const s of ['#ver','#cA','#cB'])$(s).append(new Option(v.name+' · '+v.created,i))});
$('#ver').value=DATA.versions.length-1;$('#cB').value=DATA.versions.length-1;$('#cA').value=Math.max(0,DATA.versions.length-2);
function load(i){V=DATA.versions[i];notes=JSON.parse(localStorage.getItem('rs_'+V.name)||'[]');$('#player').src=V.video;
$('#meta').textContent=`${V.duration}s · ${V.segments.length} 段（每段約2秒，只用於審閱，不改變實際分鏡）`;grid();timeline();pick(0);listNotes()}
function grid(){const g=$('#grid');g.innerHTML='';V.segments.forEach(s=>{const d=document.createElement('div');d.className='tile';d.id='tile'+s.i;
const v=document.createElement('video');v.muted=true;v.preload='metadata';v.playsInline=true;v.src=V.video+'#t='+s.t0;
v.onmouseenter=()=>{v.currentTime=s.t0;v.play()};v.onmouseleave=()=>v.pause();v.ontimeupdate=()=>{if(v.currentTime>=s.t1)v.currentTime=s.t0};
d.append(v);const c=document.createElement('div');c.className='cap';c.innerHTML=`<span class="tc">${s.t0.toFixed(1)}–${s.t1.toFixed(1)}s</span> ${esc(s.label||s.shots.join(' '))}`;d.append(c);
d.onclick=()=>pick(s.i);g.append(d)});marks()}
function esc(t){return String(t).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function timeline(){const t=$('#tl');t.innerHTML='';V.shots.forEach(s=>{const d=document.createElement('div');d.className='shot';d.style.left=(s.t0/V.duration*100)+'%';
d.style.width=((s.t1-s.t0)/V.duration*100)+'%';d.textContent=s.id+' '+(s.beat||s.role||'');d.title=s.intent||'';t.append(d)});
notes.forEach(n=>{const d=document.createElement('div');d.className='note';d.style.left=(n.t0/V.duration*100)+'%';d.style.width=Math.max(.6,(n.t1-n.t0)/V.duration*100)+'%';t.append(d)});
const ph=document.createElement('div');ph.className='ph';ph.id='ph';t.append(ph);
t.onclick=e=>{const r=t.getBoundingClientRect();const x=(e.clientX-r.left)/r.width*V.duration;const s=V.segments.find(s=>x>=s.t0&&x<s.t1);if(s)pick(s.i);$('#player').currentTime=x}}
function pick(i){cur=Math.max(0,Math.min(V.segments.length-1,i));const s=V.segments[cur];document.querySelectorAll('.tile').forEach(t=>t.classList.remove('sel'));
const el=$('#tile'+cur);if(el){el.classList.add('sel');el.scrollIntoView({block:'nearest'})}$('#t0').value=s.t0.toFixed(1);$('#t1').value=s.t1.toFixed(1);
const p=$('#player');p.currentTime=s.t0;p.play();boxes=[];drawBoxes()}
const P=$('#player');P.ontimeupdate=()=>{const a=+$('#t0').value,b=+$('#t1').value;if(P.currentTime>=b||P.currentTime<a-0.05)P.currentTime=a;
$('#now').textContent=P.currentTime.toFixed(1)+'s';const ph=$('#ph');if(ph)ph.style.left=(P.currentTime/V.duration*100)+'%'};
$('#bPlay').onclick=()=>P.paused?P.play():P.pause();$('#bNow0').onclick=()=>$('#t0').value=P.currentTime.toFixed(1);$('#bNow1').onclick=()=>$('#t1').value=P.currentTime.toFixed(1);
// drawing boxes (normalised 0..1 of the frame)
const C=$('#draw');let st=null;function fit(){C.width=C.clientWidth;C.height=C.clientHeight;drawBoxes()}new ResizeObserver(fit).observe(C);
C.onpointerdown=e=>{const r=C.getBoundingClientRect();st={x:(e.clientX-r.left)/r.width,y:(e.clientY-r.top)/r.height};C.setPointerCapture(e.pointerId);P.pause()};
C.onpointermove=e=>{if(!st)return;const r=C.getBoundingClientRect();drawBoxes({x:st.x,y:st.y,x2:(e.clientX-r.left)/r.width,y2:(e.clientY-r.top)/r.height})};
C.onpointerup=e=>{if(!st)return;const r=C.getBoundingClientRect();const x2=(e.clientX-r.left)/r.width,y2=(e.clientY-r.top)/r.height;
const b={x:Math.min(st.x,x2),y:Math.min(st.y,y2),w:Math.abs(x2-st.x),h:Math.abs(y2-st.y),tag:$('#tag').value,at:+P.currentTime.toFixed(2)};st=null;
if(b.w>0.01&&b.h>0.01)boxes.push(b);drawBoxes()};
function drawBoxes(tmp){const g=C.getContext('2d');g.clearRect(0,0,C.width,C.height);g.lineWidth=3;g.font='bold 13px sans-serif';
for(const b of boxes){g.strokeStyle='#e0452b';g.strokeRect(b.x*C.width,b.y*C.height,b.w*C.width,b.h*C.height);g.fillStyle='#e0452b';g.fillText(b.tag,b.x*C.width+4,b.y*C.height-5)}
if(tmp){g.setLineDash([6,4]);g.strokeStyle='#FFC700';g.strokeRect(tmp.x*C.width,tmp.y*C.height,(tmp.x2-tmp.x)*C.width,(tmp.y2-tmp.y)*C.height);g.setLineDash([])}}
$('#bClr').onclick=()=>{boxes=[];drawBoxes()};
function save(){localStorage.setItem('rs_'+V.name,JSON.stringify(notes));marks();timeline();listNotes()}
$('#bAdd').onclick=()=>{const t=$('#txt').value.trim();if(!t&&!boxes.length)return;const t0=+$('#t0').value,t1=+$('#t1').value;
notes.push({id:'n'+(Date.now()%1e7),t0:Math.min(t0,t1),t1:Math.max(t0,t1),segment:cur,boxes:boxes.slice(),text:t,
scope:document.querySelector('input[name=sc]:checked').value,promote:$('#promo').checked});$('#txt').value='';boxes=[];drawBoxes();$('#promo').checked=false;save()};
$('#bOk').onclick=()=>{okd.add(cur);pick(cur+1)};
function marks(){document.querySelectorAll('.tile').forEach(t=>{t.classList.remove('has');t.removeAttribute('data-n')});
V.segments.forEach(s=>{const n=notes.filter(x=>x.t0<s.t1&&x.t1>s.t0).length;const el=$('#tile'+s.i);if(el&&n){el.classList.add('has');el.dataset.n=n}})}
function listNotes(){const L=$('#notes');L.innerHTML=notes.length?'':'<div class="muted">還沒有意見。滿意的話不需要做任何事。</div>';
notes.forEach((n,k)=>{const d=document.createElement('div');d.className='note-i';
d.innerHTML=`<div class="h"><span>${n.t0.toFixed(1)}–${n.t1.toFixed(1)}s · ${n.scope==='global'?'全片':'局部'}${n.promote?' · 建議規範':''}</span><a href="#" data-k="${k}">刪除</a></div>
<div>${n.boxes.map(b=>`<span class="tag">${esc(b.tag)}</span>`).join('')}${esc(n.text)}</div>`;
d.querySelector('a').onclick=e=>{e.preventDefault();notes.splice(k,1);save()};d.onclick=e=>{if(e.target.tagName!=='A'){$('#t0').value=n.t0;$('#t1').value=n.t1;P.currentTime=n.t0;P.play();boxes=n.boxes.slice();drawBoxes()}};L.append(d)})}
function payload(){return{version:V.name,video:V.video,spec:V.spec,draft:V.draft,created:new Date().toISOString(),passed:[...okd],notes}}
function asText(){return `Review notes for ${V.name} (${V.duration}s). Review segments are for pointing only; keep everything not mentioned.\n`+
notes.map((n,i)=>`${i+1}. [${n.t0.toFixed(1)}–${n.t1.toFixed(1)}s, ${n.scope}] ${n.text}`+(n.boxes.length?` — marked: `+n.boxes.map(b=>`${b.tag} at x${(b.x*100).toFixed(0)}% y${(b.y*100).toFixed(0)}% w${(b.w*100).toFixed(0)}% h${(b.h*100).toFixed(0)}%`).join('; '):'')+(n.promote?' (suggest as brand rule — ask first)':'')).join('\n')}
$('#bCopy').onclick=async()=>{const t=asText()+'\n\nJSON:\n'+JSON.stringify(payload());try{await navigator.clipboard.writeText(t);$('#bCopy').textContent='已複製 ✓'}catch(e){prompt('複製這段：',t)}setTimeout(()=>$('#bCopy').textContent='複製全部修改指令',1500)};
$('#bSubmit').onclick=async()=>{if(!notes.length){alert('沒有意見要提交。');return}try{const r=await fetch('/api/notes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload())});
const j=await r.json();alert('已提交 '+notes.length+' 條意見 → '+j.saved+'\n回到 Claude 說「處理審閱意見」即可。')}catch(e){alert('本機伺服器未啟動：改用「複製全部修改指令」貼給 Claude。')}};
$('#ver').onchange=e=>load(+e.target.value);
$('#bCmp').onclick=()=>{const on=$('#cmp').style.display!=='grid';$('#cmp').style.display=on?'grid':'none';$('#mainv').style.display=on?'none':'grid';if(on)cmp()};
function cmp(){const a=DATA.versions[+$('#cA').value],b=DATA.versions[+$('#cB').value];$('#vA').src=a.video;$('#vB').src=b.video;
const A=$('#vA'),B=$('#vB');A.onplay=()=>{B.currentTime=A.currentTime;B.play()};A.onpause=()=>B.pause();A.onseeked=()=>{B.currentTime=Math.min(A.currentTime,B.duration||A.currentTime)}}
$('#cA').onchange=cmp;$('#cB').onchange=cmp;
document.addEventListener('keydown',e=>{if(['TEXTAREA','INPUT','SELECT'].includes(e.target.tagName))return;if(e.code==='Space'){e.preventDefault();P.paused?P.play():P.pause()}
if(e.key==='ArrowRight')pick(cur+1);if(e.key==='ArrowLeft')pick(cur-1)});
load(+$('#ver').value);
</script></body></html>"""


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    if not a:
        sys.exit(__doc__)
    if a[0] == "build":
        page, name, n = build(a[1], opt("--video"), opt("--spec"), opt("--name"), opt("--draft"), float(opt("--seg", 2.0)))
        print(f"{name}: {n} review segments -> {page}\n  serve: python3 -I {os.path.abspath(__file__)} serve {a[1]}")
    elif a[0] == "serve":
        serve(a[1], int(opt("--port", 8765)))
    elif a[0] == "resolve":
        out, md = resolve(a[1], opt("--spec"))
        dst = os.path.splitext(a[1])[0] + ".workorder.md"
        open(dst, "w").write(md)
        print(md); print("->", dst)
    elif a[0] == "promote":
        promote(a[1], a[2], a[3]); print("candidate appended to", a[3], "(not a rule until the owner confirms)")
    else:
        sys.exit(__doc__)
