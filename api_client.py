"""
Cliente HTTP para integração com a API PsiFacilita.
Substitui a MockApi por chamadas HTTP reais ao backend PHP.
"""

import requests
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import logging


from dotenv import load_dotenv  # type: ignore
 
load_dotenv(dotenv_path=Path(__file__).with_name('.env'))


# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PsiFacilitaClient:
    """Cliente para comunicação com a API PsiFacilita."""
    
    def __init__(self, base_url: str = None, email: str = None, password: str = None):
        """
        Inicializa o cliente da API.
        
        Args:
            base_url: URL base da API (ex: http://localhost)
            email: Email do usuário bot (deve ter role 'chatbot')
            password: Senha do usuário bot
        """
        self.base_url = base_url or os.getenv('API_BASE_URL', 'http://localhost:5003')
        self.email = email or os.getenv('BOT_EMAIL')
        self.password = password or os.getenv('BOT_PASSWORD')
        
        self.jwt_token = None
        self.token_expires_at = None
        
        # Fazer login automático
        self._ensure_authenticated()
    
    def _ensure_authenticated(self):
        """Garante que o cliente está autenticado, fazendo login se necessário."""
        # Se já tem um token válido, não precisa fazer login novamente
        if self.jwt_token and self.token_expires_at and datetime.now() < self.token_expires_at:
            return
        
        # Fazer login
        self.login()
    
    def login(self) -> bool:
        """
        Faz login na API e obtém o token JWT.
        Para usuários com role 'chatbot', o 2FA é automaticamente pulado.
        
        Returns:
            True se o login foi bem-sucedido, False caso contrário
        """
        try:
            url = f"{self.base_url}/auth/login"
            headers = {
                'Content-Type': 'application/json'
            }
            
            payload = {
                'email': self.email,
                'password': self.password
            }
            
            logger.info(f"Fazendo login como {self.email}...")
            response = requests.post(url, json=payload, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                # Para role 'chatbot', o token vem diretamente (sem 2FA)
                if data.get('ok') and data.get('token'):
                    self.jwt_token = data.get('token')
                    # Token JWT expira em 60 minutos (configurável no backend)
                    expires_in = data.get('expires_in', 3600)
                    self.token_expires_at = datetime.now() + timedelta(seconds=expires_in - 300)  # 5min de margem
                    
                    user_info = data.get('user', {})
                    logger.info(f"✅ Login realizado com sucesso! Usuário: {user_info.get('name')} (Role: {user_info.get('role')})")
                    return True
                
                # Se 2FA está ativo 
                if data.get('requires_2fa'):
                    logger.error("2FA está ativo para este usuário. Certifique-se de usar um usuário com role 'chatbot'")
                    return False
            else:
                logger.error(f"Erro no login: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Erro ao fazer login: {e}")
            return False
    
    def _get_headers(self) -> Dict[str, str]:
        """Retorna os headers HTTP com autenticação."""
        self._ensure_authenticated()
        return {
            'Authorization': f'Bearer {self.jwt_token}',
            'Content-Type': 'application/json'
        }
    
    def get_pacient_by_phone(self, phone: str) -> Optional[Dict]:
        """
        Busca um paciente pelo número de telefone.
        
        Args:
            phone: Número de telefone (pode ter formatação)
        
        Returns:
            Dados do paciente ou None se não encontrado
        """
        try:
            # Normalizar telefone (remover caracteres especiais)
            phone_normalized = ''.join(filter(str.isdigit, phone))
            
            # Remover DDI 55 do Brasil se presente
            if phone_normalized.startswith('55') and len(phone_normalized) > 11:
                phone_normalized = phone_normalized[2:]
            
            # Formatar no padrão do banco: (XX) XXXXX-XXXX
            if len(phone_normalized) == 11:  # Celular: 12912345678
                formatted_phone = f"({phone_normalized[:2]}) {phone_normalized[2:7]}-{phone_normalized[7:]}"
            elif len(phone_normalized) == 10:  # Fixo: 1234567890
                formatted_phone = f"({phone_normalized[:2]}) {phone_normalized[2:6]}-{phone_normalized[6:]}"
            else:
                formatted_phone = phone_normalized
            
            url = f"{self.base_url}/api/patients/by-phone/{formatted_phone}"
            
            logger.info(f"Buscando paciente: {phone} -> {formatted_phone}")
            response = requests.get(url, headers=self._get_headers(), timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok'):
                    patient = data.get('patient')
                    logger.info(f"Paciente encontrado: {patient.get('nome')}")
                    # Adaptar formato para compatibilidade com MockApi
                    return {
                        'id': patient.get('id'),
                        'name': patient.get('nome'),
                        'phone': patient.get('telefone'),
                        'email': patient.get('email')
                    }
            elif response.status_code == 404:
                logger.info(f"Paciente não encontrado para o telefone: {phone}")
                return None
            else:
                logger.error(f"Erro ao buscar paciente: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Erro ao buscar paciente: {e}")
            return None
    
    def gerar_datas_disponiveis(self) -> List[str]:
        """
        Gera lista de datas disponíveis consultando a API.
        Busca disponibilidade para os próximos 14 dias e retorna apenas
        os dias que possuem slots livres.
        
        Returns:
            Lista de datas no formato DD/MM/YYYY
        """
        try:
            hoje = datetime.now()
            data_inicio = hoje.strftime("%Y-%m-%d 00:00:00")
            data_fim = (hoje + timedelta(days=14)).strftime("%Y-%m-%d 23:59:59")
            
            url = f"{self.base_url}/api/appointments/availability"
            params = {
                'from': data_inicio,
                'to': data_fim,
                'slot_minutes': 60
            }
            
            logger.info(f"Consultando disponibilidade de {data_inicio} a {data_fim}")
            response = requests.get(url, headers=self._get_headers(), params=params, timeout=10)
            
            datas_disponiveis = []
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok'):
                    # A API retorna 'available_slots' com objetos {start, end}
                    slots = data.get('available_slots', [])
                    
                    # Extrair datas únicas dos slots
                    datas_set = set()
                    # Garantir que 'hoje' tenha timezone para comparação correta
                    hoje_aware = hoje.astimezone()
                    
                    for slot in slots:
                        # slot['start'] é ISO8601 (ex: 2025-11-24T08:00:00-03:00)
                        dt = datetime.fromisoformat(slot['start'].replace('Z', '+00:00'))
                        
                        # Se o slot for no futuro em relação a agora
                        if dt > hoje_aware:
                            datas_set.add(dt.strftime("%d/%m/%Y"))
                    
                    # Ordenar datas
                    datas_disponiveis = sorted(list(datas_set), key=lambda x: datetime.strptime(x, "%d/%m/%Y"))
                    
            if not datas_disponiveis:
                logger.warning("Nenhuma data disponível encontrada na API.")
                
            return datas_disponiveis
            
        except Exception as e:
            logger.error(f"Erro ao buscar datas disponíveis: {e}")
            return []
    
    def criar_paciente(self, nome: str, telefone: str, cpf: str = None) -> Optional[Dict]:
        """
        Cria um novo paciente simplificado.
        
        Args:
            nome: Nome do paciente
            telefone: Telefone do paciente
            cpf: CPF do paciente (opcional, mas recomendado)
            
        Returns:
            Dicionário com dados do paciente criado (incluindo ID) ou None
        """
        try:
            url = f"{self.base_url}/api/patients"
            
            # Gerar email fictício único se não tiver
            email_ficticio = f"whatsapp_{telefone}@temp.com"
            
            # Normalizar telefone para salvar no formato padrão (XX) XXXXX-XXXX
            phone_normalized = ''.join(filter(str.isdigit, telefone))
            
            # Remover DDI 55 do Brasil se presente
            if phone_normalized.startswith('55') and len(phone_normalized) > 11:
                phone_normalized = phone_normalized[2:]
            
            # Formatar
            if len(phone_normalized) == 11:  # Celular: 1291234678
                formatted_phone = f"({phone_normalized[:2]}) {phone_normalized[2:7]}-{phone_normalized[7:]}"
            elif len(phone_normalized) == 10:  # Fixo: 1234567890
                formatted_phone = f"({phone_normalized[:2]}) {phone_normalized[2:6]}-{phone_normalized[6:]}"
            else:
                formatted_phone = telefone # Fallback se não reconhecer formato
            
            payload = {
                'nome': nome,
                'telefone': formatted_phone,
                'email': email_ficticio,
                # Campos opcionais mas úteis
                'cpf': cpf if cpf else '',
                'rg': '',
                'data_nascimento': '',
                'notas': 'Criado via Chatbot WhatsApp'
            }
            
            logger.info(f"Criando paciente: {nome} (CPF: {cpf}, Tel: {formatted_phone})")
            response = requests.post(url, json=payload, headers=self._get_headers(), timeout=10)
            
            if response.status_code in [200, 201]:
                data = response.json()
                # A resposta pode variar dependendo da implementação do controller
                # Assumindo que retorna o ID ou o objeto criado
                if data.get('id'):
                    return {'id': data.get('id'), 'nome': nome, 'telefone': telefone}
                elif data.get('sucesso'): # Ajuste conforme retorno real do controller
                     # Se o controller não retornar o ID explicitamente no corpo principal,
                     # teremos que buscar o paciente recém criado pelo telefone
                     return self.get_pacient_by_phone(telefone)
                
                # Tentar buscar logo em seguida se não retornou ID claro
                return self.get_pacient_by_phone(telefone)
            else:
                logger.error(f"Erro ao criar paciente: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Erro ao criar paciente: {e}")
            return None

    def gerar_horario_disponiveis(self, date: str) -> List[str]:
        """
        Busca horários disponíveis para uma data específica.
        
        Args:
            date: Data no formato DD/MM/YYYY
        
        Returns:
            Lista de horários disponíveis no formato HH:MM
        """
        try:
            # Converter data de DD/MM/YYYY para YYYY-MM-DD
            date_obj = datetime.strptime(date, "%d/%m/%Y")
            
            # Verificar se a data não é no passado
            if date_obj.date() < datetime.now().date():
                return []
            
            # Definir intervalo para buscar disponibilidade (dia inteiro)
            date_from = date_obj.strftime("%Y-%m-%d 00:00:00")
            date_to = date_obj.strftime("%Y-%m-%d 23:59:59")
            
            url = f"{self.base_url}/api/appointments/availability"
            params = {
                'from': date_from,
                'to': date_to,
                'slot_minutes': 60  # Consultas de 1 hora
            }
            
            logger.info(f"Buscando horários disponíveis para {date}")
            response = requests.get(url, headers=self._get_headers(), params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok'):
                    slots = data.get('available_slots', [])
                    # Extrair apenas os horários (HH:MM)
                    horarios = [
                        datetime.fromisoformat(slot['start'].replace('Z', '+00:00')).strftime("%H:%M")
                        for slot in slots
                    ]
                    logger.info(f"Horários disponíveis: {horarios}")
                    return horarios
            else:
                logger.error(f"Erro ao buscar disponibilidade: {response.status_code}")
                # Fallback: retornar horários padrão
                return ["9:00", "10:00", "11:00", "14:00", "15:00", "16:00"]
                
        except Exception as e:
            logger.error(f"Erro ao buscar horários: {e}")
            # Fallback: retornar horários padrão
            return ["9:00", "10:00", "11:00", "14:00", "15:00", "16:00"]
    
    def criar_agendamento(self, dados: Dict) -> Optional[Dict]:
        """
        Cria um novo agendamento.
        
        Args:
            dados: Dicionário com:
                - pacient_id: ID do paciente
                - date: Data no formato DD/MM/YYYY
                - time: Horário no formato HH:MM
                - status: Status do agendamento (default: 'agendado')
        
        Returns:
            Dados do agendamento criado ou None em caso de erro
        """
        try:
            # Converter data e hora para formato ISO
            date_str = dados['date']
            time_str = dados['time']
            datetime_obj = datetime.strptime(f"{date_str} {time_str}", "%d/%m/%Y %H:%M")
            
            horario_inicio = datetime_obj.strftime("%Y-%m-%d %H:%M:%S")
            horario_fim = (datetime_obj + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
            
            url = f"{self.base_url}/api/appointments"
            payload = {
                'paciente_id': dados['pacient_id'],
                'horario_inicio': horario_inicio,
                'horario_fim': horario_fim,
                'status': dados.get('status', 'agendado')
            }
            
            logger.info(f"Criando agendamento para paciente {dados['pacient_id']} em {horario_inicio}")
            logger.info(f"Payload: {payload}")
            response = requests.post(url, json=payload, headers=self._get_headers(), timeout=10)
            
            logger.info(f"Status da criação: {response.status_code}")
            
            if response.status_code == 201:
                data = response.json()
                if data.get('ok'):
                    agendamento_id = data.get('id')
                    logger.info(f"Agendamento criado com sucesso! ID: {agendamento_id}")
                    
                    # Retornar no formato compatível com MockApi
                    return {
                        'id': agendamento_id,
                        'pacient_id': dados['pacient_id'],
                        'date': dados['date'],
                        'time': dados['time'],
                        'status': dados.get('status', 'agendado'),
                        'created_at': datetime.now().isoformat()
                    }
            else:
                logger.error(f"Erro ao criar agendamento: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            logger.error(f"Erro ao criar agendamento: {e}")
            return None
    
    def listar_agendamentos(self, pacient_id: int) -> List[Dict]:
        """
        Lista todos os agendamentos de um paciente.
        
        Args:
            pacient_id: ID do paciente
        
        Returns:
            Lista de agendamentos
        """
        try:
            url = f"{self.base_url}/api/appointments"
            params = {
                'patient_id': pacient_id
            }
            
            logger.info(f"Listando agendamentos do paciente {pacient_id}")
            response = requests.get(url, headers=self._get_headers(), params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok'):
                    appointments = data.get('appointments', [])
                    
                    # Adaptar formato para compatibilidade com MockApi
                    agendamentos = []
                    for apt in appointments:
                        # Converter ISO datetime para formato DD/MM/YYYY e HH:MM
                        horario_inicio = datetime.fromisoformat(apt['horario_inicio'].replace('Z', '+00:00'))
                        
                        agendamentos.append({
                            'id': apt['id'],
                            'pacient_id': apt['paciente_id'],
                            'date': horario_inicio.strftime("%d/%m/%Y"),
                            'time': horario_inicio.strftime("%H:%M"),
                            'status': apt['status'],
                            'created_at': apt['criado_em']
                        })
                    
                    logger.info(f"Encontrados {len(agendamentos)} agendamentos")
                    return agendamentos
            else:
                logger.error(f"Erro ao listar agendamentos: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Erro ao listar agendamentos: {e}")
            return []
    
    def cancelar_agendamento(self, agendamento_id: int) -> bool:
        """
        Cancela um agendamento.
        
        Args:
            agendamento_id: ID do agendamento
        
        Returns:
            True se cancelado com sucesso, False caso contrário
        """
        try:
            url = f"{self.base_url}/api/appointments/{agendamento_id}"
            
            logger.info(f"Cancelando agendamento {agendamento_id}")
            response = requests.delete(url, headers=self._get_headers(), timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('ok'):
                    logger.info(f"Agendamento {agendamento_id} cancelado com sucesso")
                    return True
            else:
                logger.error(f"Erro ao cancelar agendamento: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Erro ao cancelar agendamento: {e}")
            return False


# Criar instância global (singleton) para reutilização
_api_client = None

def get_api_client() -> PsiFacilitaClient:
    """Retorna a instância global do cliente da API."""
    global _api_client
    if _api_client is None:
        _api_client = PsiFacilitaClient()
    return _api_client
