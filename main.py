from flask import Flask, request, jsonify
import os
from dotenv import load_dotenv
from whatsapp_api import WhatsAppAPI
from mockapi import MockApi
from api_client import PsiFacilitaClient 
from chatbot_atendimento import ChatbotAtendimento

load_dotenv()

app = Flask(__name__)

# Initialize components
whatsapp_api = WhatsAppAPI()

# IMPORTANTE: Escolha qual API usar
# Para usar a API real (produção):
api_client = PsiFacilitaClient()

# Para usar o Mock (desenvolvimento/testes):
#api_client = MockApi()

chatbot = ChatbotAtendimento(whatsapp_api, api_client)

@app.route('/webhook', methods=['GET', 'POST'])
def webhook():
    if request.method == 'GET':
        # Webhook verification
        mode = request.args.get('hub.mode')
        verify_token = request.args.get('hub.verify_token')
        challenge = request.args.get('hub.challenge')
        
        expected_token = os.getenv("VERIFY_TOKEN")
        
        if mode == 'subscribe' and verify_token == expected_token:
            return challenge
        else:
            return "Invalid verification token", 403
    
    elif request.method == 'POST':
        try:
            data = request.get_json()
            
            if data.get('object') == 'whatsapp_business_account':
                for entry in data.get('entry', []):
                    for change in entry.get('changes', []):
                        value = change.get('value', {})
                        
                        #processar mensagens recebidas
                        if 'messages' in value:
                            # Limpar sessões antigas periodicamente
                            chatbot.clean_old_sessions()
                            
                            for message in value['messages']:
                                phone_number = message['from']
                                message_id = message['id']
                                
                                #processar diferentes tipos de mensagens
                                if message['type'] == 'text':
                                    text = message['text']['body']
                                    
                                    if text.upper().strip() == 'MENU':
                                        chatbot.sessions[phone_number] = {
                                            'state': 'initial',
                                            'data': {},
                                            'pacient': None
                                        }
                                        response = chatbot.show_main_menu(phone_number)
                                    else:
                                        response = chatbot.handle_message(phone_number, text)
                                elif message['type'] == 'interactive':
                                    button_id = message['interactive']['button_reply']['id']
                                    response = chatbot.handle_message(phone_number, button_id)
        except Exception as e:
            import traceback
            traceback.print_exc()
        return jsonify({"status": "ok"}), 200

@app.route('/test', methods=['GET'])
def test():
    """Endpoint de testes."""
    return jsonify({"status": "ok", "message": "Chatbot Funcionando", "active_sessions": len(chatbot.sessions)}), 200

if __name__ == '__main__':
    app.run(debug=True, port=5003)