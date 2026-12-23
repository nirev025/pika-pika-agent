PIKA PIKA - Nandhu's own AI agent (v2)
====================================
"PIKA PIKA" is only a working name. Change AGENT_NAME in agent.py anytime.
Needs: Python 3 only. No pip installs.

STEP 1 - Free API key (one time)
  Go to https://aistudio.google.com/apikey and create a free key (no card).
  Copy it and keep it safe. NEVER share it, never paste it in chat.

STEP 2 - Open terminal in this folder
  Windows: open this folder, click the address bar, type  cmd  and press Enter.

STEP 3 - Set your key (every time you open a new terminal)
  set GEMINI_API_KEY=your_key_here

STEP 4 - Run your agent
  python agent.py

STEP 5 - Chat! Try these:
  Vanakkam, nee yaaru?
  Ippo time enna?
  note: naalaiku exam padikkanum
  En notes ellam kaattu
  25 * 4 + 10 enna?
  bye

What PIKA PIKA can do
------------------
- Tanglish-friendly chat (Tamil + English mix), powered by free Gemini
- Date / time tool
- Save notes  -> notes.txt   (created beside agent.py)
- List notes  -> reads notes.txt back to you
- Calculator  -> simple maths like 150 / 3, (20+5)*2
- Memory      -> memory.json remembers your last chats between runs

Problems?
---------
- "API key venum" message  -> you forgot Step 3 in this terminal window.
- "API key wrong / invalid" -> key copy wrong. Copy again from AI Studio,
                               then redo Step 3 carefully (no spaces).
- "Free limit" message      -> wait a little, then try again.
- "Internet illa"           -> check your internet connection.

Note: notes.txt and memory.json are YOUR files. Delete them anytime
to clear notes / memory. PIKA PIKA will make fresh ones.

WEB CHAT + FREE RENDER HOSTING
------------------------------
Files: app.py (web chat), render.yaml, requirements.txt (empty - stdlib only)

Run web chat on your PC:
  set GEMINI_API_KEY=your_key_here
  python app.py
  Open http://localhost:8000 in browser.

Put it online free on Render:
  1) Put this folder in a GitHub repo (agent.py, app.py, render.yaml,
     requirements.txt). NEVER put your API key in GitHub/code.
  2) Go to render.com -> sign up free -> New -> Blueprint -> pick the repo.
     (Or New -> Web Service, start command: python app.py)
  3) In Render dashboard: your service -> Environment ->
     Add GEMINI_API_KEY = your key. Save. (Key lives only there.)
  4) Deploy. Render gives a link like https://pika-pika-agent.onrender.com
  5) Open link, chat with PIKA PIKA from phone/PC anywhere!

Note: free Render sleeps after ~15 min no use; first open takes ~1 min
to wake. Web memory/notes reset when server restarts - normal for free.

PHOTO CREATION (new)
--------------------
Say:  photo: cute cat in forest
  or: image create pannu sunset beach
  or: cute dog photo create pannu
PC version saves pika-photo-YYYYMMDD-HHMMSS.png beside agent.py.
Web version shows the photo inside the chat page.
Uses Gemini image model gemini-2.5-flash-image with same GEMINI_API_KEY.
Note: free plan / free limit may block or limit photos - agent will say so
in Tanglish if that happens. Wait and try again, or check AI Studio quota.

VIDEO CREATION (new - free Agnes AI promo)
------------------------------------------
Say:  video: cute cat running in forest
  or: create video of a sunset beach
Web version shows the video player inside the chat page.
PC version prints the video link (open it in browser to watch/save).
Videos are vertical 9:16 (reel size), 720P, about 5 seconds, and take
a few minutes to create - wait patiently after sending.

One-time setup (free, no card):
  1) Go to https://platform.agnes-ai.com and create a free API key.
     NEVER share it, never paste it in chat.
  2) Render: your service -> Environment -> Add
     AGNES_API_KEY = your Agnes key. Save (service redeploys itself).
  3) PC version: set AGNES_API_KEY=your_key_here  before python agent.py

Honest limits: Agnes video (agnes-video-2.5-flash) is a limited-time
free promotion, roughly 1 video per minute. The free offer may end or
change anytime; if it does, PIKA PIKA will say so in Tanglish instead
of faking a video. Google Veo is still paid-only, not used here.
