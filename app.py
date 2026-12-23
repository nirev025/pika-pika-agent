# PIKA PIKA web chat - stdlib only, ready for free Render hosting.
# Run locally:  set GEMINI_API_KEY=your_key_here  then  python app.py
# On Render: set GEMINI_API_KEY (+ AGNES_API_KEY for video) in dashboard
# Environment (never in code).
import json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from agent import (AGENT_NAME, SYSTEM_PROMPT, VIDEO_HELP_REPLY, brain,
                   is_video_request, make_image, make_image_agnes, make_video,
                   parse_image_request, parse_video_description, run_tools)

HISTORY = []  # in-memory only; resets when server restarts (fine for demo)
PAGE = """<!doctype html><html><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>PIKA PIKA</title><style>
body{font-family:system-ui,sans-serif;background:#fff7e0;margin:0;display:flex;justify-content:center}
main{width:min(640px,94vw);padding:16px}h1{text-align:center}
#log{background:#fff;border:2px solid #f2c94c;border-radius:16px;padding:12px;height:60vh;overflow:auto}
.msg{margin:8px 0;padding:10px 12px;border-radius:14px;white-space:pre-wrap}
.me{background:#ffe9a8;text-align:right}.bot{background:#eef6ff}
form{display:flex;gap:8px;margin-top:10px}input{flex:1;padding:12px;border-radius:12px;border:1px solid #ccc;font-size:16px}
button{padding:12px 18px;border:0;border-radius:12px;background:#f2c94c;font-weight:700}
</style></head><body><main><h1>⚡ PIKA PIKA</h1><div id=log>
<div class="msg bot">Vanakkam Nandhu! Naan PIKA PIKA. Enna help venum?</div></div>
<form id=f><input id=i placeholder="Type here... photo: cute cat | video: cat running" autocomplete=off>
<button>Send</button></form></main><script>
const log=document.getElementById('log'),i=document.getElementById('i');
let saved=[];try{saved=JSON.parse(localStorage.getItem('pikaChat')||'[]')}catch(_){}
function save(){try{localStorage.setItem('pikaChat',JSON.stringify(saved.slice(-60)))}catch(_){}}
function media(d,src,isVideo){const el=document.createElement(isVideo?'video':'img');el.src=src;if(isVideo){el.controls=true;el.playsInline=true}el.style.maxWidth='100%';el.style.borderRadius='12px';d.appendChild(document.createElement('br'));d.appendChild(el)}
function add(t,c,img,vid,skip){const d=document.createElement('div');d.className='msg '+c;d.textContent=t;if(img)media(d,img,false);if(vid)media(d,vid,true);log.appendChild(d);log.scrollTop=log.scrollHeight;if(!skip){saved.push({t,c,img:img&&img.length<200000?img:null,vid:vid||null});save()}return d}
saved.forEach(m=>add(m.t,m.c,m.img,m.vid,true));log.scrollTop=log.scrollHeight;
document.getElementById('f').onsubmit=async e=>{e.preventDefault();const m=i.value.trim();if(!m)return;i.value='';add(m,'me');const w=add(/^(video|reel)\\s*[:\\-]/i.test(m)?'Video create pannuren Nandhu, konjam minutes aagum...':'PIKA PIKA thinking...','bot');
try{const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:m})});const d=await r.json();w.textContent=d.reply||d.error||'Error';if(d.image)media(w,d.image,false);if(d.video)media(w,d.video,true);saved[saved.length-1]={t:w.firstChild.textContent,c:'bot',img:d.image&&d.image.length<200000?d.image:null,vid:d.video||null};save();log.scrollTop=log.scrollHeight}
catch(_){w.textContent='Aiyo, connection problem Nandhu.';saved[saved.length-1]={t:w.textContent,c:'bot'};save()}};
</script></body></html>"""

class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data))); self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/health":
            self._send(200, json.dumps({"ok": True, "agent": AGENT_NAME}))
        else:
            self._send(404, json.dumps({"error": "Not found"}))
    def do_POST(self):
        if self.path != "/chat":
            return self._send(404, json.dumps({"error": "Not found"}))
        try:
            length = int(self.headers.get("Content-Length", 0))
            message = str(json.loads(self.rfile.read(length) or b"{}").get("message", "")).strip()
        except Exception:
            return self._send(400, json.dumps({"error": "Message puriyala Nandhu."}))
        if not message:
            return self._send(400, json.dumps({"error": "Empty message Nandhu, edhavadhu type pannunga."}))
        # Video first: it uses AGNES_API_KEY, not the Gemini key.
        if is_video_request(message):
            vid_desc = parse_video_description(message)
            if not vid_desc:
                reply, video = VIDEO_HELP_REPLY, None
            else:
                result = make_video(vid_desc, os.environ.get("AGNES_API_KEY", "").strip())
                if "url" in result:
                    reply, video = "Video ready Nandhu!", result["url"]
                else:
                    reply, video = result["error"], None
            HISTORY.extend([f"Nandhu: {message}", f"{AGENT_NAME}: {reply}"]); del HISTORY[:-20]
            return self._send(200, json.dumps({"reply": reply, "video": video}))
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            return self._send(503, json.dumps({"reply": "Aiyo Nandhu, API key set pannala. Render dashboard-la Environment-la GEMINI_API_KEY add pannunga (code-la podaadinga!)."}))
        img_desc = parse_image_request(message)
        if not img_desc and HISTORY and "photo:" in HISTORY[-1].lower() \
                and "?" not in message and len(message.split()) >= 3:
            # Bot just asked for a photo description; bare description = photo.
            img_desc = message
        if img_desc:
            agnes_key = os.environ.get("AGNES_API_KEY", "").strip()
            # Agnes free image first (Gemini free plan blocks image); Gemini fallback.
            result = make_image_agnes(img_desc, agnes_key) if agnes_key \
                else make_image(img_desc, api_key)
            if "error" in result:
                reply, image = result["error"], None
            else:
                reply = "Photo ready Nandhu!"
                image = result.get("url") or \
                    f"data:{result['mime']};base64,{result['data_b64']}"
            HISTORY.extend([f"Nandhu: {message}", f"{AGENT_NAME}: {reply}"]); del HISTORY[:-20]
            return self._send(200, json.dumps({"reply": reply, "image": image}))
        tool = run_tools(message)
        prompt = SYSTEM_PROMPT + "\n\n"
        if HISTORY:
            prompt += "Old conversation:\n" + "\n".join(HISTORY[-8:]) + "\n\n"
        prompt += f"Nandhu: {message}\n"
        if tool:
            prompt += f"[Tool result: {tool}]\n"
        prompt += f"{AGENT_NAME}:"
        reply = brain(prompt, api_key)
        HISTORY.extend([f"Nandhu: {message}", f"{AGENT_NAME}: {reply}"])
        del HISTORY[:-20]
        self._send(200, json.dumps({"reply": reply}))
    def log_message(self, *args):
        pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"{AGENT_NAME} web chat on port {port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
