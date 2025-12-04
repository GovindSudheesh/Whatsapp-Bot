import os
import logging
from flask import Flask, request, jsonify
import requests
import google.generativeai as genai

# --- CONFIGURATION ---
# 1. WhatsApp Cloud API Config (Get these from Meta Developer Dashboard)
# NOTE: For production, use Environment Variables. For testing, fill here carefully.
WHATSAPP_TOKEN = "YOUR_META_TEMPORARY_ACCESS_TOKEN" 
PHONE_NUMBER_ID = "YOUR_PHONE_NUMBER_ID" 
VERIFY_TOKEN = "my_secret_verify_token" # You create this password yourself

# 2. Google Gemini AI Config (Get from https://aistudio.google.com/)
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"

# --- SETUP ---
app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# Configure AI
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-pro')

def get_ai_response(user_message):
    """Sends the user message to Gemini and gets a reply."""
    try:
        response = model.generate_content(user_message)
        return response.text
    except Exception as e:
        logging.error(f"AI Error: {e}")
        return "I'm having trouble thinking right now. Try again later."

def send_whatsapp_message(recipient_id, text):
    """Sends a text message back to WhatsApp."""
    url = f"https://graph.facebook.com/v17.0/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }
    data = {
        "messaging_product": "whatsapp",
        "to": recipient_id,
        "text": {"body": text}
    }
    
    response = requests.post(url, headers=headers, json=data)
    if response.status_code != 200:
        logging.error(f"Failed to send message: {response.text}")

# --- WEBHOOK ROUTES ---

@app.route("/", methods=["GET"])
def verify_webhook():
    """
    Meta (Facebook) will call this URL to verify your server.
    """
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        logging.info("Webhook verified successfully!")
        return challenge, 200
    else:
        return "Forbidden", 403

@app.route("/", methods=["POST"])
def webhook():
    """
    Receives messages from WhatsApp.
    """
    body = request.get_json()
    
    try:
        # Check if it's a WhatsApp status update or a message
        if body.get("object") == "whatsapp_business_account":
            for entry in body["entry"]:
                for change in entry["changes"]:
                    value = change["value"]
                    
                    # Ensure it is a message (not a status update like 'read' or 'delivered')
                    if "messages" in value:
                        message_data = value["messages"][0]
                        sender_id = message_data["from"] # The user's phone number
                        
                        # Only process text messages
                        if message_data["type"] == "text":
                            user_text = message_data["text"]["body"]
                            logging.info(f"Received from {sender_id}: {user_text}")
                            
                            # 1. Get AI Response
                            ai_reply = get_ai_response(user_text)
                            
                            # 2. Send Reply to WhatsApp
                            send_whatsapp_message(sender_id, ai_reply)
                            
    except Exception as e:
        logging.error(f"Error processing webhook: {e}")

    # Always return 200 to Meta, otherwise they will stop sending messages
    return jsonify({"status": "success"}), 200

if __name__ == "__main__":
    # Run the server on port 5000
    print("🤖 WhatsApp Bot is running on port 5000...")
    app.run(port=5000, debug=True)
