import ast
import operator as op
import requests

_ALLOWED_OPERATORS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.Pow: op.pow,
    ast.Mod: op.mod,
    ast.USub: op.neg,
}


def _eval_node(node):
    if isinstance(node, ast.Num):  # number
        return node.n

    if isinstance(node, ast.BinOp):  # binary operation
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        operator = _ALLOWED_OPERATORS.get(type(node.op))
        if not operator:
            raise ValueError("Unsupported operator")
        return operator(left, right)

    if isinstance(node, ast.UnaryOp):  # -x
        operator = _ALLOWED_OPERATORS.get(type(node.op))
        if not operator:
            raise ValueError("Unsupported unary operator")
        return operator(_eval_node(node.operand))

    raise ValueError("Invalid expression")


def calculator(expression: str) -> str:
    """
    Safely evaluate a math expression.
    Example: 2 + 3 * (4 - 1)
    """
    try:
        expression = expression.strip()
        if not expression:
            return "Empty expression"

        tree = ast.parse(expression, mode="eval")
        result = _eval_node(tree.body)
        return str(result)

    except ZeroDivisionError:
        return "Error: Division by zero"
    except Exception:
        return "Invalid expression"



#<<<<<<<<<<<<<<<<<<< WEATHER TOOL (Open‑Meteo API)


def get_weather(city: str) -> str:
    """
    Get current temperature and wind speed for a city.
    No API key required.
    """
    try:
        city = city.strip()
        if not city:
            return "City name is empty"

        # Step 1: Geocoding
        geo_url = "https://geocoding-api.open-meteo.com/v1/search"
        geo_params = {"name": city, "count": 1}
        geo_resp = requests.get(geo_url, params=geo_params, timeout=10)
        geo_data = geo_resp.json()

        if "results" not in geo_data or not geo_data["results"]:
            return "City not found"

        lat = geo_data["results"][0]["latitude"]
        lon = geo_data["results"][0]["longitude"]

        # Step 2: Weather
        weather_url = "https://api.open-meteo.com/v1/forecast"
        weather_params = {
            "latitude": lat,
            "longitude": lon,
            "current_weather": "true",
        }

        weather_resp = requests.get(weather_url, params=weather_params, timeout=10)
        weather_data = weather_resp.json()

        current = weather_data.get("current_weather")
        if not current:
            return "Weather data not available"

        temp = current.get("temperature")
        wind = current.get("windspeed")

        return f"City: {city.title()} | Temperature: {temp}°C | Wind: {wind} km/h"

    except requests.exceptions.Timeout:
        return "Weather service timeout"
    except requests.exceptions.RequestException:
        return "Network error while fetching weather"
    except Exception:
        return "Weather lookup failed"



# TEST 
if __name__ == "__main__":
    print("Calculator test:", calculator("2 + 3 * (4 - 1)"))
    print("Weather test:", get_weather("Delhi"))
