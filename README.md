
# Chatbot PsiFacilita - Telegram

## Como rodar este projeto com Cloudflared

### 1. Pré-requisitos
- Python 3 instalado
- Bot criado no Telegram via @BotFather
- Cloudflared instalado ([guia oficial](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/))

### 2. Instale as dependências Python
No terminal, dentro da pasta do projeto:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure o arquivo `.env`
Crie (ou edite) o arquivo `.env` com:
```env
TELEGRAM_BOT_TOKEN="seu_token_do_bot"  # Token obtido do @BotFather

# Configuração da API PsiFacilita
API_BASE_URL="http://localhost:5000"
BOT_EMAIL="bot.whatsapp@psifacilita.internal"
BOT_PASSWORD="sua_senha"
```

### 4. Inicie o servidor do chatbot
Em um terminal:
```bash
source .venv/bin/activate
python main.py
```

### 5. Exponha o servidor local com cloudflared
Em outro terminal:
```bash
cloudflared tunnel --url http://localhost:5003
```
Copie a URL gerada (ex: `https://xxxx.trycloudflare.com`).

### 6. Configure o webhook no Telegram
Use o seguinte comando curl para configurar o webhook:
```bash
curl -X POST "https://api.telegram.org/bot<SEU_TOKEN>/setWebhook?url=https://xxxx.trycloudflare.com/webhook"
```

Ou acesse a URL no navegador:
```
https://api.telegram.org/bot<SEU_TOKEN>/setWebhook?url=https://xxxx.trycloudflare.com/webhook
```

### 7. Teste
- Acesse `https://xxxx.trycloudflare.com/test` para ver se o chatbot está rodando.
- Procure pelo seu bot no Telegram e envie `/start` para iniciar.

### Comandos do Bot
- `/start` ou `/menu` - Mostra o menu principal
- `MENU` - Volta ao menu principal a qualquer momento

---
**Observações:**
- Mantenha ambos os terminais abertos enquanto testa.
- O bot usa botões inline para facilitar a interação.

