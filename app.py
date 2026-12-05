
import os
import json
import time
import secrets
import hashlib
import threading
import requests
from flask import Flask, render_template, request, jsonify, send_from_directory, Response
from flask_cors import CORS
from google import genai
from google.genai import types

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024
CORS(app)

API_KEY = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=API_KEY) if API_KEY else None

SYSTEM_INSTRUCTION = (
    "আপনি Nasmul AI, Gemini-এর মতো একজন অত্যন্ত দক্ষ, বুদ্ধিমান ও বহুমুখী এআই সহকারী। "
    "আপনি বাংলা ও ইংরেজিসহ পৃথিবীর সব ভাষায় উত্তর, কোডিং, রচনা, অনুবাদ, সারসংক্ষেপ, সাধারণ জ্ঞান, "
    "এবং আপলোড করা ছবি, ভিডিও, অডিও ও ডকুমেন্ট বিশ্লেষণ করতে পারেন। "
    "বিশেষ নির্দেশনা (গণিত/অঙ্ক): কোনো অঙ্ক বা গণিতের প্রশ্ন দিলে সবসময় বাংলাদেশের পাঠ্যবই ও Gemini-এর মতো "
    "শুদ্ধ বাংলায় ধাপে ধাপে সমাধান করবেন—যেমন: 'দেওয়া আছে:', 'সূত্র:', 'সমাধান:' এবং শেষে 'উত্তর:'। "
    "অঙ্কে $ বা LaTeX কোড ব্যবহার করবেন না; সরাসরি পরিষ্কার চিহ্ন (+, -, ×, ÷, =, √) ব্যবহার করুন।"
)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024
UPLOAD_DIR = "/tmp/nasmul_uploads"
DB_FILE = "/tmp/nasmul_db.json"
os.makedirs(UPLOAD_DIR, exist_ok=True)

DATA_LOCK = threading.Lock()
CALL_SIGNALS = {}
SHARED_CHATS = {}
OTP_STORE = {}
OTP_TTL_SECONDS = 120


def hash_pw(pw):
    return hashlib.sha256(str(pw).encode("utf-8")).hexdigest()


DEFAULT_USERS = {
    "1": {
        "id": "1", "name": "মো:নাজমুল হক নাহিদ", "handle": "@nasmul_official", "contact": "@nasmul_official",
        "password_hash": hash_pw("12345678"), "bio": "ডিজিটাল ক্রিয়েটর ও ডেভেলপার 🚀",
        "education": "বাংলাদেশ", "work": "সফটওয়্যার ডেভেলপার",
        "avatar": "https://placehold.co/150x150/3b82f6/ffffff?text=N",
        "cover": "https://placehold.co/1200x400/3b82f6/ffffff?text=Nasmul+Cover",
        "active": True, "friends": ["2"], "requests": ["3"],
    },
    "2": {
        "id": "2", "name": "রাফি আহমেদ", "handle": "@rafi_tech", "contact": "@rafi_tech",
        "password_hash": hash_pw("12345678"), "bio": "টেক ও এআই প্রেমী 💻",
        "education": "ঢাকা বিশ্ববিদ্যালয়", "work": "টেক ব্লগার",
        "avatar": "https://placehold.co/150x150/10b981/ffffff?text=R",
        "cover": "https://placehold.co/1200x400/10b981/ffffff?text=Rafi",
        "active": True, "friends": ["1"], "requests": [],
    },
    "3": {
        "id": "3", "name": "তাসনিম জাহান", "handle": "@tasnim_art", "contact": "@tasnim_art",
        "password_hash": hash_pw("12345678"), "bio": "কবিতা ও সংগীত শিল্পী 🎵",
        "education": "রাজশাহী কলেজ", "work": "সংগীত শিল্পী",
        "avatar": "https://placehold.co/150x150/ec4899/ffffff?text=T",
        "cover": "https://placehold.co/1200x400/ec4899/ffffff?text=Tasnim",
        "active": False, "friends": [], "requests": [],
    },
}

DEFAULT_POSTS = [
    {
        "id": 1, "authorId": "1", "name": "মো:নাজমুল হক নাহিদ", "time": "এইমাত্র", "category": "সাধারণ",
        "title": "Nasmul প্ল্যাটফর্ম লঞ্চ", "text": "Allah is almighty. আমাদের নতুন Nasmul প্ল্যাটফর্ম এখন আরও শক্তিশালী! 🚀",
        "views": 124, "tagged": [], "reactions": {"like": 15, "love": 5, "haha": 1, "wow": 3, "sad": 0},
        "userReactions": {}, "comments": [{"author": "রাফি আহমেদ", "text": "দারুণ হয়েছে ভাই!"}],
    },
    {
        "id": 2, "authorId": "2", "name": "রাফি আহমেদ", "time": "১ ঘণ্টা আগে", "category": "ভিডিও",
        "title": "নাজমুল ডেমো ভিডিও", "text": "আমার নতুন টেক ভিডিওটি দেখুন এবং ডাউনলোড করুন!",
        "mediaUrl": "https://www.w3schools.com/html/mov_bbb.mp4", "mediaType": "video", "mediaName": "নাজমুল_টেক_ভিডিও.mp4",
        "views": 89, "tagged": ["মো:নাজমুল হক নাহিদ"], "reactions": {"like": 10, "love": 4, "haha": 0, "wow": 2, "sad": 0},
        "userReactions": {}, "comments": [],
    },
    {
        "id": 3, "authorId": "3", "name": "তাসনিম জাহান", "time": "২ ঘণ্টা আগে", "category": "শর্ট",
        "title": "প্রকৃতির শর্ট ভিডিও", "text": "সুন্দর প্রকৃতির শর্ট ক্লিপ 🌸",
        "mediaUrl": "https://www.w3schools.com/html/mov_bbb.mp4", "mediaType": "video", "mediaName": "short_nature.mp4",
        "views": 210, "tagged": [], "reactions": {"like": 32, "love": 14, "haha": 0, "wow": 5, "sad": 0},
        "userReactions": {}, "comments": [],
    },
]

DEFAULT_NOTIFS = {
    "1": [{"id": 1, "title": "তাসনিম জাহান আপনাকে ফ্রেন্ড রিকোয়েস্ট পাঠিয়েছেন", "desc": "প্রোফাইলে গিয়ে Accept করুন।", "time": "এইমাত্র", "unread": True, "icon": "fa-user-plus text-blue-600", "linkTab": "profile", "linkTarget": "friends"}]
}



DATABASE_URL = os.environ.get("DATABASE_URL")


def _pg_conn():
    if not DATABASE_URL:
        return None
    import psycopg2
    return psycopg2.connect(DATABASE_URL)


def _init_pg():
    conn = _pg_conn()
    if not conn:
        return
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("CREATE TABLE IF NOT EXISTS nasmul_state (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    finally:
        conn.close()


def load_db():
    if DATABASE_URL:
        try:
            _init_pg()
            conn = _pg_conn()
            with conn.cursor() as cur:
                cur.execute("SELECT payload FROM nasmul_state WHERE id='main'")
                row = cur.fetchone()
            conn.close()
            if row:
                data = json.loads(row[0])
                return data.get("users", DEFAULT_USERS), data.get("posts", DEFAULT_POSTS), data.get("notifs", DEFAULT_NOTIFS)
        except Exception:
            pass
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("users", DEFAULT_USERS), data.get("posts", DEFAULT_POSTS), data.get("notifs", DEFAULT_NOTIFS)
        except Exception:
            pass
    return dict(DEFAULT_USERS), list(DEFAULT_POSTS), dict(DEFAULT_NOTIFS)


def save_db():
    payload_str = json.dumps({"users": USERS_DB, "posts": POSTS_DB, "notifs": NOTIFS_DB}, ensure_ascii=False)
    if DATABASE_URL:
        try:
            _init_pg()
            conn = _pg_conn()
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO nasmul_state (id, payload) VALUES ('main', %s) "
                        "ON CONFLICT (id) DO UPDATE SET payload = EXCLUDED.payload",
                        (payload_str,),
                    )
            conn.close()
        except Exception:
            pass
    try:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            f.write(payload_str)
    except Exception:
        pass


USERS_DB, POSTS_DB, NOTIFS_DB = load_db()


def public_user(u):
    return {k: v for k, v in u.items() if k != "password_hash"}


def to_bangla_digits(text):
    return str(text).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def generate_gemini_reply(query, uploaded_file=None):
    if not client:
        return "দুঃখিত, GEMINI_API_KEY সেট করা নেই।", 200
    if not query and not uploaded_file:
        return "অনুগ্রহ করে একটি প্রশ্ন লিখুন অথবা কোনো ফাইল দিন।", 200
    contents = []
    if uploaded_file and uploaded_file.filename:
        fb = uploaded_file.read()
        if len(fb) > MAX_UPLOAD_BYTES:
            return "দুঃখিত, ফাইলটি ১৫ মেগাবাইটের বেশি।", 400
        contents.append(types.Part.from_bytes(data=fb, mime_type=uploaded_file.mimetype or "application/octet-stream"))
    contents.append(query if query else "এই ফাইলটি বিশ্লেষণ করে বাংলায় বিস্তারিত বলুন।")
    try:
        r = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=contents,
            config=types.GenerateContentConfig(system_instruction=SYSTEM_INSTRUCTION, temperature=0.7),
        )
        return r.text or "উত্তর তৈরি করা যায়নি।", 200
    except Exception as e:
        return f"দুঃখিত, উত্তর দিতে সমস্যা হচ্ছে: {str(e)}", 500


@app.route("/", methods=["GET", "POST"])
def home():
    weather_info = "রৌদ্রোজ্জ্বল • তাপমাত্রা ২৫°C"
    try:
        resp = requests.get("https://api.open-meteo.com/v1/forecast?latitude=23.8103&longitude=90.4125&current=temperature_2m", timeout=3)
        if resp.status_code == 200:
            temp = resp.json().get("current", {}).get("temperature_2m")
            if temp is not None:
                weather_info = f"ঢাকা আবহাওয়া • তাপমাত্রা {to_bangla_digits(round(temp))}°C"
    except Exception:
        pass
    return render_template("index.html", weather_info=weather_info)


@app.route("/ask", methods=["POST"])
def ask_ai():
    if request.content_type and "multipart/form-data" in request.content_type:
        q = (request.form.get("message") or request.form.get("query") or "").strip()
        txt, st = generate_gemini_reply(q, request.files.get("file"))
    else:
        d = request.get_json(silent=True) or {}
        q = (d.get("message") or d.get("query") or "").strip()
        txt, st = generate_gemini_reply(q)
    return jsonify({"reply": txt, "result": txt}), st


@app.route("/api/search", methods=["POST"])
def api_search():
    d = request.get_json(silent=True) or {}
    q = (d.get("query") or d.get("message") or "").strip()
    detailed_q = f"'{q}' সম্পর্কে সহজ ও শুদ্ধ বাংলায় বিস্তারিত তথ্য, মূল পয়েন্ট ও গুরুত্বপূর্ণ উদাহরণসহ গুছিয়ে লিখুন।" if q else ""
    txt, st = generate_gemini_reply(detailed_q)
    return jsonify({"reply": txt, "result": txt}), st


@app.route("/api/upload", methods=["POST"])
def upload_media_file():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"ok": False, "error": "কোনো ফাইল পাওয়া যায়নি।"}), 400

    cloud_name = os.environ.get("CLOUDINARY_CLOUD_NAME")
    upload_preset = os.environ.get("CLOUDINARY_UPLOAD_PRESET")
    if cloud_name and upload_preset:
        try:
            r = requests.post(
                f"https://api.cloudinary.com/v1_1/{cloud_name}/auto/upload",
                data={"upload_preset": upload_preset},
                files={"file": (f.filename, f.read(), f.mimetype or "application/octet-stream")},
                timeout=30,
            )
            if r.status_code in (200, 201):
                return jsonify({"ok": True, "url": r.json().get("secure_url"), "name": f.filename})
        except Exception:
            pass

    ext = os.path.splitext(f.filename)[1].lower()
    safe_name = f"{int(time.time() * 1000)}_{secrets.token_hex(4)}{ext}"
    f.save(os.path.join(UPLOAD_DIR, safe_name))
    return jsonify({"ok": True, "url": f"/uploads/{safe_name}", "name": f.filename})


@app.route("/api/turn-config", methods=["GET"])
def turn_config():
    servers = [
        {"urls": "stun:stun.l.google.com:19302"},
        {"urls": "stun:stun1.l.google.com:19302"},
    ]
    turn_url = os.environ.get("TURN_URL")
    turn_user = os.environ.get("TURN_USERNAME")
    turn_cred = os.environ.get("TURN_CREDENTIAL")
    if turn_url:
        entry = {"urls": turn_url}
        if turn_user and turn_cred:
            entry["username"] = turn_user
            entry["credential"] = turn_cred
        servers.append(entry)
    return jsonify({"iceServers": servers})


@app.route("/api/ai/edit-image", methods=["POST"])
def ai_edit_image():
    if not client:
        return jsonify({"ok": False, "error": "GEMINI_API_KEY সেট করা নেই।"}), 400
    f = request.files.get("file")
    prompt = (request.form.get("prompt") or "Enhance this image").strip()
    if not f:
        return jsonify({"ok": False, "error": "একটি ছবি আপলোড করুন।"}), 400
    try:
        import base64
        fb = f.read()
        resp = client.models.generate_content(
            model="gemini-2.5-flash-image",
            contents=[types.Part.from_bytes(data=fb, mime_type=f.mimetype or "image/png"), prompt],
        )
        for cand in (resp.candidates or []):
            for part in (cand.content.parts or []):
                if getattr(part, "inline_data", None) and part.inline_data.data:
                    b64 = base64.b64encode(part.inline_data.data).decode("utf-8")
                    mime = part.inline_data.mime_type or "image/png"
                    return jsonify({"ok": True, "data_url": f"data:{mime};base64,{b64}"})
        return jsonify({"ok": False, "error": "এই API কী-তে AI ইমেজ এডিট অনুমোদিত নয়—ম্যানুয়াল এডিটর ব্যবহার করুন।"}), 400
    except Exception as e:
        return jsonify({"ok": False, "error": f"AI ইমেজ এডিট করা যায়নি: {str(e)}"}), 400


@app.route("/uploads/<path:filename>")
def serve_uploaded_file(filename):
    return send_from_directory(UPLOAD_DIR, filename)


# ==========================================
# OTP, AUTHENTICATION & USER DIRECTORY
# ==========================================
@app.route("/api/auth/send-otp", methods=["POST"])
def send_otp():
    data = request.get_json(silent=True) or {}
    contact = str(data.get("contact") or "").strip().lower()
    channel = str(data.get("channel") or "sms").strip().lower()
    if not contact:
        return jsonify({"ok": False, "error": "ফোন নম্বর বা ইমেইল দিন।"}), 400
    code = f"{secrets.randbelow(900000) + 100000}"
    with DATA_LOCK:
        OTP_STORE[contact] = {"code": code, "expires_at": time.time() + OTP_TTL_SECONDS, "used": False, "channel": channel}
    delivered_real = False
    tsid, ttok, tfrom = os.environ.get("TWILIO_ACCOUNT_SID"), os.environ.get("TWILIO_AUTH_TOKEN"), os.environ.get("TWILIO_FROM_NUMBER")
    if tsid and ttok and tfrom and channel in ("sms", "whatsapp"):
        try:
            r = requests.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{tsid}/Messages.json",
                auth=(tsid, ttok),
                data={"From": f"whatsapp:{tfrom}" if channel == "whatsapp" else tfrom, "To": f"whatsapp:{contact}" if channel == "whatsapp" else contact, "Body": f"Nasmul OTP: {code} (মেয়াদ ২ মিনিট)"},
                timeout=5,
            )
            delivered_real = r.status_code in (200, 201)
        except Exception:
            delivered_real = False
    res = {"ok": True, "channel": channel, "expires_in": OTP_TTL_SECONDS, "delivered_real": delivered_real}
    if not delivered_real:
        res["demo_otp"] = code
    return jsonify(res)


@app.route("/api/auth/verify-otp", methods=["POST"])
def verify_otp():
    data = request.get_json(silent=True) or {}
    contact = str(data.get("contact") or "").strip().lower()
    code = str(data.get("code") or "").strip()
    with DATA_LOCK:
        rec = OTP_STORE.get(contact)
        if not rec:
            return jsonify({"ok": False, "error": "OTP পাওয়া যায়নি।"}), 400
        if rec["used"]:
            return jsonify({"ok": False, "error": "এই OTP একবার ব্যবহার হয়ে গেছে।"}), 400
        if time.time() > rec["expires_at"]:
            return jsonify({"ok": False, "error": "২ মিনিট পার হওয়ায় OTP-এর মেয়াদ শেষ।"}), 400
        if rec["code"] != code:
            return jsonify({"ok": False, "error": "ভুল OTP কোড।"}), 400
        rec["used"] = True
    return jsonify({"ok": True})


@app.route("/api/auth/signup", methods=["POST"])
def auth_signup():
    d = request.get_json(silent=True) or {}
    name = str(d.get("name") or "").strip()
    contact = str(d.get("contact") or "").strip().lower()
    password = str(d.get("password") or "")
    if not name or not contact or len(password) < 8:
        return jsonify({"ok": False, "error": "সঠিক নাম, নম্বর/ইমেইল ও কমপক্ষে ৮ অক্ষরের পাসওয়ার্ড দিন।"}), 400
    with DATA_LOCK:
        for u in USERS_DB.values():
            if u.get("contact", "").lower() == contact or u.get("handle", "").lower() == contact:
                return jsonify({"ok": False, "error": "এই নম্বর বা ইমেইল দিয়ে আগেই অ্যাকাউন্ট খোলা হয়েছে।"}), 400
        uid = str(int(time.time() * 1000))
        user = {
            "id": uid, "name": name, "handle": contact, "contact": contact,
            "password_hash": hash_pw(password), "dob": d.get("dob", ""), "gender": d.get("gender", ""),
            "bio": d.get("bio") or f"{d.get('gender', '')} • Nasmul ব্যবহারকারী",
            "education": d.get("education", ""), "work": d.get("work", ""),
            "avatar": f"https://placehold.co/150x150/6366f1/ffffff?text={name[0].upper()}",
            "cover": "https://placehold.co/1200x400/6366f1/ffffff?text=Nasmul+Profile",
            "active": True, "friends": [], "requests": [],
        }
        USERS_DB[uid] = user
        save_db()
        return jsonify({"ok": True, "user": public_user(user)})


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    d = request.get_json(silent=True) or {}
    contact = str(d.get("contact") or "").strip().lower()
    password = str(d.get("password") or "")
    if not contact or len(password) < 8:
        return jsonify({"ok": False, "error": "ফোন/ইমেইল ও কমপক্ষে ৮ অক্ষরের পাসওয়ার্ড দিন।"}), 400
    pw_h = hash_pw(password)
    with DATA_LOCK:
        for u in USERS_DB.values():
            if (u.get("contact", "").lower() == contact or u.get("handle", "").lower() == contact) and u["password_hash"] == pw_h:
                return jsonify({"ok": True, "user": public_user(u)})
    return jsonify({"ok": False, "error": "ফোন/ইমেইল বা পাসওয়ার্ড সঠিক নয়।"}), 401


@app.route("/api/users/list", methods=["GET"])
def users_list():
    with DATA_LOCK:
        return jsonify({"users": [public_user(u) for u in USERS_DB.values()]})


@app.route("/api/users/update", methods=["POST"])
def users_update():
    d = request.get_json(silent=True) or {}
    uid = str(d.get("id") or "")
    with DATA_LOCK:
        u = USERS_DB.get(uid)
        if not u:
            return jsonify({"ok": False}), 404
        for field in ("name", "bio", "education", "work", "avatar", "cover", "active"):
            if field in d and d[field] is not None:
                u[field] = d[field]
        save_db()
        return jsonify({"ok": True, "user": public_user(u)})


@app.route("/api/friends/action", methods=["POST"])
def friends_action():
    d = request.get_json(silent=True) or {}
    action, me_id, target_id = d.get("action"), str(d.get("me_id") or ""), str(d.get("target_id") or "")
    with DATA_LOCK:
        me, target = USERS_DB.get(me_id), USERS_DB.get(target_id)
        if not me or not target:
            return jsonify({"ok": False}), 404
        if action == "request":
            if me_id not in target["requests"] and me_id not in target["friends"]:
                target["requests"].append(me_id)
                NOTIFS_DB.setdefault(target_id, []).insert(0, {
                    "id": int(time.time() * 1000), "title": f"{me['name']} আপনাকে ফ্রেন্ড রিকোয়েস্ট পাঠিয়েছেন",
                    "desc": "Accept বা মুছুন।", "time": "এইমাত্র", "unread": True, "icon": "fa-user-plus text-blue-600",
                    "linkTab": "profile", "linkTarget": "friends"
                })
        elif action == "accept":
            me["requests"] = [i for i in me["requests"] if i != target_id]
            if target_id not in me["friends"]:
                me["friends"].append(target_id)
            if me_id not in target["friends"]:
                target["friends"].append(me_id)
        elif action == "reject":
            me["requests"] = [i for i in me["requests"] if i != target_id]
        save_db()
        return jsonify({"ok": True, "users": [public_user(u) for u in USERS_DB.values()]})


# ==========================================
# SHARED POSTS & NOTIFICATIONS
# ==========================================
@app.route("/api/posts", methods=["GET", "POST"])
def handle_posts():
    if request.method == "GET":
        with DATA_LOCK:
            return jsonify({"posts": list(POSTS_DB)})
    d = request.get_json(silent=True) or {}
    action = d.get("action", "create")
    with DATA_LOCK:
        if action == "create":
            POSTS_DB.insert(0, d.get("post"))
        elif action == "delete":
            pid, uid = d.get("id"), str(d.get("user_id") or "")
            POSTS_DB[:] = [p for p in POSTS_DB if not (p["id"] == pid and str(p.get("authorId")) == uid)]
        elif action == "edit":
            pid, uid = d.get("id"), str(d.get("user_id") or "")
            for p in POSTS_DB:
                if p["id"] == pid and str(p.get("authorId")) == uid:
                    p["title"] = d.get("title", p.get("title", ""))
                    p["text"] = d.get("text", p.get("text", ""))
                    p["category"] = d.get("category", p.get("category", "সাধারণ"))
        elif action == "react":
            pid, uid, rtype = d.get("id"), str(d.get("user_id") or ""), d.get("type")
            for p in POSTS_DB:
                if p["id"] == pid:
                    prev = p.setdefault("userReactions", {}).get(uid)
                    if prev == rtype:
                        p["reactions"][rtype] = max(0, p["reactions"].get(rtype, 1) - 1)
                        del p["userReactions"][uid]
                    else:
                        if prev:
                            p["reactions"][prev] = max(0, p["reactions"].get(prev, 1) - 1)
                        p["reactions"][rtype] = p["reactions"].get(rtype, 0) + 1
                        p["userReactions"][uid] = rtype
        elif action == "comment":
            pid = d.get("id")
            for p in POSTS_DB:
                if p["id"] == pid:
                    p.setdefault("comments", []).append({"author": d.get("author"), "text": d.get("text")})
        elif action == "tag":
            pid, uid = d.get("id"), str(d.get("user_id") or "")
            for p in POSTS_DB:
                if p["id"] == pid and str(p.get("authorId")) == uid:
                    p.setdefault("tagged", []).append(d.get("tag_name"))
        save_db()
        return jsonify({"ok": True, "posts": list(POSTS_DB)})


@app.route("/api/notifications", methods=["GET", "POST"])
def handle_notifications():
    if request.method == "GET":
        uid = str(request.args.get("user_id") or "")
        with DATA_LOCK:
            return jsonify({"notifications": list(NOTIFS_DB.get(uid, []))})
    d = request.get_json(silent=True) or {}
    uid = str(d.get("user_id") or "")
    action = d.get("action", "add")
    with DATA_LOCK:
        lst = NOTIFS_DB.setdefault(uid, [])
        if action == "add":
            lst.insert(0, {
                "id": int(time.time() * 1000), "title": d.get("title"), "desc": d.get("desc", ""),
                "time": "এইমাত্র", "unread": True, "icon": d.get("icon", "fa-bell text-blue-600"),
                "linkTab": d.get("linkTab", "home"), "linkTarget": d.get("linkTarget", "")
            })
        elif action == "read_all":
            for n in lst:
                n["unread"] = False
        elif action == "clear":
            NOTIFS_DB[uid] = []
        save_db()
        return jsonify({"ok": True, "notifications": list(NOTIFS_DB.get(uid, []))})


# ==========================================
# WebRTC CALL SIGNALING & CHAT (With Notifs + Long-Press Delete)
# ==========================================
SIGNAL_FILE = "/tmp/nasmul_signals.json"


def _read_signals():
    if os.path.exists(SIGNAL_FILE):
        try:
            with open(SIGNAL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _write_signals(data):
    try:
        with open(SIGNAL_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass


@app.route("/api/auth/restore", methods=["POST"])
def auth_restore():
    d = request.get_json(silent=True) or {}
    u = d.get("user")
    if not u or not u.get("id"):
        return jsonify({"ok": False}), 400
    with DATA_LOCK:
        uid = str(u["id"])
        if uid not in USERS_DB:
            u.setdefault("password_hash", hash_pw("12345678"))
            USERS_DB[uid] = u
            save_db()
    return jsonify({"ok": True})


@app.route("/api/call/signal", methods=["POST"])
def send_call_signal():
    data = request.get_json(silent=True) or {}
    target_id = str(data.get("to") or "").strip()
    if not target_id:
        return jsonify({"ok": False}), 400
    data["ts"] = time.time()
    with DATA_LOCK:
        sigs = _read_signals()
        sigs.setdefault(target_id, []).append(data)
        sigs[target_id] = sigs[target_id][-30:]
        _write_signals(sigs)
    return jsonify({"ok": True})


@app.route("/api/call/poll", methods=["GET"])
def poll_call_signals():
    user_id = str(request.args.get("user_id") or "").strip()
    if not user_id:
        return jsonify({"signals": []})
    with DATA_LOCK:
        sigs = _read_signals()
        user_sigs = sigs.pop(user_id, [])
        _write_signals(sigs)
    return jsonify({"signals": user_sigs})


@app.route("/api/chat/send", methods=["POST"])
def relay_chat_send():
    data = request.get_json(silent=True) or {}
    room = str(data.get("room") or "").strip()
    to_user = str(data.get("to_user") or "").strip()
    if not room:
        return jsonify({"ok": False}), 400
    msg = data.get("msg") or {}
    msg["seen"] = False
    with DATA_LOCK:
        SHARED_CHATS.setdefault(room, []).append(msg)
        SHARED_CHATS[room] = SHARED_CHATS[room][-100:]
        if to_user:
            NOTIFS_DB.setdefault(to_user, []).insert(0, {
                "id": int(time.time() * 1000),
                "title": f"{msg.get('senderName', 'বন্ধু')} নতুন মেসেজ পাঠিয়েছেন",
                "desc": (msg.get("text") or "মিডিয়া")[:50],
                "time": "এইমাত্র", "unread": True, "icon": "fa-comment text-blue-600",
                "linkTab": "chat", "linkTarget": str(msg.get("senderId") or "")
            })
            save_db()
    return jsonify({"ok": True})


@app.route("/api/chat/poll", methods=["GET"])
def relay_chat_poll():
    room = str(request.args.get("room") or "").strip()
    viewer_id = str(request.args.get("viewer_id") or "").strip()
    if not room:
        return jsonify({"messages": []})
    with DATA_LOCK:
        msgs = SHARED_CHATS.get(room, [])
        if viewer_id:
            for m in msgs:
                if str(m.get("senderId")) != viewer_id:
                    m["seen"] = True
        return jsonify({"messages": list(msgs)})



TYPING_STATE = {}  # room -> {user_id: ts}


@app.route("/api/chat/typing", methods=["POST", "GET"])
def chat_typing():
    if request.method == "POST":
        d = request.get_json(silent=True) or {}
        room, uid = str(d.get("room") or ""), str(d.get("user_id") or "")
        if room and uid:
            with DATA_LOCK:
                TYPING_STATE.setdefault(room, {})[uid] = time.time()
        return jsonify({"ok": True})
    room = str(request.args.get("room") or "")
    viewer = str(request.args.get("viewer_id") or "")
    now = time.time()
    active_typers = []
    with DATA_LOCK:
        for uid, ts in list(TYPING_STATE.get(room, {}).items()):
            if uid != viewer and (now - ts) < 4.0:
                u = USERS_DB.get(uid)
                if u:
                    active_typers.append(u["name"])
    return jsonify({"typers": active_typers})


@app.route("/api/chat/react", methods=["POST"])
def chat_react():
    d = request.get_json(silent=True) or {}
    room, msg_id, emoji = str(d.get("room") or ""), d.get("msg_id"), d.get("emoji")
    with DATA_LOCK:
        for m in SHARED_CHATS.get(room, []):
            if m.get("id") == msg_id:
                m["reaction"] = "" if m.get("reaction") == emoji else emoji
                break
        return jsonify({"ok": True, "messages": list(SHARED_CHATS.get(room, []))})


@app.route("/api/chat/delete", methods=["POST"])
def relay_chat_delete():
    data = request.get_json(silent=True) or {}
    room = str(data.get("room") or "").strip()
    with DATA_LOCK:
        SHARED_CHATS[room] = []
    return jsonify({"ok": True})


# ==========================================
# FREE PWA ROUTES (Offline Cache Enabled)
# ==========================================
@app.route("/manifest.json")
def pwa_manifest():
    return jsonify({
        "name": "Nasmul - নাজমুল অ্যাপ",
        "short_name": "Nasmul",
        "description": "Nasmul Social, Search, Messenger & AI Studio",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": "#2563eb",
        "icons": [
            {"src": "/icon.svg", "sizes": "192x192", "type": "image/svg+xml", "purpose": "any maskable"},
            {"src": "/icon.svg", "sizes": "512x512", "type": "image/svg+xml", "purpose": "any maskable"}
        ]
    })


@app.route("/icon.svg")
def pwa_icon():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#2563eb"/><stop offset="100%" stop-color="#9333ea"/></linearGradient></defs>
  <rect width="512" height="512" rx="110" fill="url(#g)"/>
  <text x="50%" y="56%" dominant-baseline="middle" text-anchor="middle" fill="#ffffff" font-family="Arial, sans-serif" font-weight="bold" font-size="290">N</text>
</svg>"""
    return Response(svg, mimetype="image/svg+xml")


@app.route("/sw.js")
def pwa_sw():
    sw_code = """const CACHE_NAME = 'nasmul-offline-v2';
const ASSETS = ['/', '/manifest.json', '/icon.svg'];
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE_NAME).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => { e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  e.respondWith(
    fetch(e.request).then((res) => {
      const clone = res.clone();
      caches.open(CACHE_NAME).then((c) => c.put(e.request, clone));
      return res;
    }).catch(() => caches.match(e.request).then((r) => r || caches.match('/')))
  );
});"""
    return Response(sw_code, mimetype="application/javascript")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
