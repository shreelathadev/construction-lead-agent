"""
web_app.py
----------
A simple web chat interface for the agent - reuses the exact same
orchestrator brain as src/chat.py and src/whatsapp_server.py.

Unlike WhatsApp, a web browser has no 15-second deadline - it can just
show a loading indicator and wait for the real response. So this is
much simpler than the WhatsApp version: no background threads, no
content templates, just a normal request/response.
"""

from flask import Flask, request, jsonify, render_template

from agent.orchestrator import handle_message

app = Flask(__name__)


@app.route("/")
def index():
    return render_template("chat.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    user_message = (data.get("message") or "").strip()

    if not user_message:
        return jsonify({"reply": "Type a message first."}), 400

    reply = handle_message(user_message)
    return jsonify({"reply": reply})


@app.route("/health")
def health():
    return "OK", 200


if __name__ == "__main__":
    app.run(port=5000, debug=True)