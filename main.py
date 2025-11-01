from flask import Flask, request
import requests
import json
from openai import OpenAI

app = Flask(__name__)

ACCESS_TOKEN = ""
PHONE_NUMBER_ID = ""
VERIFY_TOKEN = ""

client = OpenAI(api_key="")

# ROUTES

@app.route('/webhook', methods=['GET'])
def verify_webhook():
    mode = request.args.get('hub.mode')
    token = request.args.get('hub.verify_token')
    challenge = request.args.get('hub.challenge')

    if mode == 'subscribe' and token == VERIFY_TOKEN:
        print("✅ Webhook verified successfully!")
        return challenge, 200
    else:
        print("❌ Verification failed. Check your VERIFY_TOKEN or URL.")
        return 'Verification failed', 403


@app.route('/webhook', methods=['POST'])
def receive_message():
    data = request.get_json()
    print(json.dumps(data, indent=2))  # debug print

    try:
        message = data["entry"][0]["changes"][0]["value"]["messages"][0]
        user_number = message["from"]
        user_text = message["text"]["body"]

        print(f"📩 Message from {user_number}: {user_text}")

        # Get AI-generated response
        ai_reply = generate_ai_reply(user_text)

        # Send reply to user
        send_message(user_number, ai_reply)

    except Exception as e:
        print("⚠️ No message found or error:", e)

    return "OK", 200


# FUNCTION: Generate reply using OpenAI
def generate_ai_reply(user_input):
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",  
            messages=[
                {"role": "system", "content": "You are a helpful WhatsApp assistant."},
                {"role": "user", "content": user_input}
            ]
        )
        ai_text = response.choices[0].message.content
        return ai_text
    except Exception as e:
        print("❌ OpenAI Error:", e)
        return "Sorry, I couldn’t process that right now."


# FUNCTION: Send WhatsApp Message
def send_message(to, message):
    url = f"https://graph.facebook.com/v20.0/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": message}
    }
    response = requests.post(url, headers=headers, json=payload)
    print("📤 Response:", response.json())


@app.route('/')
def home():
    return "🤖 WhatsApp + ChatGPT Bot is running!"


if __name__ == '__main__':
    app.run(port=5000, debug=True)
