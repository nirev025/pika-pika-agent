# ============================================================
#  PIKA PIKA - Nandhu's own small AI agent  (v2)
#  "PIKA PIKA" is just a working name - change AGENT_NAME below!
#
#  Brain : free Gemini API  (key from https://aistudio.google.com/apikey)
#  Needs : Python 3 only. No pip installs - stdlib only.
#
#  Run (Windows):
#    set GEMINI_API_KEY=your_key_here
#    python agent.py
#
#  Tools PIKA PIKA can use by itself:
#    - current date / time
#    - save a note        -> saved in notes.txt  (beside this file)
#    - list your notes    -> reads notes.txt
#    - simple calculator  -> e.g. "25 * 4 + 10 enna?"
#    - photo creation     -> "photo: cute cat in forest" (saves .png here)
#    - video creation     -> "video: cat running in forest" (Agnes AI free
#                            promo API; needs AGNES_API_KEY, see README)
#  Memory: last chats are saved in memory.json (beside this file),
#          so PIKA PIKA remembers you next time you run it.
# ============================================================

import ast
import base64
import datetime
import json
import operator
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# ---------- Settings (change these if you like) ----------
AGENT_NAME = "PIKA PIKA"                 # <-- change name here anytime
MODEL = "gemini-flash-lite-latest"       # free-tier friendly model
IMAGE_MODEL = "gemini-2.5-flash-image"  # photo/image creation model
VIDEO_MODEL = "agnes-video-2.5-flash"   # Agnes AI free-promo video model
AGNES_BASE = "https://apihub.agnes-ai.com"
MAX_MEMORY_TURNS = 20                 # how many old messages to remember

# Files live beside this script, wherever you run it from.
HERE = os.path.dirname(os.path.abspath(__file__))
MEMORY_FILE = os.path.join(HERE, "memory.json")
NOTES_FILE = os.path.join(HERE, "notes.txt")

# Personality: Tanglish-friendly, warm, short replies.
SYSTEM_PROMPT = f"""You are {AGENT_NAME}, Nandhu's personal AI friend-agent.
Talk like a close friend: mix Tamil (Tanglish, written in English letters)
with English words, e.g. "Okay Nandhu, ready! Enna help venum?"
Keep replies short and clear. Be cheerful, a little playful, never rude.
If a [Tool result] is given, use it to answer correctly.
Never invent a date, time, note, or calculation - trust the tool result.
You CAN create photos and videos: tell Nandhu to type "photo: <description>"
or "video: <description>". Never say you have no image/video power."""


# ============================================================
#  MEMORY  (memory.json)
# ============================================================
def load_memory():
    """Load old conversation. Returns [] if file missing/broken."""
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_memory(memory):
    """Save only the last few turns so the file stays small."""
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(memory[-MAX_MEMORY_TURNS:], f, ensure_ascii=False, indent=2)
    except OSError:
        pass  # memory is a bonus; never crash the chat for it


# ============================================================
#  TOOLS
# ============================================================
def tool_datetime():
    """Current date and time, in friendly words."""
    now = datetime.datetime.now()
    return now.strftime("%A, %d %B %Y, %I:%M %p")


def tool_save_note(text):
    """Append one note with date/time to notes.txt."""
    text = text.strip()
    if not text:
        return "Note empty Nandhu, enna save pannanum?"
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(NOTES_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{stamp}] {text}\n")
    return f"Note saved: {text}"


def tool_list_notes():
    """Read all notes back."""
    try:
        with open(NOTES_FILE, "r", encoding="utf-8") as f:
            notes = f.read().strip()
    except OSError:
        notes = ""
    return notes if notes else "No notes yet Nandhu."


# --- Calculator: safe maths only (+ - * / % ** and brackets) ---
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _calc_node(node):
    if isinstance(node, ast.Expression):
        return _calc_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_calc_node(node.left), _calc_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_calc_node(node.operand))
    raise ValueError("Only simple maths allowed")


def tool_calculator(expression):
    """Calculate e.g. '25 * 4 + 10'. Returns result as text."""
    try:
        result = _calc_node(ast.parse(expression, mode="eval"))
    except ZeroDivisionError:
        return "Aiyo, zero-vaala divide panna mudiyadhu Nandhu!"
    except (ValueError, SyntaxError):
        return f"Indha calculation puriyala: {expression}"
    if isinstance(result, float) and result.is_integer():
        result = int(result)
    return f"{expression} = {result}"


# ============================================================
#  TOOL PICKER - decides if a tool should run for this message
# ============================================================
def run_tools(user_text):
    """Return tool result text, or '' if no tool is needed."""
    text = user_text.strip()
    low = text.lower()

    # 1) Save note: "note: buy milk" / "save note buy milk" / "note pannu ..."
    m = re.match(r"(?:save\s+)?note\s*[:\-]?\s+(.+)", text, re.IGNORECASE)
    if m and "list" not in low and "show" not in low:
        return tool_save_note(m.group(1))
    m = re.match(r"(.+?)\s+note\s+pannu", text, re.IGNORECASE)
    if m:
        return tool_save_note(m.group(1))

    # 2) List notes
    if ("note" in low and any(w in low for w in
            ("list", "show", "kaattu", "kaatu", "enna", "all"))):
        return "Your notes:\n" + tool_list_notes()

    # 3) Date / time
    if any(w in low for w in ("time", "date", "neram", "enna day", "today")):
        return "Now is " + tool_datetime()

    # 4) Calculator: message contains a maths expression like 25*4
    m = re.search(r"[\d][\d\s\.\+\-\*/%\(\)]*[\+\-\*/%][\d\s\.\+\-\*/%\(\)]*\d", text)
    if m:
        return tool_calculator(m.group(0).strip())

    return ""


# ============================================================
#  BRAIN - Gemini API call
# ============================================================
def brain(prompt, api_key):
    """Send prompt to Gemini, return reply text (or friendly error)."""
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{MODEL}:generateContent")
    data = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            out = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            return ("Aiyo Nandhu, API key wrong / invalid pola. "
                    "Check GEMINI_API_KEY - correct key set pannunga. "
                    "Free key: https://aistudio.google.com/apikey")
        if e.code == 429:
            return ("Free limit mudinjiduchu pola Nandhu (too many requests). "
                    "Konjam wait panni try pannunga.")
        return f"Gemini error {e.code} Nandhu. Konjam apram try pannunga."
    except urllib.error.URLError:
        return "Internet illa pola Nandhu. Connection check pannunga."
    try:
        return out["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError):
        return "Reply puriyala Nandhu, marupadi kelu."



# ============================================================
#  PHOTO / IMAGE CREATION  (Gemini image model)
# ============================================================
VIDEO_NO_KEY_REPLY = (
    "Video ready panna oru free Agnes key venum Nandhu. "
    "platform.agnes-ai.com-la free key create panni, Render dashboard-la "
    "Environment-la AGNES_API_KEY-nu add pannunga (code/chat-la podaadinga!). "
    "Apram 'video: cute cat running in forest' nu sollunga.")
VIDEO_HELP_REPLY = (
    "Video enna madhiri venum Nandhu? Ipdi sollunga: "
    "'video: cute cat running in forest' - vertical reel size-la "
    "create pannuren, konjam minutes aagum.")

def parse_video_description(text):
    """Return video description if user asks for a video, else ''.
    Examples: 'video: cat running', 'create video of a sunset',
    'video create pannu cat running', 'cat running video create pannu'."""
    t = text.strip()
    m = re.match(r"(?:video|reel)\s*[:\-]\s*(.+)", t, re.I)
    if m: return m.group(1).strip()
    m = re.match(r"(?:create|make|generate)\s+(?:an?\s+)?(?:video|reel)\s+(?:of\s+)?(.+)", t, re.I)
    if m: return m.group(1).strip()
    m = re.match(r"(?:video|reel)\s+(?:create|make|generate)\s+pannu\s*[:\-]?\s*(.*)", t, re.I)
    if m and m.group(1).strip(): return m.group(1).strip()
    m = re.match(r"(.+?)\s+(?:video|reel)\s+(?:create\s+)?pannu\b.*", t, re.I)
    if m: return m.group(1).strip()
    return ""

def is_video_request(text):
    """True if user asks to create a video/reel (with or without details)."""
    if parse_video_description(text):
        return True
    low = text.lower()
    return bool(re.search(r"\b(video|reel)\b", low) and
                any(w in low for w in ("create", "make", "pannu", "seyyu", "venum", "generate")))

def _agnes_json(url, api_key, payload=None, timeout=60):
    """One Agnes API call. Returns (status_code, parsed_json_dict)."""
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers={
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.load(r)

def _video_url_from(out):
    """Finished MP4 URL may be top-level, in metadata, or nested in data."""
    if not isinstance(out, dict):
        return ""
    for holder in (out, out.get("metadata") or {}, out.get("data") or {}):
        if isinstance(holder, dict) and holder.get("url"):
            return str(holder["url"])
    data = out.get("data") or {}
    if isinstance(data, dict):
        meta = data.get("metadata") or {}
        if isinstance(meta, dict) and meta.get("url"):
            return str(meta["url"])
    return ""

def make_video(description, api_key, timeout=300, poll_interval=5):
    """Create a video via Agnes AI free promo API (submit + poll).
    Returns {url} on success or {error: friendly Tanglish} - never raises.
    Key comes only from AGNES_API_KEY env var (caller passes it in)."""
    if not api_key:
        return {"error": VIDEO_NO_KEY_REPLY}
    payload = {"model": VIDEO_MODEL, "prompt": description, "mode": "text",
               "size": "720P", "duration": "5", "aspect_ratio": "9:16"}
    try:
        _, out = _agnes_json(f"{AGNES_BASE}/v1/videos", api_key, payload)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return {"error": "Video free limit ippo full Nandhu (oru nimishathukku oru video dhaan). Konjam wait panni marupadi try pannunga."}
        if e.code in (400, 401, 403):
            return {"error": "Video create panna mudiyala Nandhu - AGNES_API_KEY wrong / permission problem pola. Render Environment-la key check pannunga."}
        return {"error": f"Video error {e.code} Nandhu. Konjam apram try pannunga."}
    except (urllib.error.URLError, TimeoutError, ValueError):
        return {"error": "Internet / video service problem pola Nandhu. Konjam apram marupadi try pannunga."}
    video_id = ""
    if isinstance(out, dict):
        video_id = str(out.get("video_id") or out.get("id") or
                       (out.get("data") or {}).get("video_id") or
                       (out.get("data") or {}).get("id") or "")
    url = _video_url_from(out)
    if url:
        return {"url": url}
    if not video_id:
        return {"error": "Video start aagala Nandhu, reply puriyala. Description maathi marupadi try pannunga."}
    poll_url = (f"{AGNES_BASE}/agnesapi?video_id="
                f"{urllib.parse.quote(video_id)}&model_name={VIDEO_MODEL}")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        time.sleep(poll_interval)
        try:
            _, out = _agnes_json(poll_url, api_key)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                continue  # polling too fast; wait and ask again
            return {"error": f"Video check panna mudiyala Nandhu (error {e.code}). Konjam apram marupadi try pannunga."}
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue  # small network hiccup; keep waiting till deadline
        status = ""
        if isinstance(out, dict):
            status = str(out.get("status") or out.get("state") or
                         (out.get("data") or {}).get("status") or "").lower()
        url = _video_url_from(out)
        if status in ("completed", "complete", "succeeded", "success", "done") and url:
            return {"url": url}
        if status in ("failed", "failure", "error", "cancelled", "canceled"):
            return {"error": "Aiyo Nandhu, video create aagala (service failed). Description konjam maathi marupadi try pannunga."}
        if url and status not in ("processing", "pending", "queued", "running", "in_progress"):
            return {"url": url}
    return {"error": "Video innum ready aagala Nandhu, romba time aagudhu. Konjam neram kalichu marupadi try pannunga."}

def parse_image_request(text):
    """Return image description if user asks for a photo, else ''.
    Examples: 'photo: cute cat', 'image create pannu cute cat',
    'cute cat photo create pannu', 'create image of a sunset'."""
    t = text.strip()
    m = re.match(r"(?:photo|image|picture|padam)\s*[:\-]\s*(.+)", t, re.I)
    if m: return m.group(1).strip()
    m = re.match(r"(?:create|make|generate|draw)\s+(?:an?\s+)?(?:photo|image|picture)\s+(?:of\s+)?(.+)", t, re.I)
    if m: return m.group(1).strip()
    # 'create a human photo in blue shirt...' - words before photo/image
    m = re.match(r"(?:create|make|generate)\s+(?:an?\s+)?(.+?\b(?:photo|image|picture)\b.*)", t, re.I)
    if m: return m.group(1).strip()
    m = re.match(r"(?:photo|image|picture|padam)\s+(?:create|make|generate)\s+pannu\s*[:\-]?\s*(.*)", t, re.I)
    if m and m.group(1).strip(): return m.group(1).strip()
    m = re.match(r"(.+?)\s+(?:photo|image|picture|padam)\s+(?:create\s+)?pannu\b.*", t, re.I)
    if m: return m.group(1).strip()
    m = re.match(r"draw\s+(.+)", t, re.I)
    if m: return m.group(1).strip()
    return ""

def make_image(description, api_key):
    """Call Gemini image model. Returns dict: {mime, data_b64, text} or {error}."""
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{IMAGE_MODEL}:generateContent")
    body = {"contents": [{"parts": [{"text": "Create an image: " + description}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            out = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return {"error": "Photo free limit mudinjiduchu pola Nandhu. Konjam wait panni try pannunga, illa free plan-la image block aagalam."}
        if e.code in (400, 401, 403):
            return {"error": "Photo create panna mudiyala Nandhu - API key / permission problem pola. Key check pannunga; free plan-la image allow aagama kooda irukkalam."}
        return {"error": f"Photo error {e.code} Nandhu. Konjam apram try pannunga."}
    except urllib.error.URLError:
        return {"error": "Internet illa pola Nandhu. Connection check panni photo marupadi kelu."}
    try:
        parts = out["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        return {"error": "Photo reply puriyala Nandhu, marupadi try pannunga."}
    text = " ".join(p.get("text", "") for p in parts).strip()
    for part in parts:
        inline = part.get("inlineData") or part.get("inline_data") or {}
        if inline.get("data"):
            return {"mime": inline.get("mimeType") or inline.get("mime_type") or "image/png",
                    "data_b64": inline["data"], "text": text}
    return {"error": text or "Photo varala Nandhu, description maathi try pannunga."}

def make_image_agnes(description, agnes_key):
    """Call Agnes free image model. Returns {url} or {mime, data_b64} or {error}."""
    body = {"model": "agnes-image-2.5-flash", "prompt": description,
            "size": "1024x1024", "n": 1}
    req = urllib.request.Request("https://apihub.agnes-ai.com/v1/images/generations",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {agnes_key}"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            out = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return {"error": "Photo free limit konjam wait pannunga Nandhu, oru nimisham kalichu try pannunga."}
        return {"error": f"Photo error {e.code} Nandhu. Agnes key check panni marupadi try pannunga."}
    except urllib.error.URLError:
        return {"error": "Internet illa pola Nandhu. Connection check panni photo marupadi kelu."}
    try:
        item = out["data"][0]
    except (KeyError, IndexError, TypeError):
        return {"error": "Photo reply puriyala Nandhu, marupadi try pannunga."}
    if item.get("url"):
        return {"url": item["url"]}
    if item.get("b64_json"):
        return {"mime": "image/png", "data_b64": item["b64_json"]}
    return {"error": "Photo varala Nandhu, description maathi try pannunga."}

def save_image_file(result):
    """Save image beside script, return file path."""
    ext = ".jpg" if "jpeg" in result["mime"] or "jpg" in result["mime"] else ".png"
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = os.path.join(HERE, f"pika-photo-{stamp}{ext}")
    with open(path, "wb") as f:
        f.write(base64.b64decode(result["data_b64"]))
    return path

# ============================================================
#  MAIN CHAT LOOP
# ============================================================
def main():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("=" * 56)
        print(f"  {AGENT_NAME} start aaga API key venum, Nandhu!")
        print("  1) Free key edu: https://aistudio.google.com/apikey")
        print("  2) Windows terminal-la type pannu:")
        print("       set GEMINI_API_KEY=your_key_here")
        print("  3) Apram run pannu:  python agent.py")
        print("  (Key-a yarukkum share pannaadha, chat-layum podaatha!)")
        print("=" * 56)
        return

    memory = load_memory()
    print(f"{AGENT_NAME} ready, Nandhu! Enna help venum? (type 'bye' to exit)")
    if memory:
        print(f"(Old memory {len(memory)} messages load panniten)")

    while True:
        try:
            user = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user:
            continue
        if user.lower() in ("bye", "exit", "quit"):
            print(f"{AGENT_NAME}: Bye Nandhu, paakalaam!")
            break

        # Video: Agnes AI free promo API (needs AGNES_API_KEY env var).
        if is_video_request(user):
            vid_desc = parse_video_description(user)
            if not vid_desc:
                reply = VIDEO_HELP_REPLY
            else:
                print(f"{AGENT_NAME}: Video create pannuren Nandhu, konjam minutes aagum, wait...")
                result = make_video(vid_desc, os.environ.get("AGNES_API_KEY", "").strip())
                reply = (f"Video ready Nandhu! {result['url']}" if "url" in result
                         else result["error"])
            print(f"{AGENT_NAME}: {reply}")
            memory += [f"Nandhu: {user}", f"{AGENT_NAME}: {reply}"]
            save_memory(memory); continue
        # Photo: create + save file beside script.
        img_desc = parse_image_request(user)
        if img_desc:
            print(f"{AGENT_NAME}: Photo create pannuren Nandhu, wait...")
            result = make_image(img_desc, api_key)
            if "error" in result:
                reply = result["error"]
            else:
                try:
                    path = save_image_file(result)
                    reply = f"Photo ready Nandhu! Saved: {path}"
                except (OSError, ValueError):
                    reply = "Photo vandhuduchu aana save panna mudiyala Nandhu."
            print(f"{AGENT_NAME}: {reply}")
            memory += [f"Nandhu: {user}", f"{AGENT_NAME}: {reply}"]
            save_memory(memory); continue
        tool_result = run_tools(user)
        prompt = SYSTEM_PROMPT + "\n\n"
        if memory:
            prompt += "Old conversation:\n" + "\n".join(memory[-8:]) + "\n\n"
        prompt += f"Nandhu: {user}\n"
        if tool_result:
            prompt += f"[Tool result: {tool_result}]\n"
        prompt += f"{AGENT_NAME}:"

        reply = brain(prompt, api_key)
        print(f"{AGENT_NAME}: {reply}")

        memory += [f"Nandhu: {user}", f"{AGENT_NAME}: {reply}"]
        save_memory(memory)


if __name__ == "__main__":
    sys.exit(main())
