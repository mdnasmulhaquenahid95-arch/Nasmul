import os
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import requests
from google import genai
from google.genai import types

app = Flask(__name__)
CORS(app)

API_KEY = os.environ.get("GEMINI_API_KEY")
client = genai.Client(api_key=API_KEY) if API_KEY else None

system_instruction = """
তোমার নাম 'Nasmul AI'। তুমি নাজমুলের তৈরি একটি নিজস্ব কৃত্রিম বুদ্ধিমত্তা।
তুমি সবসময় বাংলায় এবং ইংরেজিতে অত্যন্ত সুন্দর, নির্ভুল ও বন্ধুত্বপূর্ণভাবে যেকোনো প্রশ্নের উত্তর দেবে।
"""


@app.route("/", methods=["GET", "POST"])
def home():
    weather_desc = "Roudrojjol • Tapmatra 25°C"
    try:
        res = requests.get(
            "https://api.open-meteo.com/v1/forecast?latitude=23.8103&current=temperature_2m&longitude=90.4125",
            timeout=3,
        )
        data = res.json()
        temp = data["current"]["temperature_2m"]
        weather_desc = f"Live Tapmatra: {temp}°C • আবহাওয়া ভালো আছে"
    except Exception:
        pass

    return render_template("index.html", weather=weather_desc)


def process_ai_request(req_data):
    if not req_data:
        return "দয়া করে কিছু লিখুন!"

    query = (req_data.get("message") or req_data.get("query") or "").strip()
    if not query:
        return "দয়া করে কিছু লিখুন!"

    if not client:
        return "দুঃখিত, GEMINI_API_KEY সেট করা নেই।"

    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=query,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.7,
            ),
        )
        return response.text or "কোনো উত্তর পাওয়া যায়নি।"
    except Exception as e:
        return f"দুঃখিত, উত্তর দিতে সমস্যা হচ্ছে: {str(e)}"


@app.route("/ask", methods=["POST"])
def ask_ai():
    data = request.get_json(silent=True) or {}
    reply_text = process_ai_request(data)
    return jsonify({"reply": reply_text, "result": reply_text})


@app.route("/api/search", methods=["POST"])
def api_search():
    data = request.get_json(silent=True) or {}
    reply_text = process_ai_request(data)
    return jsonify({"reply": reply_text, "result": reply_text})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
import os
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import requests
import google.generativeai as genai

app = Flask(__name__)
CORS(app)

# জেমিনি এআই কনফিগারেশন
API_KEY = os.environ.get("GEMINI_API_KEY")
if API_KEY:
    genai.configure(api_key=API_KEY)

# সিস্টেম ইন্সট্রাকশন
system_instruction = """
তোমার নাম 'Nasmul AI'। তুমি নাজমুলের তৈরি একটি নিজস্ব কৃত্রিম বুদ্ধিমত্তা। 
তুমি সবসময় বাংলায় এবং ইংরেজিতে অত্যন্ত সুন্দর, নির্ভুল ও বন্ধুত্বপূর্ণভাবে যেকোনো প্রশ্নের উত্তর দেবে।
"""

# মডেল সেটআপ (gemini-1.5-flash অথবা gemini-2.5-flash)
generation_config = {"temperature": 0.7}
try:
    model = genai.GenerativeModel(
        model_name="gemini-1.5-flash",
        system_instruction=system_instruction,
        generation_config=generation_config
    )
except:
    model = None

@app.route("/", methods=["GET", "POST"])
def home():
    weather_desc = "Roudrojjol • Tapmatra 25°C"
    try:
        res = requests.get('https://api.open-meteo.com/v1/forecast?latitude=23.8103&current=temperature_2m&longitude=90.4125', timeout=3)
        data = res.json()
        temp = data['current']['temperature_2m']
        weather_desc = f"Live Tapmatra: {temp}°C • আবহাওয়া ভালো আছে"
    except:
        pass

    return render_template("index.html", weather=weather_desc)

# জেমিনি এআই চ্যাট এন্ডপয়েন্ট (/ask এবং /api/search দুটোই সাপোর্ট করবে)
def process_ai_request(req_data):
    if not req_data:
        return "দয়া করে কিছু লিখুন!"
    
    query = req_data.get("message", "") or req_data.get("query", "")
    query = query.strip()
    
    if not query:
        return "দয়া করে কিছু লিখুন!"
    
    if not model:
        return "দুঃখিত, এআই মডেল কনফিগার করা হয়নি।"
        
    try:
        response = model.generate_content(query)
        return response.text
    except Exception as e:
        return f"দুঃখিত, উত্তর দিতে সমস্যা হচ্ছে: {str(e)}"

@app.route('/ask', methods=['POST'])
def ask_ai():
    data = request.get_json()
    reply_text = process_ai_request(data)
    return jsonify({'reply': reply_text, 'result': reply_text})

@app.route('/api/search', methods=['POST'])
def api_search():
    data = request.get_json()
    reply_text = process_ai_request(data)
    return jsonify({'reply': reply_text, 'result': reply_text})

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000)
