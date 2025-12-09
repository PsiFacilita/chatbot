import os
import requests
from dotenv import load_dotenv

load_dotenv()


class TelegramAPI:
    def __init__(self):
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"

    def send_message(self, chat_id, message):
        """Envia mensagem de texto simples."""
        url = f"{self.base_url}/sendMessage"
        data = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "Markdown"
        }
        print(f"📤 Enviando mensagem para {chat_id}: {message[:50]}...")
        response = requests.post(url, json=data)
        result = response.json()
        print(f"📥 Resposta da API: {result}")
        return result
    
    def send_interactive_message(self, chat_id, text, buttons):
        """Envia mensagem com botões inline."""
        url = f"{self.base_url}/sendMessage"
        
        # Criar botões inline para o Telegram
        inline_keyboard = []
        for i, button in enumerate(buttons):
            inline_keyboard.append([{
                "text": button,
                "callback_data": f"button_{i}"
            }])
        
        data = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "Markdown",
            "reply_markup": {
                "inline_keyboard": inline_keyboard
            }
        }
        
        print(f"📤 Enviando mensagem interativa para {chat_id} com {len(buttons)} botões")
        response = requests.post(url, json=data)
        result = response.json()
        print(f"📥 Resposta da API (interativa): {result}")
        return result

    def answer_callback_query(self, callback_query_id, text=None):
        """Responde a um callback query (quando o usuário clica em um botão)."""
        url = f"{self.base_url}/answerCallbackQuery"
        data = {
            "callback_query_id": callback_query_id
        }
        if text:
            data["text"] = text
        
        response = requests.post(url, json=data)
        return response.json()

    def set_webhook(self, webhook_url):
        """Define o webhook para receber atualizações."""
        url = f"{self.base_url}/setWebhook"
        data = {
            "url": webhook_url
        }
        response = requests.post(url, json=data)
        result = response.json()
        print(f"🔗 Webhook configurado: {result}")
        return result

    def delete_webhook(self):
        """Remove o webhook."""
        url = f"{self.base_url}/deleteWebhook"
        response = requests.post(url)
        return response.json()

    def get_webhook_info(self):
        """Obtém informações sobre o webhook atual."""
        url = f"{self.base_url}/getWebhookInfo"
        response = requests.get(url)
        return response.json()
