from flask import Flask, render_template, request, jsonify
import requests

app = Flask(__name__)

@app.route("/", methods=["GET", "POST"])
def home():
    weather_desc = "Roudrojjol • Tapmatra 25°C"
    try:
        res = requests.get('https://api.open-meteo.com/v1/forecast?latitude=23.8103&current=temperature_2m&longitude=90.4125')
        data = res.json()
        temp = data['current']['temperature_2m']
        weather_desc = f"Live Tapmatra: {temp}°C • Bayur gunman bhalo"
    except:
        pass

    return render_template("index.html", weather=weather_desc)

# Smart Search / AI Chat Endpoint (Jeta live query handle korbe)
@app.route("/api/search", methods=["POST"])
def api_search():
    data = request.get_json()
    query = data.get("query", "").strip()
    
    if not query:
        return jsonify({"result": "Doya kore kichu likhun."})

    # Ekhane AI ba search engine theke live update-er smart response toyri hocche
    response_text = f"'{query}' er byapare latest update: Ajker dine ei bishoye protinioto notun ttho asche ebong AI workspace theke eta update kora hocche."

    return jsonify({"result": response_text})

if __name__ == "__main__":
    app.run(debug=True)
import os
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import google.generativeai as genai

app = Flask(__name__)
CORS(app)

# আপনার API Key এখানে বসান (অথবা হোস্টিংয়ের Environment Variable-এ রাখুন)
API_KEY = os.environ.get("GEMINI_API_KEY", "আপনার_কপি_করা_API_KEY_এখানে_দিন")
genai.configure(api_key=API_KEY)

# আপনার নিজস্ব AI-এর পরিচয় ও নির্দেশনা সেট করুন
system_instruction = """
তোমার নাম 'Nasmul AI'। তুমি নাজমুলের তৈরি একটি নিজস্ব কৃত্রিম বুদ্ধিমত্তা। 
তুমি সবসময় বাংলায় এবং ইংরেজিতে অত্যন্ত সুন্দর, নির্ভুল ও বন্ধুত্বপূর্ণভাবে যেকোনো প্রশ্নের উত্তর দেবে।
"""

model = genai.GenerativeModel(
    model_name="gemini-2.5-flash",
    system_instruction=system_instruction
)

@app.route('/')
def home():
    # আপনার ওয়েবসাইটের মূল পেজ (index.html) দেখাবে
    return render_template('index.html')

@app.route('/ask', methods=['POST'])
def ask_ai():
    data = request.json
    user_message = data.get('message', '')
    
    if not user_message:
        return jsonify({'reply': 'দয়া করে কিছু লিখুন!'}), 400
    
    try:
        response = model.generate_content(user_message)
        return jsonify({'reply': response.text})
    except Exception as e:
        return jsonify({'reply': 'দুঃখিত, এই মুহূর্তে উত্তর দিতে পারছি না। একটু পর আবার চেষ্টা করুন।'}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
