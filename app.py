
import os
import time
import threading
import requests
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
from google import genai
from google.genai import types

app = Flask(__name__)
CORS(app)

API_KEY = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=API_KEY) if API_KEY else None

SYSTEM_INSTRUCTION = (
    "আপনি Nasmul AI, নাজমুল প্ল্যাটফর্মের একজন সহায়ক ও বুদ্ধিমান এআই সহকারী। "
    "ব্যবহারকারীর প্রশ্নের উত্তর এবং আপলোড করা ছবি, ভিডিও, অডিও বা ডকুমেন্টের বিশ্লেষণ ও সংশোধন "
    "সহজ, সুন্দর এবং নির্ভুল বাংলায় দিন। "
    "বিশেষ নির্দেশনা (গণিত/অঙ্ক): কোনো অঙ্ক বা গণিতের প্রশ্ন দিলে সবসময় বাংলাদেশের পাঠ্যবই ও Gemini-এর মতো "
    "শুদ্ধ বাংলায় ধাপে ধাপে সমাধান করবেন—যেমন: 'দেওয়া আছে:', 'সূত্র:', 'সমাধান:' এবং শেষে 'উত্তর:'। "
    "অঙ্কে $ বা LaTeX কোড (যেমন \\frac বা \\times) ব্যবহার করবেন না; সরাসরি পরিষ্কার চিহ্ন (+, -, ×, ÷, =, √) "
    "এবং সহজ বাংলা ভাষা ব্যবহার করুন যাতে শিক্ষার্থীরা সহজে বুঝতে পারে।"
)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024

# In-memory WebRTC Call Signaling & Real-time Chat Relay
SIGNAL_LOCK = threading.Lock()
CALL_SIGNALS = {}   # target_user_id -> list of signal dicts
SHARED_CHATS = {}   # room_key -> list of message dicts


def to_bangla_digits(text):
    bn_digits = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
    return str(text).translate(bn_digits)


def generate_gemini_reply(query, uploaded_file=None):
    if not client:
        return "দুঃখিত, GEMINI_API_KEY সেট করা নেই।", 200

    if not query and not uploaded_file:
        return "অনুগ্রহ করে একটি প্রশ্ন লিখুন অথবা কোনো ফাইল দিন।", 200

    contents = []
    if uploaded_file and uploaded_file.filename:
        file_bytes = uploaded_file.read()
        if len(file_bytes) > MAX_UPLOAD_BYTES:
            return "দুঃখিত, ফাইলটির সাইজ ১৫ মেগাবাইটের বেশি হওয়ায় প্রসেস করা যাচ্ছে না।", 400
        mime_type = uploaded_file.mimetype or "application/octet-stream"
        contents.append(types.Part.from_bytes(data=file_bytes, mime_type=mime_type))

    prompt_text = query if query else "এই ফাইলটি বিশ্লেষণ করে বাংলায় বিস্তারিত বলুন।"
    contents.append(prompt_text)

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.7,
            ),
        )
        reply_text = response.text or "উত্তর তৈরি করা যায়নি, আবার চেষ্টা করুন।"
        return reply_text, 200
    except Exception as e:
        return f"দুঃখিত, উত্তর দিতে সমস্যা হচ্ছে: {str(e)}", 500


@app.route("/", methods=["GET", "POST"])
def home():
    weather_info = "রৌদ্রোজ্জ্বল • তাপমাত্রা ২৫°C"
    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast?latitude=23.8103&longitude=90.4125&current=temperature_2m",
            timeout=3,
        )
        if resp.status_code == 200:
            data = resp.json()
            temp = data.get("current", {}).get("temperature_2m")
            if temp is not None:
                weather_info = f"ঢাকা আবহাওয়া • তাপমাত্রা {to_bangla_digits(round(temp))}°C"
    except Exception:
        pass
    return render_template("index.html", weather_info=weather_info)


@app.route("/ask", methods=["POST"])
def ask_ai():
    if request.content_type and "multipart/form-data" in request.content_type:
        query = (request.form.get("message") or request.form.get("query") or "").strip()
        uploaded_file = request.files.get("file")
        reply_text, status = generate_gemini_reply(query, uploaded_file)
    else:
        req_data = request.get_json(silent=True) or {}
        query = (req_data.get("message") or req_data.get("query") or "").strip()
        reply_text, status = generate_gemini_reply(query)
    return jsonify({"reply": reply_text, "result": reply_text}), status


@app.route("/api/search", methods=["POST"])
def api_search():
    req_data = request.get_json(silent=True) or {}
    query = (req_data.get("query") or req_data.get("message") or "").strip()
    reply_text, status = generate_gemini_reply(query)
    return jsonify({"reply": reply_text, "result": reply_text}), status


# ==========================================
# WebRTC CALL SIGNALING & REAL-TIME CHAT
# ==========================================
@app.route("/api/call/signal", methods=["POST"])
def send_call_signal():
    data = request.get_json(silent=True) or {}
    target_id = str(data.get("to") or "").strip()
    if not target_id:
        return jsonify({"ok": False}), 400
    data["ts"] = time.time()
    with SIGNAL_LOCK:
        CALL_SIGNALS.setdefault(target_id, []).append(data)
        # Keep only recent 25 signals per user
        CALL_SIGNALS[target_id] = CALL_SIGNALS[target_id][-25:]
    return jsonify({"ok": True})


@app.route("/api/call/poll", methods=["GET"])
def poll_call_signals():
    user_id = str(request.args.get("user_id") or "").strip()
    if not user_id:
        return jsonify({"signals": []})
    with SIGNAL_LOCK:
        sigs = CALL_SIGNALS.pop(user_id, [])
    return jsonify({"signals": sigs})


@app.route("/api/chat/send", methods=["POST"])
def relay_chat_send():
    data = request.get_json(silent=True) or {}
    room = str(data.get("room") or "").strip()
    if not room:
        return jsonify({"ok": False}), 400
    with SIGNAL_LOCK:
        SHARED_CHATS.setdefault(room, []).append(data.get("msg"))
        SHARED_CHATS[room] = SHARED_CHATS[room][-100:]
    return jsonify({"ok": True})


@app.route("/api/chat/poll", methods=["GET"])
def relay_chat_poll():
    room = str(request.args.get("room") or "").strip()
    if not room:
        return jsonify({"messages": []})
    with SIGNAL_LOCK:
        msgs = list(SHARED_CHATS.get(room, []))
    return jsonify({"messages": msgs})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
