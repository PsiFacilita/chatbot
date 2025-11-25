
# chatbotpsifacilita

## Como rodar este projeto com Cloudflared

### 1. Pré-requisitos
- Python 3 instalado
- Conta no Facebook Developer e credenciais do WhatsApp Business API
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
VERIFY_TOKEN="seu_token_de_verificacao"    # aba whatsapp, configuração, quando cadastrar o webhook você vai definir o token de verificação, é string
WHATSAPP_PHONE_NUMBER_ID="seu_id_do_numero" # aba whatsapp, configuração de api, vai ter "Identificação do número de telefone"
WHATSAPP_ACCESS_TOKEN="seu_access_token"  # aba whatsapp, configuração de api você gera o token de acesso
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

### 6. Configure o webhook no Facebook Developer
No painel do seu app, configure o webhook:
- **URL**: `https://xxxx.trycloudflare.com/webhook`
- **Token de verificação**: o mesmo do `.env`
- **Produto**: selecione whatsapp business account
- **Campo**: Ative a messages

### 7. Teste
- Acesse `https://xxxx.trycloudflare.com/test` para ver se o chatbot está rodando.
- Envie mensagens para o número do WhatsApp configurado.

---
**Observações:**
- Mantenha ambos os terminais abertos enquanto testa.

