from flask import Flask, render_template, request, jsonify
import requests
import os
from datetime import datetime
from groq import Groq

app = Flask(__name__, template_folder='../templates')
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

def get_coordinates(city_name):
    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {"name": city_name, "count": 1}
    response = requests.get(url, params=params)
    data = response.json()
    if "results" not in data:
        return None
    result = data["results"][0]
    return result["latitude"], result["longitude"], result["name"], result["country"]

def get_weather(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code,sunrise,sunset,uv_index_max",
        "timezone": "auto",
        "forecast_days": 7
    }
    response = requests.get(url, params=params)
    return response.json()

def weather_code_to_text(code):
    codes = {
        0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
        45: "foggy", 48: "foggy with frost", 51: "light drizzle", 53: "drizzle",
        55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
        71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
        81: "heavy rain showers", 82: "violent rain showers", 95: "thunderstorm"
    }
    return codes.get(code, "unknown conditions")

def build_weather_summary(data, city, country):
    current = data["current"]
    daily = data["daily"]
    summary = f"Location: {city}, {country}\n"
    summary += f"Current: {current['temperature_2m']}°C, {weather_code_to_text(current['weather_code'])}, "
    summary += f"humidity {current['relative_humidity_2m']}%, wind {current['wind_speed_10m']} km/h\n\n"
    summary += "7-day forecast:\n"
    for i in range(len(daily["time"])):
        date = daily["time"][i]
        weekday = datetime.strptime(date, "%Y-%m-%d").strftime("%A")
        summary += (f"- {date} ({weekday}): {weather_code_to_text(daily['weather_code'][i])}, "
                    f"High {daily['temperature_2m_max'][i]}°C / Low {daily['temperature_2m_min'][i]}°C, "
                    f"Rain chance {daily['precipitation_probability_max'][i]}%, "
                    f"UV {daily['uv_index_max'][i]}\n")
    return summary

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/get_weather', methods=['POST'])
def get_weather_route():
    city_name = request.json.get('city')
    coords = get_coordinates(city_name)

    if coords is None:
        return jsonify({"error": "Sorry, I couldn't find that city."})

    lat, lon, city, country = coords
    data = get_weather(lat, lon)
    summary = build_weather_summary(data, city, country)

    forecast = []
    daily = data["daily"]
    for i in range(len(daily["time"])):
        date = daily["time"][i]
        weekday = datetime.strptime(date, "%Y-%m-%d").strftime("%A")
        forecast.append({
            "date": date,
            "weekday": weekday,
            "conditions": weather_code_to_text(daily["weather_code"][i]),
            "high": daily["temperature_2m_max"][i],
            "low": daily["temperature_2m_min"][i],
            "rain": daily["precipitation_probability_max"][i]
        })

    return jsonify({
        "city": city,
        "country": country,
        "current": {
            "temp": data["current"]["temperature_2m"],
            "conditions": weather_code_to_text(data["current"]["weather_code"]),
            "humidity": data["current"]["relative_humidity_2m"],
            "wind": data["current"]["wind_speed_10m"]
        },
        "forecast": forecast,
        "summary": summary
    })

@app.route('/ask', methods=['POST'])
def ask_route():
    question = request.json.get('question')
    summary = request.json.get('summary')

    system_prompt = (
        "You are a helpful weather assistant. Answer using ONLY the weather data below. "
        "Be concise (2-4 sentences), friendly, and practical.\n\n"
        f"WEATHER DATA:\n{summary}"
    )

    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question}
            ],
            temperature=0.7,
            max_tokens=300
        )
        return jsonify({"answer": response.choices[0].message.content})
    except Exception as e:
        return jsonify({"error": f"Something went wrong: {str(e)}"})

if __name__ == '__main__':
    app.run(debug=True)