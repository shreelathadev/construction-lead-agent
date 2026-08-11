"""
whatsapp_server.py
-------------------
Lets a real person text the agent on WhatsApp instead of typing in a
terminal. Reuses the exact same orchestrator brain as src/chat.py -
this file's only job is receiving and replying to WhatsApp messages.

IMPORTANT: Twilio hard-times-out incoming message webhooks after 15
seconds. Our pipeline (Apify + Gemini, sometimes with an auto-expansion
search on top) can easily take 45 seconds to a couple of minutes - way
past that limit. So instead of doing the real work inside the webhook
response, we reply IMMEDIATELY with a quick acknowledgment, then do
the actual search in a background thread, and send the real result
afterward as a separate outbound message via Twilio's API.
"""

import os
import json
import threading
from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client
from dotenv import load_dotenv

from agent.orchestrator import handle_message

load_dotenv()

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_NUMBER = os.getenv("TWILIO_WHATSAPP_NUMBER")  # e.g. "whatsapp:+14155238886"
TWILIO_CONTENT_SID = os.getenv("TWILIO_CONTENT_SID")  # required on trial accounts for outbound API messages

twilio_client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
app = Flask(__name__)


def process_and_reply(incoming_text: str, sender: str) -> None:
    """Runs the real (slow) pipeline in the background, then sends the
    actual result as a fresh outbound WhatsApp message - not bound by
    the original webhook's 15-second window."""
    print(f"[WhatsApp] Processing in background for {sender}: {incoming_text}")
    reply_text = handle_message(incoming_text)

    twilio_client.messages.create(
        from_=TWILIO_WHATSAPP_NUMBER,
        to=sender,
        content_sid=TWILIO_CONTENT_SID,
        content_variables=json.dumps({"1": reply_text}),
    )
    print(f"[WhatsApp] Sent real result to {sender}")


@app.route("/whatsapp", methods=["POST"])
def whatsapp_webhook():
    incoming_text = request.form.get("Body", "").strip()
    sender = request.form.get("From", "unknown")

    print(f"[WhatsApp] From {sender}: {incoming_text}")

    # Kick off the real work in the background - do NOT wait for it here
    thread = threading.Thread(target=process_and_reply, args=(incoming_text, sender))
    thread.start()

    # Reply immediately, well under Twilio's 15-second limit
    twiml = MessagingResponse()
    twiml.message("Got it - searching now, I'll message you the results shortly.")
    return str(twiml)


@app.route("/health", methods=["GET"])
def health():
    """Quick check that the server is actually running."""
    return "OK", 200


if __name__ == "__main__":
    app.run(port=5000, debug=True)