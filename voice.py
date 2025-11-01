from flask import Flask, request
import requests
import json
from openai import OpenAI

app = Flask(__name__)

ACCESS_TOKEN = ""
PHONE_NUMBER_ID = ""
VERIFY_TOKEN = ""

client = OpenAI(api_key="")

# VERIFY WEBHOOK
@app.route('/webhook', methods=['GET'])
def verify_webhook():
    mode = request.args.get('hub.mode')
    token = request.args.get('hub.verify_token')
    challenge = request.args.get('hub.challenge')
    if mode == 'subscribe' and token == VERIFY_TOKEN:
        print("✅ Webhook verified successfully!")
        return challenge, 200
    return 'Verification failed', 403

# HANDLE MESSAGES
@app.route('/webhook', methods=['POST'])
def receive_message():
    data = request.get_json()
    print(json.dumps(data, indent=2))

    try:
        change = data["entry"][0]["changes"][0]["value"]

        # Handle messages
        if "messages" in change:
            message = change["messages"][0]
            msg_type = message["type"]
            user_number = message["from"]

            if msg_type == "text":
                user_text = message["text"]["body"]
                print(f"💬 Text from {user_number}: {user_text}")
                ai_reply = generate_ai_reply(user_text)
                send_text_message(user_number, ai_reply)

            elif msg_type == "audio":
                media_id = message["audio"]["id"]
                print(f"🎤 Voice note from {user_number}")
                file_path = download_audio(media_id)
                user_text = speech_to_text(file_path)
                print(f"🗣️ Transcribed: {user_text}")
                ai_reply = generate_ai_reply(user_text)
                voice_path = text_to_speech(ai_reply)
                uploaded_id = upload_media(voice_path)
                send_voice_message(user_number, uploaded_id)

        # Handle call events
        elif "calls" in change:
            call_event = change["calls"][0]
            call_from = call_event.get("from")
            status = call_event.get("status")
            print(f"📞 Call from {call_from}: {status}")

            # auto respond when call starts
            if status == "ringing":
                send_text_message(
                    call_from,
                    "📞 Thanks for calling! I'm a WhatsApp voice bot. I can chat here or soon talk on call once Meta enables it."
                )

    except Exception as e:
        print("⚠️ Error:", e)

    return "OK", 200


# GENERATE TEXT REPLY
def generate_ai_reply(user_input):
    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are a helpful WhatsApp assistant."},
            {"role": "user", "content": user_input}
        ]
    )
    return response.choices[0].message.content


# SPEECH-TO-TEXT (Whisper)
def speech_to_text(audio_file):
    with open(audio_file, "rb") as f:
        transcript = client.audio.transcriptions.create(
            model="gpt-4o-mini-transcribe",  # or "whisper-1"
            file=f
        )
    return transcript.text


# TEXT-TO-SPEECH
def text_to_speech(text):
    path = "reply.mp3"
    with client.audio.speech.with_streaming_response.create(
        model="gpt-4o-mini-tts",
        voice="alloy",
        input=text
    ) as response:
        response.stream_to_file(path)
    return path


# DOWNLOAD USER AUDIO FROM WHATSAPP
def download_audio(media_id):
    url = f"https://graph.facebook.com/v20.0/{media_id}"
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}
    media_url = requests.get(url, headers=headers).json()["url"]

    audio_data = requests.get(media_url, headers=headers)
    path = "user_audio.ogg"
    with open(path, "wb") as f:
        f.write(audio_data.content)
    return path


# UPLOAD AUDIO TO WHATSAPP
def upload_media(file_path):
    url = f"https://graph.facebook.com/v20.0/{PHONE_NUMBER_ID}/media"
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}"}
    files = {'file': ('reply.mp3', open(file_path, 'rb'), 'audio/mpeg')}
    data = {'messaging_product': 'whatsapp'}
    response = requests.post(url, headers=headers, files=files, data=data)
    return response.json().get("id")


# SEND TEXT MESSAGE
def send_text_message(to, text):
    url = f"https://graph.facebook.com/v20.0/{PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}", "Content-Type": "application/json"}
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text}
    }
    response = requests.post(url, headers=headers, json=payload)
    print("📤 Meta Response:", response.json())
    return response.json()


# SEND VOICE MESSAGE
def send_voice_message(to, media_id):
    url = f"https://graph.facebook.com/v20.0/{PHONE_NUMBER_ID}/messages"
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}", "Content-Type": "application/json"}
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "audio",
        "audio": {"id": media_id}
    }
    requests.post(url, headers=headers, json=payload)


@app.route('/')
def home():
    return "WhatsApp Voice + Text Bot running!"


if __name__ == '__main__':
    app.run(port=5000, debug=True)
