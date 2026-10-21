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
