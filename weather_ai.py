import requests
import os
from datetime import datetime
from groq import Groq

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

def print_current(data, city, country):
    current = data["current"]
    print(f"\nCurrent weather in {city}, {country}:")
    print(f"  Temperature: {current['temperature_2m']}°C")
    print(f"  Conditions: {weather_code_to_text(current['weather_code'])}")
    print(f"  Humidity: {current['relative_humidity_2m']}%")
    print(f"  Wind speed: {current['wind_speed_10m']} km/h")
    print(f"  Precipitation right now: {current['precipitation']} mm")

def print_forecast(data, city, country, days=7):
    daily = data["daily"]
    print(f"\n{days}-day forecast for {city}, {country}:")
    for i in range(min(days, len(daily["time"]))):
        date = daily["time"][i]
        high = daily["temperature_2m_max"][i]
        low = daily["temperature_2m_min"][i]
        rain_chance = daily["precipitation_probability_max"][i]
        conditions = weather_code_to_text(daily["weather_code"][i])
        print(f"  {date}: {conditions}, High {high}°C / Low {low}°C, Rain chance {rain_chance}%")

def build_weather_summary(data, city, country):
    """Turn the raw weather data into a text summary the AI can read."""
    current = data["current"]
    daily = data["daily"]

    summary = f"Location: {city}, {country}\n"
    summary += f"Current: {current['temperature_2m']}°C, {weather_code_to_text(current['weather_code'])}, "
    summary += f"humidity {current['relative_humidity_2m']}%, wind {current['wind_speed_10m']} km/h, "
    summary += f"precipitation {current['precipitation']} mm\n\n"
    summary += "7-day forecast:\n"

    for i in range(len(daily["time"])):
        date = daily["time"][i]
        weekday = datetime.strptime(date, "%Y-%m-%d").strftime("%A")
        high = daily["temperature_2m_max"][i]
        low = daily["temperature_2m_min"][i]
        rain_chance = daily["precipitation_probability_max"][i]
        conditions = weather_code_to_text(daily["weather_code"][i])
        sunrise = daily["sunrise"][i].split("T")[1]
        sunset = daily["sunset"][i].split("T")[1]
        uv = daily["uv_index_max"][i]
        summary += (f"- {date} ({weekday}): {conditions}, High {high}°C / Low {low}°C, "
                    f"Rain chance {rain_chance}%, UV index {uv}, "
                    f"Sunrise {sunrise}, Sunset {sunset}\n")

    return summary

def ask_ai(question, weather_summary):
    system_prompt = (
        "You are a helpful weather assistant. Answer the user's question using ONLY "
        "the weather data provided below. Be concise (2-4 sentences), friendly, and "
        "practical. If the question can't be answered from the data, say so honestly.\n\n"
        f"WEATHER DATA:\n{weather_summary}"
    )

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question}
        ],
        temperature=0.7,
        max_tokens=300
    )

    return response.choices[0].message.content

def run_city_session(city_name):
    coords = get_coordinates(city_name)
    if coords is None:
        print("Sorry, I couldn't find that city. Please try again.")
        return

    lat, lon, city, country = coords
    data = get_weather(lat, lon)
    weather_summary = build_weather_summary(data, city, country)

    print_current(data, city, country)
    print_forecast(data, city, country)

    print("\nAsk me ANY weather question (type 'new city' to switch, or 'quit' to exit).")
    while True:
        question = input("\nYour question: ")
        if question.lower() == "quit":
            return "quit"
        if question.lower() == "new city":
            return "new city"

        print("\nThinking...")
        try:
            answer = ask_ai(question, weather_summary)
            print(f"\n{answer}")
        except Exception as e:
            print(f"\nSomething went wrong reaching the AI: {e}")

def main():
    print("=== Weather AI Assistant ===")
    while True:
        city_name = input("Enter your city name: ")
        result = run_city_session(city_name)
        if result == "quit":
            print("Goodbye!")
            break

if __name__ == "__main__":
    main()