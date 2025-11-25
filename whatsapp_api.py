import os
import requests
import json
from flask import Flask, request, jsonify
from datetime import datetime,timedelta
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

class WhatsAppAPI:
    def __init__(self):
        self.access_token = os.getenv("WHATSAPP_ACCESS_TOKEN")
        self.phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
        self.base_url = f"https://graph.facebook.com/v18.0/{self.phone_number_id}/messages"

    def send_message(self, to, message):
        """Envia mensagem de texto simples."""
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }
        data = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {
                "body": message
            }
        }
        print(f"📤 Enviando mensagem para {to}: {message[:50]}...")
        response = requests.post(self.base_url, headers=headers, json=data)
        result = response.json()
        print(f"📥 Resposta da API: {result}")
        return result
    
    def send_interactive_message(self, to, text, buttons):
        """Envia mensagem interativa com botões."""
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }

        interactive_buttons = []
        for i, button in enumerate(buttons):
            interactive_buttons.append({
                "type": "reply",
                "reply": {
                    "id": f"button_{i}",
                    "title": button
                }
            })
        data = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {
                    "text": text
                },
                "action": {
                    "buttons": interactive_buttons
                }
            }
        }
        print(f" Enviando mensagem interativa para {to} com {len(buttons)} botões")
        response = requests.post(self.base_url, headers=headers, json=data)
        result = response.json()
        print(f" Resposta da API (interativa): {result}")
        return result