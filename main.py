from flask import Flask, request, jsonify
import os
from dotenv import load_dotenv
from telegram_api import TelegramAPI
from api_client import PsiFacilitaClient 
from chatbot_atendimento import ChatbotAtendimento

load_dotenv()

app = Flask(__name__)

# Initialize components
telegram_api = TelegramAPI()

# IMPORTANTE: Escolha qual API usar
# Para usar a API real (produção):
api_client = PsiFacilitaClient()

# Para usar o Mock (desenvolvimento/testes):
#api_client = MockApi()

chatbot = ChatbotAtendimento(telegram_api, api_client)

@app.route('/webhook', methods=['POST'])
def webhook():
    """Processa atualizações do Telegram."""
    try:
        data = request.get_json()
        print(f"📩 Dados recebidos do Telegram: {data}")
        
        # Limpar sessões antigas periodicamente
        chatbot.clean_old_sessions()
        
        # Processar mensagens de texto
        if 'message' in data:
            message = data['message']
            chat_id = str(message['chat']['id'])
            
            if 'text' in message:
                text = message['text']
                
                # Comando /start ou /menu
                if text.strip().upper() in ['/START', '/MENU', 'MENU']:
                    chatbot.sessions[chat_id] = {
                        'state': 'initial',
                        'data': {},
                        'pacient': None
                    }
                    response = chatbot.show_main_menu(chat_id)
                else:
                    response = chatbot.handle_message(chat_id, text)
        
        # Processar callback de botões inline
        elif 'callback_query' in data:
            callback_query = data['callback_query']
            chat_id = str(callback_query['message']['chat']['id'])
            callback_data = callback_query['data']
            callback_query_id = callback_query['id']
            
            # Responder ao callback para remover o "loading" do botão
            telegram_api.answer_callback_query(callback_query_id)
            
            response = chatbot.handle_message(chat_id, callback_data)
    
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