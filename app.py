"""GatorWeed Flask entry point. Scaffold only: endpoints are implemented on feature/expert-engine."""
import json
from pathlib import Path

from flask import Flask, jsonify, render_template

BASE = Path(__file__).parent
app = Flask(__name__)



@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/traits")
def traits():
    data = json.loads((BASE / "data" / "traits.json").read_text(encoding="utf-8"))
    for t in data["traits"]:
        if t.get("allow_unknown", True):
            t["allowed_values"] = t["allowed_values"] + [{"value": "unknown", "label": t.get("unknown_label", "Unknown")}]
    return jsonify(data)


if __name__ == "__main__":
    app.run(debug=True)
