from whatsapp_api import WhatsAppAPI
from mockapi import MockApi
from api_client import PsiFacilitaClient  # Nova API real
from datetime import datetime, timedelta
import re


class ChatbotAtendimento:
    def __init__(self, whatsapp_api, api_client):
        """
        Inicializa o chatbot.
        
        Args:
            whatsapp_api: Instância da API do WhatsApp
            api_client: Instância da API (pode ser MockApi ou PsiFacilitaClient)
        """
        self.whatsapp_api = whatsapp_api
        self.mock_api = api_client  
        self.sessions = {}
        
    def clean_old_sessions(self):
        """Remove sessões antigas para evitar memory leak."""
        now = datetime.now()
        to_remove = []
        for number, session in self.sessions.items():
            last_activity = session.get('last_activity')
            if last_activity:
                # Remove sessões mais antigas que 24 horas
                if now - last_activity > timedelta(hours=24):
                    to_remove.append(number)
        
        for number in to_remove:
            del self.sessions[number]

    def get_or_create_session(self, number):
        """Obtém ou cria uma sessão para o número de telefone fornecido."""
        if number not in self.sessions:
            self.sessions[number] = {
                'state': 'initial',
                'data': {},
                'pacient': None,
                'last_activity': datetime.now()
            }
        else:
            # Atualizar última atividade
            self.sessions[number]['last_activity'] = datetime.now()
        return self.sessions[number]

    def _ensure_patient_registered(self, number):
        """
        Método legado/auxiliar. 
        Agora a verificação é feita no handle_message para iniciar o fluxo de cadastro.
        Mantido apenas para compatibilidade se for chamado de outros lugares, 
        mas idealmente não deve criar pacientes automaticamente sem CPF.
        """
        session = self.get_or_create_session(number)
        if session.get('pacient') and isinstance(session['pacient'].get('id'), int):
            return session['pacient']
        
        patient = self.mock_api.get_pacient_by_phone(number)
        if patient:
            session['pacient'] = patient
            return patient
            
        return None

    def handle_message(self, number, message):
        """ Processar mensagem recebida"""
        print(f"🤖 ChatbotAtendimento.handle_message chamado para {number}: '{message}'")
        session = self.get_or_create_session(number)
        print(f"📊 Estado da sessão: {session['state']}")
            
        # Se estivermos no fluxo de cadastro, não tentamos buscar o paciente automaticamente
        if session['state'] in ['waiting_name', 'waiting_cpf']:
            if session['state'] == 'waiting_name':
                return self.handle_registration_name(number, message)
            elif session['state'] == 'waiting_cpf':
                return self.handle_registration_cpf(number, message)

        # Garantir que temos dados do paciente (busca preguiçosa ou na primeira msg)
        if not session.get('pacient') or not isinstance(session['pacient'].get('id'), int):
             # Tenta buscar, se não achar, inicia fluxo de cadastro
             patient = self.mock_api.get_pacient_by_phone(number)
             if patient:
                 session['pacient'] = patient
             else:
                 # Iniciar fluxo de cadastro
                 print(f"👤 Paciente não encontrado. Iniciando cadastro para {number}...")
                 session['state'] = 'waiting_name'
                 return self.whatsapp_api.send_message(number, "Olá! 👋 Não encontrei seu cadastro.\n\nQual é o seu *nome completo*?")
            
        if session['state'] == 'initial':
            print(f"🏁 Estado inicial - verificando mensagem: '{message}'")
            # Verificar se é uma opção de menu (número ou botão)
            if message.strip() in ['1', '2', '3', 'button_0', 'button_1', 'button_2']:
                print(f"🔢 Opção de menu detectada: {message}")
                return self.handle_main_option(number, message)
            else:
                # Primeira interação ou mensagem não numérica - mostrar menu
                print(f"📋 Mostrando menu principal")
                return self.show_main_menu(number)
        elif session['state'] == 'choose_date':
            return self.handle_date_choice(number, message)
        elif session['state'] == 'choose_time':
            return self.handle_time_choice(number, message)
        elif session['state'] == 'confirm_appointment':
            return self.handle_appointment_confirmation(number, message)
        elif session['state'] == 'cancel_appointment':
            return self.handle_cancel_appointment(number, message)
        else:
            return self.show_main_menu(number)
        

    def show_main_menu(self, number):
        """ Mostra o menu principal ao usuário."""
        print(f"📋 Mostrando menu principal para {number}")
        session = self.get_or_create_session(number)
        session['state'] = 'initial'
        message = "Olá! 👋 Bem-vindo ao nosso sistema de atendimento!\n\nComo posso ajudar você hoje?"

        buttons = [
            "Agendar consulta",
            "Ver consultas",
            "Cancelar consulta"
        ]

        return self.whatsapp_api.send_interactive_message(number, message, buttons)

    def handle_main_option(self, number, option):
        """Lida com a opção escolhida no menu principal."""
        session = self.get_or_create_session(number)

        option = option.strip()

        if option == '1' or option == 'button_0':
            return self.start_appointment(number)
        elif option == '2' or option == 'button_1':
            return self.show_appointments(number)
        elif option == '3' or option == 'button_2':
            return self.start_cancel_appointment(number)
        else:
            message = """❌ Opção inválida! 

Por favor, use os botões ou digite MENU para voltar."""
            return self.whatsapp_api.send_message(number, message)

    def start_appointment(self, number):
        session = self.get_or_create_session(number)
        session['state'] = 'choose_date'
        
        try:
            # Gerar e mostrar datas disponíveis
            datas = self.mock_api.gerar_datas_disponiveis()
            
            if not datas:

                message = """
            Não há datas disponíveis no momento. Tente novamente mais tarde.

            Digite 'MENU' para voltar ao menu principal.
                """
                session['state'] = 'initial'
                return self.whatsapp_api.send_message(number, message)

            # Verificar quantidade de datas
            if len(datas) <= 3:
                # Usar botões interativos
                text = "📅 *Datas disponíveis:*\n\nEscolha uma data:"
                buttons = []
                
                for data in datas:
                    buttons.append(data)  # A data já é uma string formatada
                
                return self.whatsapp_api.send_interactive_message(number, text, buttons)
            else:
                # Usar numeração tradicional (mais de 3)
                message = "📅 *Datas disponíveis para agendamento:*\n\n"
                for i, data in enumerate(datas, 1):
                    message += f"{i}. {data}\n"
                message += "\nDigite o número da data desejada:"
                
                return self.whatsapp_api.send_message(number, message)
        except Exception as e:
            print(f"Erro ao gerar datas disponíveis: {e}")
            message = """
Erro interno. Tente novamente mais tarde.

Digite 'MENU' para voltar ao menu principal.
            """
            session['state'] = 'initial'
            return self.whatsapp_api.send_message(number, message)


    def handle_date_choice(self, number, option):
        '''Lida com a escolha da data pelo usuário.'''
        session = self.get_or_create_session(number)
        
        try:
            datas = self.mock_api.gerar_datas_disponiveis()
            if not datas:
                message = "Não há datas disponíveis. Digite MENU para voltar."
                session['state'] = 'initial'
                return self.whatsapp_api.send_message(number, message)
            
            option = option.strip()
            
            # Mapear button_X para índice
            if option == 'button_0':
                index = 0
            elif option == 'button_1':
                index = 1
            elif option == 'button_2':
                index = 2
            elif option.isdigit():
                index = int(option) - 1
            else:
                raise ValueError("Opção inválida")
            
            if 0 <= index < len(datas):
                chosen_date = datas[index]
                session['data']['date'] = chosen_date
                session['state'] = 'choose_time'
                
                # Mostrar horários disponíveis
                horarios = self.mock_api.gerar_horario_disponiveis(chosen_date)
                
                if not horarios:
                    message = f"Não há horários disponíveis para {chosen_date}. Escolha outra data."
                    session['state'] = 'choose_date'
                    return self.whatsapp_api.send_message(number, message)

                # Verificar quantidade de horários
                if len(horarios) <= 3:
                    
                    text = f"🕒 *Horários disponíveis para {chosen_date}:*\n\nEscolha um horário:"
                    buttons = []
                    
                    for horario in horarios:
                        buttons.append(horario) 
                    
                    return self.whatsapp_api.send_interactive_message(number, text, buttons)
                else:
                    # Usar numeração tradicional (mais de 3)
                    message = f"🕒 *Horários disponíveis para {chosen_date}:*\n\n"
                    for i, horario in enumerate(horarios, 1):
                        message += f"{i}. {horario}\n"
                    message += "\nDigite o número do horário desejado:"
                    
                    return self.whatsapp_api.send_message(number, message)
                
        except Exception as e:
            print(f"Erro ao processar escolha de data: {e}")
            message = """
Erro interno. Reiniciando processo de agendamento.

Digite 'MENU' para voltar ao menu principal.
            """
            session['state'] = 'initial'
            session['data'] = {}
            return self.whatsapp_api.send_message(number, message)
    
    def handle_time_choice(self, number, option):
        """"Lida com a escolha do horário pelo usuário."""
        session = self.get_or_create_session(number)
        date = session['data'].get('date')
        horarios = self.mock_api.gerar_horario_disponiveis(date)
        
        try:
            option = option.strip()
            
            # Mapear button_X para índice
            if option == 'button_0':
                index = 0
            elif option == 'button_1':
                index = 1
            elif option == 'button_2':
                index = 2
            elif option.isdigit():
                index = int(option) - 1
            else:
                raise ValueError("Opção inválida")
            
            if 0 <= index < len(horarios):
                chosen_time = horarios[index]
                session['data']['time'] = chosen_time
                session['state'] = 'confirm_appointment'
                
                message = f"""✅ Perfeito!

    📅 Data: {date}
    🕒 Horário: {chosen_time}

    Confirma este agendamento?"""
                
                buttons = [
                    "✅ Confirmar",
                    "❌ Cancelar"
                ]

                return self.whatsapp_api.send_interactive_message(number, message, buttons)
            else:
                raise ValueError
        except ValueError:
            message = "❌ Opção inválida. Por favor, escolha um horário válido."
            return self.whatsapp_api.send_message(number, message)


    def handle_appointment_confirmation(self, number, answer):
        session = self.get_or_create_session(number)
        
        answer = answer.strip()

        if answer == '1' or answer == 'button_0' :
            # Usuario confirmou
            data_appointment = {
                'pacient_id': session['pacient']['id'],
                'date': session['data']['date'],
                'time': session['data']['time'],
                'status': 'agendado'
            }
            agendamento = self.mock_api.criar_agendamento(data_appointment)
            session['state'] = 'initial'  
            session['data'] = {}  
            
            
            if agendamento:
                message = f"""✅ *Agendamento confirmado!*

🆔 ID: {agendamento['id']}
📅 Data: {data_appointment['date']}
🕒 Horário: {data_appointment['time']}

Obrigado por usar nosso sistema!

Digite MENU para voltar ao menu principal."""
            else:
                message = f"""❌ *Erro ao criar agendamento!*

Não foi possível confirmar seu agendamento no momento.
Por favor, tente novamente mais tarde.

Digite MENU para voltar ao menu principal."""
            
            return self.whatsapp_api.send_message(number, message)
        
            
        elif answer == '2' or answer == 'button_1':

            session['state'] = 'initial' 
            session['data'] = {}  
            message = "❌ Agendamento cancelado. Digite MENU para voltar ao menu principal."
            return self.whatsapp_api.send_message(number, message)
        else:
            # Opção inválida
            message = """
Opção inválida. Por favor, digite:
1 - Para confirmar o agendamento
2 - Para cancelar
            """
            return self.whatsapp_api.send_message(number, message)

    def show_appointments(self, number):
        session = self.get_or_create_session(number)
        pacient_id = session['pacient']['id']
        agendamentos = self.mock_api.listar_agendamentos(pacient_id)
        
        if not agendamentos:
            message = """
Você não tem agendamentos.

Digite 'MENU' para voltar ao menu principal.
            """
            return self.whatsapp_api.send_message(number, message)
        
        message = "*Seus Agendamentos:*\n"
        for ag in agendamentos:
            message += f"- ID: {ag['id']}, Data: {ag['date']}, Horário: {ag['time']}, Status: {ag['status']}\n"
        
        message += "\nDigite 'MENU' para voltar ao menu principal."
        return self.whatsapp_api.send_message(number, message)

    def start_cancel_appointment(self, number):
        """Inicia o processo de cancelamento de agendamento."""
        session = self.get_or_create_session(number)
        pacient_id = session['pacient']['id']
        agendamentos = self.mock_api.listar_agendamentos(pacient_id)
        
        if not agendamentos:
            message = """
Você não tem agendamentos para cancelar.

Digite 'MENU' para voltar ao menu principal.
            """
            return self.whatsapp_api.send_message(number, message)
        
        # Filtrar apenas agendamentos ativos
        agendamentos_ativos = [ag for ag in agendamentos if ag['status'] in ['agendado', 'confirmado', 'scheduled']]
        
        if not agendamentos_ativos:
            message = """
Você não tem agendamentos ativos para cancelar.

Digite 'MENU' para voltar ao menu principal.
            """
            return self.whatsapp_api.send_message(number, message)
        
        session['state'] = 'cancel_appointment'
        session['data']['agendamentos_cancelaveis'] = agendamentos_ativos
        
        # Verificar quantidade de agendamentos
        if len(agendamentos_ativos) <= 3:

            text = "📋 *Seus agendamentos:*\n\n"
            buttons = []
            
            for i, ag in enumerate(agendamentos_ativos, 1):
                text += f"📅 {ag['date']} às {ag['time']}\n"

                buttons.append(f"Cancelar {i}")
            
            text += "\nQual deseja cancelar?"
            return self.whatsapp_api.send_interactive_message(number, text, buttons)
        else:
            message = "📋 *Agendamentos que podem ser cancelados:*\n\n"
            for i, ag in enumerate(agendamentos_ativos, 1):
                message += f"{i}. 📅 {ag['date']} - 🕒 {ag['time']}\n"
            
            message += "\nDigite o número do agendamento que deseja cancelar:"
            return self.whatsapp_api.send_message(number, message)

    def handle_cancel_appointment(self, number, option):
        """Processa o cancelamento do agendamento escolhido."""
        session = self.get_or_create_session(number)
        agendamentos = session['data'].get('agendamentos_cancelaveis', [])
        
        try:
            option = option.strip()
            

            if option == 'button_0':
                index = 0
            elif option == 'button_1':
                index = 1
            elif option == 'button_2':
                index = 2
            else:

                index = int(option) - 1
            
            if 0 <= index < len(agendamentos):
                agendamento = agendamentos[index]
                resultado = self.mock_api.cancelar_agendamento(agendamento['id'])
                
                session['state'] = 'initial'
                session['data'] = {}
                
                if resultado:
                    message = f"""✅ *Agendamento cancelado!*

    🆔 ID: {agendamento['id']}
    📅 Data: {agendamento['date']}
    🕒 Horário: {agendamento['time']}

    Digite MENU para voltar ao menu principal."""
                else:
                    message = "❌ Erro ao cancelar. Tente novamente.\n\nDigite MENU para voltar."
                
                return self.whatsapp_api.send_message(number, message)
            else:
                raise ValueError
        except ValueError:
            message = "❌ Opção inválida. Por favor, escolha um número válido."
            return self.whatsapp_api.send_message(number, message)

    def handle_registration_name(self, number, message):
        session = self.get_or_create_session(number)
        name = message.strip()
        if len(name) < 3:
            return self.whatsapp_api.send_message(number, "O nome deve ter pelo menos 3 letras. Por favor, digite seu nome completo:")
        
        session['data']['temp_name'] = name
        session['state'] = 'waiting_cpf'
        return self.whatsapp_api.send_message(number, f"Obrigado, {name}!\n\nAgora, por favor, digite seu *CPF* (apenas números):")

    def handle_registration_cpf(self, number, message):
        session = self.get_or_create_session(number)
        cpf = re.sub(r'\D', '', message.strip()) # Remove não numéricos
        
        if len(cpf) != 11:
             return self.whatsapp_api.send_message(number, "CPF inválido. O CPF deve ter 11 dígitos. Tente novamente:")
        
        name = session['data'].get('temp_name')
        
        # Tentar criar o paciente
        print(f"📝 Tentando cadastrar: {name}, CPF: {cpf}, Tel: {number}")
        new_patient = self.mock_api.criar_paciente(name, number, cpf)
        
        if new_patient:
            print(f"✅ Paciente cadastrado com sucesso: ID {new_patient['id']}")
            session['pacient'] = new_patient
            session['state'] = 'initial'
            session['data'] = {} # Limpa dados temporários
            
            # Mostra o menu principal após o cadastro
            return self.show_main_menu(number)
        else:
            print("❌ Falha ao cadastrar paciente.")
            return self.whatsapp_api.send_message(number, "Desculpe, houve um erro ao realizar seu cadastro. Tente novamente mais tarde ou entre em contato com a clínica.")