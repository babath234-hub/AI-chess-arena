import os
from flask import Flask, jsonify, render_template

app = Flask(__name__)

PROVIDERS = {
    "OpenAI": "OPENAI_API_KEY",
    "Google Gemini": "GEMINI_API_KEY",
    "Groq": "GROQ_API_KEY",
    "OpenRouter": "OPENROUTER_API_KEY",
    "Cloudflare Workers AI": "CLOUDFLARE_API_TOKEN",
    "Cohere": "COHERE_API_KEY",
}

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "app": "AI Chess Arena"})

@app.get("/api/providers")
def providers():
    # Only report whether a key exists; never return secret values.
    return jsonify({
        name: bool(os.getenv(env_name))
        for name, env_name in PROVIDERS.items()
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    app.run(host="0.0.0.0", port=port)
