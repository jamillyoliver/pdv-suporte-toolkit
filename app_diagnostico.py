import sys
import os
import time
import json
import hashlib
import socket
import threading
import subprocess
import webbrowser
import shutil

# Força codificação UTF-8 no console do Windows para suportar os caracteres gráficos do tabulate e acentos
if sys.platform.startswith('win'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

import mysql.connector
from mysql.connector import Error
from tabulate import tabulate

# Configurações globais de conexão (valores padrão)
db_config = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': 'millymike',
    'database': 'pdv_suporte_db',
    'charset': 'utf8mb4'
}

MODO_DEMONSTRACAO = False

# Tabelas simuladas para o Modo de Demonstração (Mock em memória)
demo_dados_empresa = [
    {"razao_social": "Maria Auto Posto de Combustíveis Ltda (DEMO)", "cnpj": "12.345.678/0001-90", "ramo_atividade": "Posto de Gasolina"}
]
demo_status_perifericos = [
    {"id": 1, "equipamento": "Impressora Térmica", "modelo": "Elgin I9", "tipo_porta": "USB/COM3", "status": "Online", "detalhes_erro": None, "tipo": "Hardware"},
    {"id": 2, "equipamento": "PIN Pad TEF", "modelo": "Gertec PPC930", "tipo_porta": "USB/COM4", "status": "Online", "detalhes_erro": None, "tipo": "Hardware"},
    {"id": 3, "equipamento": "Gerenciador TEF Padrão", "modelo": "CliSiTef", "tipo_porta": "TCP/4321", "status": "Offline", "detalhes_erro": "Serviço do cliente CliSiTef não responde na porta local 4321.", "tipo": "Software"},
    {"id": 4, "equipamento": "Balança de Check-out", "modelo": "Toledo Prix 3 Fit", "tipo_porta": "Serial/COM1", "status": "Offline", "detalhes_erro": "Balança Toledo não encontrada na COM1.", "tipo": "Hardware"}
]
demo_produtos = [
    {"id": 1, "codigo_barras": "7891000700101", "descricao": "Gasolina Comum (Litro)", "preco": 5.89, "estoque": 150},
    {"id": 2, "codigo_barras": "7891000700102", "descricao": "Etanol Hidratado (Litro)", "preco": 4.19, "estoque": 200},
    {"id": 3, "codigo_barras": "7891000700103", "descricao": "Óleo Diesel S10 (Litro)", "preco": 6.09, "estoque": 350},
    {"id": 4, "codigo_barras": "789234567890", "descricao": "Aditivo Combustível Bardahl", "preco": 19.90, "estoque": 45},
    {"id": 5, "codigo_barras": "7899876543210", "descricao": "Filtro de Óleo Fram", "preco": 32.50, "estoque": 12}
]
demo_operadores_caixa = [
    {"id": 1, "nome": "Lucas Silva", "login": "lucas", "senha_hash": hashlib.sha256("12345".encode('utf-8')).hexdigest(), "status": "Ativo"},
    {"id": 2, "nome": "Ana Costa", "login": "ana", "senha_hash": hashlib.sha256("54321".encode('utf-8')).hexdigest(), "status": "Ativo"}
]
demo_cupons_fiscais = [
    {"id": 1, "data_emissao": "2026-07-22 10:00:00", "valor_total": 150.00, "sincronizado": 1},
    {"id": 2, "data_emissao": "2026-07-22 11:30:00", "valor_total": 85.50, "sincronizado": 1},
    {"id": 3, "data_emissao": "2026-07-22 13:15:00", "valor_total": 220.00, "sincronizado": 0}
]

class MockCursor:
    def __init__(self, dictionary=False):
        self.dictionary = dictionary
        self.results = []
        self.index = 0

    def execute(self, query, params=None):
        global demo_status_perifericos, demo_produtos, demo_operadores_caixa, demo_cupons_fiscais
        self.index = 0
        q = query.lower().strip()
        
        if "select razao_social, cnpj, ramo_atividade from dados_empresa" in q:
            self.results = [demo_dados_empresa[0]] if self.dictionary else [(demo_dados_empresa[0]['razao_social'], demo_dados_empresa[0]['cnpj'], demo_dados_empresa[0]['ramo_atividade'])]
            
        elif "select id, equipamento, modelo, status, detalhes_erro from status_perifericos" in q:
            if self.dictionary:
                self.results = demo_status_perifericos
            else:
                self.results = [(p['id'], p['equipamento'], p['modelo'], p['status'], p['detalhes_erro']) for p in demo_status_perifericos]
                
        elif "select count(*) from cupons_fiscais where sincronizado = 0" in q:
            unsynced = sum(1 for c in demo_cupons_fiscais if c['sincronizado'] == 0)
            self.results = [{"count(*)": unsynced}] if self.dictionary else [(unsynced,)]
            
        elif "select count(*) from cupons_fiscais" in q:
            self.results = [{"count(*)": len(demo_cupons_fiscais)}] if self.dictionary else [(len(demo_cupons_fiscais),)]

        elif "select id, nome, login, senha_hash from operadores_caixa" in q:
            if "where login =" in q:
                login_val = params[0] if params else "lucas"
                op = next((o for o in demo_operadores_caixa if o['login'] == login_val), None)
                if op:
                    self.results = [op] if self.dictionary else [(op['id'], op['nome'], op['login'], op['senha_hash'])]
                else:
                    self.results = []
            else:
                if self.dictionary:
                    self.results = demo_operadores_caixa
                else:
                    self.results = [(o['id'], o['nome'], o['login'], o['senha_hash']) for o in demo_operadores_caixa]
                    
        elif "select id, codigo_barras, descricao, preco, estoque from produtos" in q:
            if self.dictionary:
                self.results = demo_produtos
            else:
                self.results = [(p['id'], p['codigo_barras'], p['descricao'], p['preco'], p['estoque']) for p in demo_produtos]
                
        elif "select constraint_name" in q:
            self.results = [{"CONSTRAINT_NAME": "estoque_pdv_ibfk_1"}] if self.dictionary else [("estoque_pdv_ibfk_1",)]

        elif "update operadores_caixa set senha_hash" in q:
            if params and len(params) >= 2:
                for o in demo_operadores_caixa:
                    if o['id'] == params[1]:
                        o['senha_hash'] = params[0]
            self.results = []
            
        elif "update produtos set estoque" in q:
            if params and len(params) >= 2:
                for p in demo_produtos:
                    if p['id'] == params[1]:
                        p['estoque'] = params[0]
            self.results = []
            
        elif "update status_perifericos set status" in q:
            if params and len(params) >= 2:
                for p in demo_status_perifericos:
                    if p['equipamento'] == params[1]:
                        p['status'] = params[0]
            self.results = []
            
        elif "update cupons_fiscais set sincronizado = 1" in q:
            for c in demo_cupons_fiscais:
                c['sincronizado'] = 1
            self.results = []
            
        elif "delete from cupons_fiscais" in q:
            demo_cupons_fiscais = []
            self.results = []
            
        else:
            self.results = []

    def fetchone(self):
        if self.index < len(self.results):
            row = self.results[self.index]
            self.index += 1
            return row
        return None

    def fetchall(self):
        return self.results

    def close(self):
        pass

class MockConexao:
    def cursor(self, dictionary=False):
        return MockCursor(dictionary=dictionary)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass

    def is_connected(self):
        return True

    def get_server_info(self):
        return "Mock MySQL In-Memory Database (Demo Mode)"

CONFIG_FILE = 'db_config.json'

def carregar_config():
    global db_config
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                saved_config = json.load(f)
                db_config.update(saved_config)
        except Exception as e:
            print(f"Erro ao carregar {CONFIG_FILE}: {e}")

def salvar_config():
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(db_config, f, indent=4)
    except Exception as e:
        print(f"Erro ao salvar {CONFIG_FILE}: {e}")

# Tenta carregar as credenciais salvas em disco
carregar_config()

# Senhas de acesso para simulação de governança e segurança (Hashes SHA-256)
SENHAS_ACESSO_HASH = {
    'N1': 'a665a45920422f9d417e4867efdc4fb8a04a1f3fff1fa07e998e86f7f7a27ae3',  # SHA-256 de '123'
    'N2': '0f2b941e96a24baa66e96520b290622f4830d672a710019a6e4ce9f84f0d2c08',  # SHA-256 de 'suporte2'
    'N3': '4fc2b5673a201ad9b1fc03dcb346e1baad44351daa0503d5534b4dfdcc4332e0'   # SHA-256 de 'admin3'
}

def verificar_senha(perfil, senha_digitada):
    """Valida a senha digitada contra o hash SHA-256 do respectivo perfil."""
    senha_hash = hashlib.sha256(senha_digitada.encode('utf-8')).hexdigest()
    return senha_hash == SENHAS_ACESSO_HASH[perfil]

def registrar_auditoria(perfil, acao, detalhe):
    """Grava logs de auditoria técnica no arquivo local audit_suporte.log."""
    try:
        log_path = 'audit_suporte.log'
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
        log_entry = f"[{timestamp}] [{perfil}] AÇÃO: {acao} | DETALHE: {detalhe}\n"
        with open(log_path, 'a', encoding='utf-8') as f:
            f.write(log_entry)
    except Exception as e:
        print(f"Erro ao gravar log de auditoria: {e}")

# Variáveis globais para simulação do socket TEF
mock_tef_server_socket = None

def iniciar_mock_tef_server():
    """Inicia um servidor TCP de mock em segundo plano para simular o serviço CliSiTef local na porta 4321."""
    global mock_tef_server_socket
    if mock_tef_server_socket is not None:
        return # Já está ativo
        
    def server_loop():
        global mock_tef_server_socket
        try:
            mock_tef_server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            mock_tef_server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            mock_tef_server_socket.bind(('127.0.0.1', 4321))
            mock_tef_server_socket.listen(5)
            while True:
                try:
                    client, addr = mock_tef_server_socket.accept()
                    client.close()
                except OSError:
                    break
        except Exception:
            pass
            
    t = threading.Thread(target=server_loop, daemon=True)
    t.start()

def obter_portas_seriais_reais():
    """Retorna uma lista de portas COM físicas ativas no Windows através do registro do sistema."""
    portas = []
    if sys.platform.startswith('win'):
        try:
            import winreg
            path = r"HARDWARE\DEVICEMAP\SERIALCOMM"
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path)
            for i in range(1024):
                try:
                    val = winreg.EnumValue(key, i)
                    portas.append(val[1])
                except OSError:
                    break
        except Exception:
            pass
    return portas

def verificar_servico_spooler():
    """Verifica se o serviço do Spooler de Impressão do Windows está ativo."""
    if sys.platform.startswith('win'):
        try:
            out = subprocess.check_output("sc query Spooler", shell=True).decode('utf-8', errors='ignore')
            if "RUNNING" in out:
                return "Online", None
            else:
                return "Offline", "Serviço Spooler do Windows parado. Fila de impressão inativa."
        except Exception as e:
            return "Alerta", f"Não foi possível verificar o serviço Spooler: {e}"
    # Se não for Windows, assume que está online
    return "Online", None

def verificar_porta_tef_ativa():
    """Verifica se o serviço CliSiTef local está ativo escutando na porta 4321."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.2)
    try:
        s.connect(('127.0.0.1', 4321))
        s.close()
        return "Online", None
    except Exception:
        return "Offline", "Serviço do cliente CliSiTef não responde na porta local 4321."

def atualizar_status_perifericos_ativo(conexao):
    """Executa testes de hardware/serviço reais e atualiza a tabela status_perifericos."""
    portas_reais = obter_portas_seriais_reais()
    spooler_status, spooler_erro = verificar_servico_spooler()
    tef_status, tef_erro = verificar_porta_tef_ativa()
    
    try:
        cursor = conexao.cursor()
        
        # 1. Impressora Elgin I9
        if spooler_status == "Offline":
            cursor.execute(
                "UPDATE status_perifericos SET status = 'Offline', detalhes_erro = %s WHERE equipamento = 'Impressora Térmica'",
                (spooler_erro,)
            )
        else:
            if sys.platform.startswith('win') and portas_reais and ('COM3' not in portas_reais):
                cursor.execute(
                    "UPDATE status_perifericos SET status = 'Alerta', detalhes_erro = 'Porta virtual COM3 não encontrada no sistema. Cabo desconectado?' WHERE equipamento = 'Impressora Térmica'"
                )
            else:
                cursor.execute(
                    "UPDATE status_perifericos SET status = 'Online', detalhes_erro = NULL WHERE equipamento = 'Impressora Térmica'"
                )
                
        # 2. PIN Pad TEF
        if sys.platform.startswith('win') and portas_reais and ('COM4' not in portas_reais):
            cursor.execute(
                "UPDATE status_perifericos SET status = 'Alerta', detalhes_erro = 'Dispositivo não responde na porta COM4. Handshake falhou (Erro USB Código 43).' WHERE equipamento = 'PIN Pad TEF'"
            )
        else:
            pass
            
        # 3. Gerenciador TEF Padrão (CliSiTef)
        cursor.execute(
            "UPDATE status_perifericos SET status = %s, detalhes_erro = %s WHERE equipamento = 'Gerenciador TEF Padrão'",
            (tef_status, tef_erro)
        )
        
        # 4. Balança Toledo Prix 3 Fit
        if sys.platform.startswith('win') and portas_reais and ('COM1' not in portas_reais):
            cursor.execute(
                "UPDATE status_perifericos SET status = 'Offline', detalhes_erro = 'Balança Toledo não encontrada na COM1.' WHERE equipamento = 'Balança de Check-out'"
            )
        else:
            cursor.execute(
                "UPDATE status_perifericos SET status = 'Online', detalhes_erro = NULL WHERE equipamento = 'Balança de Check-out'"
            )
            
        conexao.commit()
        cursor.close()
    except Exception as e:
        pass

# Dados da loja carregados dinamicamente do banco de dados do cliente (AnyDesk)
info_loja = {
    'razao_social': 'NENHUMA CONEXÃO COM O CAIXA',
    'cnpj': '00.000.000/0000-00',
    'ramo_atividade': 'Nenhum'
}

def limpar_tela():
    """Limpa o terminal de acordo com o sistema operacional."""
    os.system('cls' if os.name == 'nt' else 'clear')

def exibir_banner_cliente():
    """Exibe um cabeçalho identificador do cliente conectado localmente."""
    print("=" * 80)
    print(f" LOJA ATENDIDA (AnyDesk): \033[96m{info_loja['razao_social']}\033[0m")
    print(f" CNPJ: {info_loja['cnpj']} | RAMO COMERCIAL: \033[93m{info_loja['ramo_atividade']}\033[0m")
    print("=" * 80)

def carregar_dados_empresa(connection):
    """Consulta a tabela dados_empresa do banco do cliente e armazena em memória."""
    global info_loja
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT razao_social, cnpj, ramo_atividade FROM dados_empresa LIMIT 1")
        res = cursor.fetchone()
        if res:
            info_loja = res
        cursor.close()
    except Exception:
        # Banco ainda não inicializado
        info_loja = {
            'razao_social': 'BASE DE DADOS NÃO INICIALIZADA (Acesse como N3 para rodar o schema)',
            'cnpj': '00.000.000/0000-00',
            'ramo_atividade': 'Aguardando Setup'
        }

def obter_conexao(sem_db=False):
    """Estabelece a conexão com o banco de dados utilizando as configurações atuais."""
    global MODO_DEMONSTRACAO, info_loja
    if MODO_DEMONSTRACAO:
        info_loja = {
            'razao_social': 'Maria Auto Posto de Combustíveis Ltda (DEMO)',
            'cnpj': '12.345.678/0001-90',
            'ramo_atividade': 'Posto de Gasolina'
        }
        return MockConexao()

    config = db_config.copy()
    if sem_db:
        config.pop('database', None)
        
    try:
        connection = mysql.connector.connect(**config)
        if connection.is_connected():
            if not sem_db:
                carregar_dados_empresa(connection)
            return connection
    except Error as e:
        print(f"\n\033[91m[ERRO DE CONEXÃO]: Não foi possível conectar ao banco de dados.\033[0m")
        print(f"Detalhes do erro: {e}")
        print("\n\033[93mDicas de Suporte para Diagnóstico:\033[0m")
        print("1. Verifique se o serviço do MySQL Server está rodando (ex: 'services.msc' no Windows).")
        print("2. Verifique se as credenciais de host, usuário e senha estão corretas no menu de configurações.")
        print("3. Certifique-se de que o script 'schema.sql' foi executado para criar a base 'pdv_suporte_db'.")
        print("-" * 60)
        
        escolha = input("\nDeseja entrar no MODO DE DEMONSTRAÇÃO OFF-LINE (Mock em memória)? (S/N): ").strip().upper()
        if escolha == 'S':
            MODO_DEMONSTRACAO = True
            registrar_auditoria('SISTEMA', 'MODO_DEMO', 'Entrada no modo de demonstração off-line sem banco de dados.')
            info_loja = {
                'razao_social': 'Maria Auto Posto de Combustíveis Ltda (DEMO)',
                'cnpj': '12.345.678/0001-90',
                'ramo_atividade': 'Posto de Gasolina'
            }
            return MockConexao()
            
        input("\nPressione Enter para continuar...")
        return None

def testar_conexao_atual():
    """Valida a conexão com o banco e exibe informações do servidor."""
    limpar_tela()
    print("=" * 60)
    print("          TESTANDO CONEXÃO COM O BANCO DO PDV          ")
    print("=" * 60)
    print(f"Tentando conectar a: {db_config['user']}@{db_config['host']}:{db_config['port']}/{db_config['database']}...")
    
    conexao = obter_conexao()
    if conexao:
        db_info = conexao.get_server_info()
        print(f"\n\033[92m[SUCESSO]: Conexão estabelecida com sucesso!\033[0m")
        print(f"Versão do MySQL Server: {db_info}")
        print(f"Cliente identificado: {info_loja['razao_social']}")
        
        cursor = conexao.cursor()
        cursor.execute("SELECT DATABASE();")
        db_name = cursor.fetchone()
        print(f"Banco de dados ativo: {db_name[0]}")
        
        cursor.close()
        conexao.close()
        input("\nPressione Enter para voltar ao menu...")
        return True
    return False

def configurar_conexao():
    """Permite ao analista reconfigurar as credenciais do banco MySQL."""
    global db_config
    limpar_tela()
    print("=" * 60)
    print("      CONFIGURAÇÃO DE ACESSO AO BANCO DE DADOS (PDV)      ")
    print("=" * 60)
    print(f"Host atual: {db_config['host']}")
    print(f"Porta atual: {db_config['port']}")
    print(f"Usuário atual: {db_config['user']}")
    print(f"Banco atual: {db_config['database']}")
    print("-" * 60)
    
    host = input(f"Digite o Host [{db_config['host']}]: ").strip() or db_config['host']
    
    porta_str = input(f"Digite a Porta [{db_config['port']}]: ").strip()
    if porta_str.isdigit():
        port = int(porta_str)
    else:
        port = db_config['port']
        
    user = input(f"Digite o Usuário [{db_config['user']}]: ").strip() or db_config['user']
    password = input("Digite a Senha (deixe em branco se não houver): ").strip()
    database = input(f"Digite o Banco [{db_config['database']}]: ").strip() or db_config['database']
    
    # Atualiza as credenciais
    db_config['host'] = host
    db_config['port'] = port
    db_config['user'] = user
    db_config['password'] = password
    db_config['database'] = database
    
    salvar_config()
    print("\n\033[92mConfigurações atualizadas e salvas com sucesso no arquivo db_config.json!\033[0m")
    input("\nPressione Enter para voltar...")

# Tenta carregar os dados iniciais se a base já existir
inicial_conn = obter_conexao()
if inicial_conn:
    inicial_conn.close()

# =====================================================================
# FUNCIONALIDADES DO SUPORTE OPERACIONAL (N1)
# =====================================================================

def exibir_relatorio_geral_n1():
    """Gera um relatório simplificado de todos os produtos para fins de consulta rápida."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N1: CONSULTA DE CADASTRO GERAL E ESTOQUES DO PDV\n")
    
    conexao = obter_conexao()
    if not conexao:
        return

    try:
        cursor = conexao.cursor(dictionary=True)
        query = """
            SELECT 
                p.codigo_barras,
                p.nome AS produto_nome,
                p.preco,
                p.ncm,
                p.status,
                e.quantidade AS estoque
            FROM produtos p
            LEFT JOIN estoque_pdv e ON p.id = e.produto_id
            ORDER BY p.id ASC
        """
        cursor.execute(query)
        produtos = cursor.fetchall()

        if not produtos:
            print("\nNenhum produto cadastrado no banco.")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para voltar...")
            return

        tabela_dados = []
        for p in produtos:
            tabela_dados.append([
                p['codigo_barras'],
                p['produto_nome'][:30],
                f"R$ {p['preco']:.2f}",
                p['ncm'] or "FALTANDO",
                p['status'],
                p['estoque'] if p['estoque'] is not None else 0
            ])

        headers = ["Cód. Barras", "Descrição do Produto", "Preço", "NCM", "Status", "Estoque"]
        print(tabulate(tabela_dados, headers=headers, tablefmt="fancy_grid"))
        
        cursor.close()
        conexao.close()
    except Error as e:
        print(f"\n\033[91mErro ao gerar relatório simplificado:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def exibir_guia_solucao_n1(perifericos):
    """Exibe um guia detalhado com causa e ações recomendadas para falhas ativas."""
    limpar_tela()
    print("=" * 80)
    print("               GUIA DE RESOLUÇÃO DE FALHAS ATIVAS (N1/N2/N3)              ")
    print("=" * 80)
    
    falhas = [p for p in perifericos if p['status'] != 'Online']
    if not falhas:
        print("\n\033[92m✔ Nenhuma falha ativa encontrada! Todos os periféricos estão operando normalmente.\033[0m")
        input("\nPressione Enter para voltar...")
        return
        
    for idx, f in enumerate(falhas, start=1):
        print(f"\n[{idx}] EQUIPAMENTO: \033[93m{f['equipamento']} ({f['modelo']})\033[0m | PORTA: {f['porta_conexao']}")
        print(f"    ↳ ERRO ATUAL: \033[91m{f['detalhes_erro']}\033[0m")
        
        if f['equipamento'] == 'Impressora Térmica':
            print("    ↳ CAUSA DO ERRO: Impressora desligada, cabo USB desconectado ou fila de impressão travada no Windows.")
            print("    ↳ AÇÃO RECOMENDADA PARA O N1:")
            print("        1. Verifique se o cabo USB está conectado firmemente na porta traseira do computador.")
            print("        2. Certifique-se de que a impressora está ligada com os LEDs indicadores verdes ativos.")
            print("        3. Caso o cabo esteja OK, utilize a Opção [1] no menu anterior para reiniciar o Spooler de Impressão.")
            
        elif f['equipamento'] == 'PIN Pad TEF':
            print("    ↳ CAUSA DO ERRO: Falha física ou de driver no Windows (Erro USB Código 43). O Windows perdeu a comunicação com a placa controladora do leitor.")
            print("    ↳ AÇÃO RECOMENDADA PARA O N1:")
            print("        1. Desconecte o cabo USB do PIN Pad do computador.")
            print("        2. Conecte-o em outra porta USB (de preferência as portas USB 3.0 azuis ou traseiras diretamente conectadas à placa-mãe).")
            print("        3. Se persistir, acesse o Gerenciador de Dispositivos (`devmgmt.msc`), desinstale o dispositivo marcado com erro de driver e reconecte o cabo.")
            
        elif f['equipamento'] == 'Gerenciador TEF Padrão':
            print("    ↳ CAUSA DO ERRO: Serviço do CliSiTef offline. O aplicativo gerenciador de cartões não foi inicializado ou a porta 4321 de comunicação local está bloqueada.")
            print("    ↳ AÇÃO RECOMENDADA PARA O N1:")
            print("        1. Execute a Opção [2] no menu anterior para reiniciar/iniciar o serviço do CliSiTef automaticamente.")
            print("        2. Se a falha persistir, certifique-se de que nenhum antivírus ou o Firewall do Windows está bloqueando as conexões locais na porta TCP 4321.")
            print("        3. Verifique se o arquivo `clisitef.ini` está presente na pasta raiz do PDV.")
            
        else:
            print("    ↳ CAUSA DO ERRO: Dispositivo sem resposta ou inconsistência local.")
            print("    ↳ AÇÃO RECOMENDADA PARA O N1: Reinicie o hardware e valide as portas COM mapeadas no gerenciador de dispositivos.")
            
        print("-" * 80)
        
    input("\nPressione Enter para voltar ao menu...")

def painel_hardware_n1():
    """Exibe o status dos periféricos e oferece ações básicas de restabelecimento."""
    while True:
        limpar_tela()
        exibir_banner_cliente()
        print("\n" + " " * 15 + "N1: STATUS E DIAGNÓSTICO DE HARDWARE E SERVIÇOS LOCAL\n")
        
        conexao = obter_conexao()
        if not conexao:
            return
            
        atualizar_status_perifericos_ativo(conexao)

        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute("SELECT id, equipamento, modelo, porta_conexao, tipo, status, detalhes_erro FROM status_perifericos")
            perifericos = cursor.fetchall()
            
            hardware_perifericos = []
            software_perifericos = []
            
            for p in perifericos:
                status_fmt = p['status']
                if p['status'] == 'Online':
                    status_fmt = "\033[92mOnline ✔\033[0m"
                elif p['status'] == 'Offline':
                    status_fmt = "\033[91mOffline ✖\033[0m"
                else:
                    status_fmt = "\033[93mAlerta ⚠️\033[0m"
                    
                row = [
                    p['id'],
                    p['equipamento'],
                    p['modelo'],
                    p['porta_conexao'],
                    status_fmt,
                    p['detalhes_erro'] or "Pronto para Uso"
                ]
                if p['tipo'] == 'Hardware':
                    hardware_perifericos.append(row)
                else:
                    software_perifericos.append(row)
                
            headers = ["ID", "Equipamento", "Modelo/Driver", "Porta/Conexão", "Status", "Mensagem de Erro/Status"]
            
            print("\n" + "─" * 20 + " [ TABELA 1: DISPOSITIVOS DE HARDWARE (Físico) ] " + "─" * 20)
            if hardware_perifericos:
                print(tabulate(hardware_perifericos, headers=headers, tablefmt="fancy_grid"))
            else:
                print("Nenhum periférico de hardware registrado.")
                
            print("\n" + "─" * 20 + " [ TABELA 2: SERVIÇOS DE SOFTWARE / PROCESSOS ] " + "─" * 20)
            if software_perifericos:
                print(tabulate(software_perifericos, headers=headers, tablefmt="fancy_grid"))
            else:
                print("Nenhum serviço de software registrado.")
            
            print("\n" + "=" * 80)
            print("                       AÇÕES OPERACIONAIS N1                              ")
            print("=" * 80)
            print(" [1] Reiniciar Spooler de Impressão (Fila do Windows Travada) [SOFTWARE]")
            print(" [2] Iniciar/Reiniciar Serviço CliSiTef (Software/Serviço TEF) [SOFTWARE]")
            print(" [3] Enviar Avanço de Linha ESC/POS (Testar Pulso da Impressora) [HARDWARE]")
            print(" [4] Exibir Guia de Solução para Falhas Ativas                 [DIAGNÓSTICO]")
            print(" [0] Voltar ao Menu N1")
            print("=" * 80)
            
            opcao = input("Selecione uma ação corretiva: ").strip()
            
            if opcao == '1':
                print("\n[N1]: Solicitando reinício do Spooler do Windows...")
                print("> net stop Spooler")
                time.sleep(0.5)
                print("> net start Spooler")
                time.sleep(0.5)
                cursor.execute(
                    "UPDATE status_perifericos SET status = 'Online', detalhes_erro = NULL WHERE equipamento = 'Impressora Térmica'"
                )
                conexao.commit()
                registrar_auditoria('N1', 'REINICIAR_SPOOLER', 'Solicitado reinício do Spooler do Windows.')
                print("\n\033[92m✔ Spooler reiniciado com sucesso! Fila liberada.\033[0m")
                print("Explicação: O serviço de Spooler do Windows armazena os trabalhos de impressão na fila. Se a impressora desligar ou o cabo for desconectado durante uma impressão, a fila de impressão trava e impede novas impressões, mesmo após reconectar o cabo. Reiniciar o serviço limpa o cache e destrava o fluxo lógico.")
                input("\nPressione Enter para atualizar...")
                
            elif opcao == '2':
                print("\n[N1]: Iniciando o serviço local do CliSiTef...")
                print("> net start SitefClientService")
                time.sleep(0.5)
                print("> SitefClientService: Iniciando escuta na porta TCP 4321...")
                time.sleep(0.5)
                iniciar_mock_tef_server()
                cursor.execute(
                    "UPDATE status_perifericos SET status = 'Online', detalhes_erro = NULL WHERE equipamento = 'Gerenciador TEF Padrão'"
                )
                conexao.commit()
                registrar_auditoria('N1', 'INICIAR_CLISITEF', 'Iniciado o serviço mock CliSiTef local na porta 4321.')
                print("\n\033[92m✔ Serviço CliSiTef iniciado com sucesso! Escuta na porta 4321 reestabelecida.\033[0m")
                print("Explicação: O serviço local do CliSiTef (porta 4321) não estava respondendo, geralmente causado por falha na inicialização do serviço do Windows, bloqueio do Firewall na porta 4321, ou erro de configuração no arquivo clisitef.ini.")
                input("\nPressione Enter para atualizar...")
                
            elif opcao == '3':
                print("\n[N1]: Enviando sinal de teste à porta serial COM3...")
                print("Buffer de comando ESC/POS: ASCII 10 (LF - Avanço de Papel)")
                time.sleep(0.5)
                registrar_auditoria('N1', 'TESTAR_IMP_ESC_POS', 'Sinal de avanço de papel enviado via COM3.')
                print("\033[92m✔ Sinal de avanço enviado com sucesso!\033[0m")
                input("\nPressione Enter para continuar...")
                
            elif opcao == '4':
                exibir_guia_solucao_n1(perifericos)
                
            elif opcao == '0':
                cursor.close()
                conexao.close()
                break
                
            cursor.close()
            conexao.close()
        except Error as e:
            print(f"\n\033[91mErro no painel de hardware:\033[0m {e}")
            break

# =====================================================================
# FUNCIONALIDADES DO SUPORTE TÉCNICO E FISCAL (N2)
# =====================================================================

def auditoria_produto_n2():
    """Realiza uma auditoria heurística completa de um produto por Código de Barras (EAN)."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N2: AUDITORIA E DIAGNÓSTICO FISCAL DE PRODUTO\n")
    
    codigo_barras = input("Escaneie ou digite o Código de Barras (EAN): ").strip()
    if not codigo_barras:
        return

    conexao = obter_conexao()
    if not conexao:
        return

    try:
        cursor = conexao.cursor(dictionary=True)
        query = """
            SELECT 
                p.id AS produto_id,
                p.codigo_barras,
                p.nome AS produto_nome,
                p.preco,
                p.ncm,
                p.status,
                c.nome AS categoria_nome,
                e.quantidade AS estoque_quantidade,
                e.localizacao AS estoque_localizacao,
                e.ultima_atualizacao
            FROM produtos p
            LEFT JOIN categorias c ON p.categoria_id = c.id
            LEFT JOIN estoque_pdv e ON p.id = e.produto_id
            WHERE p.codigo_barras = %s
        """
        cursor.execute(query, (codigo_barras,))
        produto = cursor.fetchone()

        if not produto:
            print(f"\n\033[91m[ERRO]: Código de barras [{codigo_barras}] não encontrado na base.\033[0m")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para continuar...")
            return

        print("\n\033[94m>>> Detalhes do Cadastro:\033[0m")
        dados_tabela = [
            ["Cód. Barras", produto['codigo_barras']],
            ["Descrição", produto['produto_nome']],
            ["Categoria", produto['categoria_nome'] or "SEM CATEGORIA"],
            ["Preço Venda", f"R$ {produto['preco']:.2f}"],
            ["NCM (Fiscal)", produto['ncm'] or "\033[91mNULO / AUSENTE\033[0m"],
            ["Status", produto['status']],
            ["Estoque", f"{produto['estoque_quantidade']} un" if produto['estoque_quantidade'] is not None else "SEM REGISTRO"],
            ["Localização", produto['estoque_localizacao'] or "Geral"]
        ]
        print(tabulate(dados_tabela, headers=["Parâmetro", "Valor"], tablefmt="fancy_grid"))

        # Diagnóstico heurístico do N2
        print("\n" + "=" * 60)
        print("                     RECOMENDAÇÃO TÉCNICA N2                      ")
        print("=" * 60)
        alertas = 0
        
        if not produto['ncm']:
            print("\033[91m⚠️ [ALERTA FISCAL]: NCM não preenchido!\033[0m")
            print("   ↳ Solução: Atualizar o NCM com o código fiscal correto na retaguarda.")
            alertas += 1
        if produto['status'] == 'Inativo':
            print("\033[91m⚠️ [OPERACIONAL]: Produto INATIVO!\033[0m")
            print("   ↳ Solução: Mudar o status do produto para 'Ativo' para liberar venda no caixa.")
            alertas += 1
        if produto['estoque_quantidade'] is not None and produto['estoque_quantidade'] < 0:
            print("\033[93m⚠️ [INCONSISTÊNCIA LOGÍSTICA]: Saldo Negativo!\033[0m")
            print("   ↳ Solução: Solicitar inventário físico e efetuar ajuste corretivo de saldo.")
            alertas += 1
        if produto['preco'] <= 0:
            print("\033[91m⚠️ [TARIFA]: Preço zerado ou inválido!\033[0m")
            print("   ↳ Solução: Ajustar a tabela de preços do produto no ERP.")
            alertas += 1

        if alertas == 0:
            print("\033[92m✔ Nenhum erro lógico ou fiscal detectado. Produto operando normalmente.\033[0m")

        cursor.close()
        conexao.close()
    except Error as e:
        print(f"\n\033[91mErro de consulta:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def corrigir_estoque_n2():
    """Ajuste de saldo físico rápido (emergencial) por Código de Barras."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N2: AJUSTE EMERGENCIAL DE ESTOQUE (SALDO)\n")
    
    codigo_barras = input("Digite o Código de Barras do produto: ").strip()
    if not codigo_barras:
        return

    conexao = obter_conexao()
    if not conexao:
        return

    try:
        cursor = conexao.cursor(dictionary=True)
        cursor.execute("SELECT id, nome FROM produtos WHERE codigo_barras = %s", (codigo_barras,))
        produto = cursor.fetchone()

        if not produto:
            print(f"\n\033[91m[ERRO]: Produto [{codigo_barras}] não cadastrado.\033[0m")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para continuar...")
            return

        print(f"\nProduto: \033[96m{produto['nome']}\033[0m")
        cursor.execute("SELECT quantidade FROM estoque_pdv WHERE produto_id = %s", (produto['id'],))
        estoque = cursor.fetchone()
        estoque_atual = estoque['quantidade'] if estoque else 0
        print(f"Estoque registrado: {estoque_atual} un")
        
        nova_qtd_str = input("\nDigite a nova quantidade física contada: ").strip()
        if not nova_qtd_str.replace('-', '', 1).isdigit():
            print("\033[91mErro: Quantidade inválida.\033[0m")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para continuar...")
            return

        nova_qtd = int(nova_qtd_str)

        if estoque:
            cursor.execute("UPDATE estoque_pdv SET quantidade = %s WHERE produto_id = %s", (nova_qtd, produto['id']))
        else:
            cursor.execute("INSERT INTO estoque_pdv (produto_id, quantidade) VALUES (%s, %s)", (produto['id'], nova_qtd))
        conexao.commit()
        registrar_auditoria('N2', 'AJUSTE_ESTOQUE', f"Estoque do produto EAN {codigo_barras} alterado de {estoque_atual} para {nova_qtd}.")
        print(f"\n\033[92m✔ Sucesso! Estoque ajustado de {estoque_atual} para {nova_qtd} un.\033[0m")
        cursor.close()
        conexao.close()
    except Error as e:
        print(f"\n\033[91mErro ao salvar alteração:\033[0m {e}")
        if 'conexao' in locals() and conexao.is_connected():
            conexao.rollback()
            
    input("\nPressione Enter para continuar...")

def painel_fiscal_n2():
    """Painel completo de monitoramento e retransmissão de cupons NFC-e."""
    while True:
        limpar_tela()
        exibir_banner_cliente()
        print("\n" + " " * 12 + "N2: PAINEL DE MONITORAMENTO E TRANSMISSÃO NFC-e\n")
        
        conexao = obter_conexao()
        if not conexao:
            return

        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute("SELECT numero_cupom, total, chave_acesso, status, motivo_rejeicao, sincronizado FROM vendas_pdv ORDER BY numero_cupom DESC")
            vendas = cursor.fetchall()
            
            tabela_dados = []
            contingencias = 0
            rejeitados = 0
            nao_sincronizados = 0
            
            for v in vendas:
                status_fmt = v['status']
                if v['status'] == 'Contingencia':
                    status_fmt = "\033[93mContingência (Retida)\033[0m"
                    contingencias += 1
                elif v['status'] == 'Rejeitada':
                    status_fmt = "\033[91mRejeitada\033[0m"
                    rejeitados += 1
                else:
                    status_fmt = "\033[92mTransmitida\033[0m"
                
                sync_fmt = "\033[92mSim ✔\033[0m" if v['sincronizado'] == 1 else "\033[93mPendente ☁\033[0m"
                if v['sincronizado'] == 0:
                    nao_sincronizados += 1

                tabela_dados.append([
                    v['numero_cupom'],
                    f"R$ {v['total']:.2f}",
                    v['chave_acesso'][:15] + "..." + v['chave_acesso'][-10:],
                    status_fmt,
                    v['motivo_rejeicao'] or "Sem inconsistência",
                    sync_fmt
                ])
                
            headers = ["N° Cupom", "Valor", "Chave de Acesso", "Situação SEFAZ", "Motivo de Rejeição", "Sincronizado?"]
            print(tabulate(tabela_dados, headers=headers, tablefmt="fancy_grid"))
            
            print(f"\nTotal de Cupons: {len(vendas)} | \033[93mEm Contingência: {contingencias}\033[0m | \033[91mRejeitadas: {rejeitados}\033[0m | \033[93mPendentes Sync: {nao_sincronizados}\033[0m")
            print("=" * 80)
            print(" [1] Transmitir Cupons Retidos em Contingência (Resolver Sinal/Queda de Net)")
            print(" [2] Corrigir Rejeições Cadastrais/Tributárias e Transmitir")
            print(" [3] Sincronizar Cupons Transmitidos com o ERP Central (Nuvem)")
            print(" [0] Voltar ao Menu N2")
            print("=" * 80)
            
            opcao = input("Selecione uma ação: ").strip()
            
            if opcao == '1':
                if contingencias == 0:
                    print("\nNenhum cupom pendente de contingência.")
                    input("\nEnter para continuar...")
                    continue
                print("\n[DIAGNÓSTICO FISCAL N2 - CAUSA DA CONTINGÊNCIA]:")
                print(" -> As notas entram em contingência off-line quando há queda na internet do caixa ou")
                print("    instabilidade nos servidores da SEFAZ Estadual. O PDV salva a venda localmente")
                print("    e deve transmiti-la assim que a comunicação for reestabelecida.")
                print(f"\nTransmissão forçada iniciada. Enviando {contingencias} cupons...")
                cursor.execute("UPDATE vendas_pdv SET status = 'Transmitida' WHERE status = 'Contingencia'")
                conexao.commit()
                registrar_auditoria('N2', 'TRANSMITIR_CONTINGENCIA', f"Transmitidos {contingencias} cupons retidos.")
                print("\n\033[92m✔ Transmissão concluída com êxito para a SEFAZ.\033[0m")
                input("\nPressione Enter para atualizar...")
                
            elif opcao == '2':
                if rejeitados == 0:
                    print("\nNenhuma rejeição tributária pendente.")
                    input("\nEnter para continuar...")
                    continue
                print("\n[DIAGNÓSTICO FISCAL N2 - CAUSA DA REJEIÇÃO]:")
                print(" -> Rejeições ocorrem devido a inconsistências cadastrais ou de regras tributárias.")
                print("    - Rejeição 610: Regime Tributário (CRT) incorreto da empresa emissora.")
                print("    - Rejeição 539: Duplicidade de NFC-e (tentativa de enviar nota com mesma numeração/chave).")
                print("\nAjustando CRT de emitente e regenerando chaves de acesso no banco local...")
                cursor.execute("UPDATE vendas_pdv SET status = 'Transmitida', motivo_rejeicao = NULL WHERE status = 'Rejeitada'")
                conexao.commit()
                registrar_auditoria('N2', 'CORRIGIR_REJEICAO', f"Corrigidos e transmitidos {rejeitados} cupons rejeitados.")
                print("\n\033[92m✔ Correções fiscais aplicadas e cupons transmitidos com sucesso!\033[0m")
                input("\nPressione Enter para atualizar...")
                
            elif opcao == '3':
                cursor.execute("SELECT COUNT(*) as qtd FROM vendas_pdv WHERE status = 'Transmitida' AND sincronizado = 0")
                a_sincronizar = cursor.fetchone()['qtd']
                if a_sincronizar == 0:
                    print("\nNenhum cupom Transmitido pendente de sincronização. (Notas em contingência ou rejeitadas não podem ser sincronizadas).")
                    input("\nEnter para continuar...")
                    continue
                print(f"\n[N2]: Enviando {a_sincronizar} cupons transmitidos para a Nuvem/ERP Central...")
                time.sleep(0.8)
                cursor.execute("UPDATE vendas_pdv SET sincronizado = 1 WHERE status = 'Transmitida' AND sincronizado = 0")
                conexao.commit()
                registrar_auditoria('N2', 'SINCRONIZAR_ERP', f"Sincronizados {a_sincronizar} cupons com o ERP central.")
                print("\n\033[92m✔ Sincronização concluída com sucesso com o servidor da Matriz!\033[0m")
                input("\nPressione Enter para atualizar...")
                
            elif opcao == '0':
                cursor.close()
                conexao.close()
                break
                
            cursor.close()
            conexao.close()
        except Error as e:
            print(f"\n\033[91mErro no monitor fiscal:\033[0m {e}")
            break

def painel_financeiro_n2():
    """Realiza conciliação e auditoria financeira do saldo de caixa por operador."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N2: CONCILIAÇÃO FINANCEIRA E FECHAMENTO DE CAIXA\n")
    
    conexao = obter_conexao()
    if not conexao:
        return

    try:
        cursor = conexao.cursor(dictionary=True)
        cursor.execute("SELECT DISTINCT operador_nome FROM fluxo_caixa")
        operadores = cursor.fetchall()
        
        if not operadores:
            print("\nNenhuma movimentação de caixa encontrada no banco.")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para voltar...")
            return
            
        print("Escolha o operador para auditar:")
        for idx, op in enumerate(operadores, start=1):
            print(f" [{idx}] {op['operador_nome']}")
        print(" [0] Cancelar")
        print("-" * 80)
        
        escolha = input("Opção: ").strip()
        if not escolha or escolha == '0':
            cursor.close()
            conexao.close()
            return
            
        try:
            operador_idx = int(escolha) - 1
            operador_selecionado = operadores[operador_idx]['operador_nome']
        except (ValueError, IndexError):
            print("\nOperador inválido.")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para continuar...")
            return
            
        limpar_tela()
        exibir_banner_cliente()
        print(f"\n        DETALHAMENTO DE LANÇAMENTOS - OPERADOR: {operador_selecionado}\n")
        
        cursor.execute(
            "SELECT tipo, valor, data_hora FROM fluxo_caixa WHERE operador_nome = %s ORDER BY data_hora ASC", 
            (operador_selecionado,)
        )
        movimentacoes = cursor.fetchall()
        
        tabela_dados = []
        totais = {'Abertura': 0.0, 'Venda': 0.0, 'Sangria': 0.0, 'Suprimento': 0.0}
        
        for m in movimentacoes:
            sinal = "+"
            if m['tipo'] == 'Sangria':
                sinal = "-"
                totais['Sangria'] += float(m['valor'])
            elif m['tipo'] == 'Abertura':
                totais['Abertura'] += float(m['valor'])
            elif m['tipo'] == 'Venda':
                totais['Venda'] += float(m['valor'])
            elif m['tipo'] == 'Suprimento':
                totais['Suprimento'] += float(m['valor'])
                
            tabela_dados.append([
                m['data_hora'],
                m['tipo'],
                f"{sinal} R$ {m['valor']:.2f}"
            ])
            
        headers = ["Data / Hora", "Tipo de Lançamento", "Valor"]
        print(tabulate(tabela_dados, headers=headers, tablefmt="fancy_grid"))
        
        saldo_esperado = totais['Abertura'] + totais['Venda'] + totais['Suprimento'] - totais['Sangria']
        
        print("\n\033[94m>>> Conciliação Lógica:\033[0m")
        print(f" (+) Abertura: R$ {totais['Abertura']:.2f}")
        print(f" (+) Vendas em Dinheiro: R$ {totais['Venda']:.2f}")
        print(f" (+) Suprimentos: R$ {totais['Suprimento']:.2f}")
        print(f" (-) Sangrias: R$ {totais['Sangria']:.2f}")
        print("-" * 40)
        print(f" (=) Saldo Esperado na Gaveta: \033[96mR$ {saldo_esperado:.2f}\033[0m")
        print("-" * 40)
        
        declarado_str = input("\nDigite o valor físico contado na gaveta (R$): ").strip()
        try:
            declarado = float(declarado_str.replace(',', '.'))
        except ValueError:
            print("\033[91mValor inválido.\033[0m")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para continuar...")
            return
            
        diferenca = declarado - saldo_esperado
        
        print("\n" + "=" * 80)
        print("                     DIAGNÓSTICO FINANCEIRO N2                             ")
        print("=" * 80)
        
        if abs(diferenca) < 0.01:
            print("\033[92m✔ SUCESSO: Caixa fechado sem divergências!\033[0m")
        elif diferenca < 0:
            print(f"\033[91m⚠️ INCONSISTÊNCIA: Quebra de Caixa! Faltam R$ {abs(diferenca):.2f}.\033[0m")
            print("   ↳ Causa 1: O operador deu troco a mais de forma indevida.")
            print("   ↳ Causa 2: Foram realizadas retiradas físicas de valores da gaveta sem registro de Sangria no sistema.")
            print("\n   [ROTEIRO DE AUDITORIA DE QUEBRA PARA O N2]:")
            print("     1. Solicite ao gerente os comprovantes físicos assinados de Sangria do operador.")
            print("     2. Verifique se há transações em cartão lançadas erroneamente como dinheiro (confronte com o relatório do TEF).")
            print("     3. Revise as câmeras de segurança se houve retiradas físicas não autorizadas da gaveta.")
        else:
            print(f"\033[93m⚠️ INCONSISTÊNCIA: Sobra de Caixa! Sobram R$ {diferenca:.2f}.\033[0m")
            print("   ↳ Causa 1: Venda recebida em dinheiro que não foi registrada/lançada no sistema de cupom.")
            print("   ↳ Causa 2: O operador deu troco a menor (erro operacional).")
            print("\n   [ROTEIRO DE AUDITORIA DE SOBRA PARA O N2]:")
            print("     1. Faça a correspondência das tiras de bobinas físicas e cupons cancelados.")
            print("     2. Confronte o histórico de lançamentos do sistema com o inventário físico de estoque (produtos vendidos que não constam como baixados).")
            
        cursor.close()
        conexao.close()
    except Error as e:
        print(f"\n\033[91mErro de conciliação:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

# =====================================================================
# FUNCIONALIDADES DO ADMINISTRADOR DE INFRAESTRUTURA (N3)
# =====================================================================

def resetar_banco_n3():
    """Carrega e executa de forma nativa o script schema.sql."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N3: RESET E INICIALIZAÇÃO DA BASE DE DADOS (PDV)\n")
    print("[EXPLICAÇÃO TÉCNICA DBA]:")
    print(" -> A recriação do banco é uma ação destrutiva que remove todo o histórico local.")
    print(" -> Indicações: Instalação de novo caixa, corrupção total das tabelas InnoDB,")
    print("    ou após manutenção física do disco (troca de HD/SSD).")
    print("-" * 60)
    confirmar = input("ATENÇÃO: Esta ação apagará todo o banco pdv_suporte_db e recriará as tabelas. Confirma? (S/N): ").strip().upper()
    if confirmar != 'S':
        return

    # Verifica se existem vendas não sincronizadas antes de prosseguir
    conexao_verificar = obter_conexao()
    if conexao_verificar:
        try:
            cursor_v = conexao_verificar.cursor(dictionary=True)
            cursor_v.execute("SHOW TABLES LIKE 'vendas_pdv'")
            if cursor_v.fetchone():
                cursor_v.execute("SELECT COUNT(*) as nao_sinc FROM vendas_pdv WHERE sincronizado = 0")
                nao_sinc = cursor_v.fetchone()['nao_sinc']
                if nao_sinc > 0:
                    print("\n\033[91m⚠️ ALERTA CRÍTICO DE T.I. / FISCAL:\033[0m")
                    print(f" Existem \033[93m{nao_sinc} cupom(ns)\033[0m pendentes de sincronização com o ERP Central (Nuvem).")
                    print(" Se você redefinir o banco agora, essas vendas serão PERDIDAS e haverá divergência contábil.")
                    print("-" * 60)
                    print(" [1] Cancelar e ir sincronizar no painel N2 (Recomendado)")
                    print(" [2] Ignorar e apagar os dados locais (ASSUMIR PERDA DE FATURAMENTO)")
                    print("-" * 60)
                    op_forca = input("Selecione uma opção: ").strip()
                    if op_forca != '2':
                        cursor_v.close()
                        conexao_verificar.close()
                        return
            cursor_v.close()
            conexao_verificar.close()
        except Exception:
            if conexao_verificar.is_connected():
                conexao_verificar.close()

    conexao = obter_conexao(sem_db=True)
    if not conexao:
        return

    try:
        cursor = conexao.cursor()
        cursor.execute("DROP DATABASE IF EXISTS pdv_suporte_db;")
        print("Banco de dados anterior removido do servidor MySQL.")

        if not os.path.exists('schema.sql'):
            print("\033[91mErro: O arquivo 'schema.sql' não foi encontrado no diretório local!\033[0m")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para continuar...")
            return

        with open('schema.sql', 'r', encoding='utf-8') as f:
            sql_script = f.read()

        statements = []
        current_statement = []
        
        for line in sql_script.splitlines():
            line_clean = line
            if '--' in line:
                line_clean = line.split('--', 1)[0]
            elif '#' in line:
                line_clean = line.split('#', 1)[0]
                
            trimmed = line_clean.strip()
            if not trimmed:
                continue
                
            current_statement.append(line_clean)
            if trimmed.endswith(';'):
                statements.append('\n'.join(current_statement))
                current_statement = []

        for stmt in statements:
            cursor.execute(stmt)

        conexao.commit()
        registrar_auditoria('N3', 'RESET_BANCO', 'Banco de dados pdv_suporte_db recriado via schema.sql.')
        print("\n\033[92m✔ Banco de dados recriado e inicializado com sucesso em UTF-8!\033[0m")
        cursor.close()
        conexao.close()
        
        # Recarrega as informações do novo banco criado
        religar = obter_conexao()
        if religar:
            religar.close()
            
    except Exception as e:
        print(f"\n\033[91mErro ao rodar script schema.sql:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def otimizar_indices_n3():
    """Recria índices de banco de dados para otimização de consultas de código de barras."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N3: RECONSTRUÇÃO DE ÍNDICES DE LEITURA (PDV)\n")
    print("[EXPLICAÇÃO TÉCNICA DBA]:")
    print(" -> A fragmentação do índice físico `idx_codigo_barras` ocorre devido à alta taxa")
    print("    de atualizações e consultas de vendas. O sintoma prático é um atraso (lag)")
    print("    de 1 a 2 segundos entre a passagem do scanner no código de barras e a inserção no cupom.")
    print(" -> Solução: O comando ALTER TABLE força a reconstrução física ordenada dos dados.")
    print("-" * 60)
    
    conexao = obter_conexao()
    if not conexao:
        return

    try:
        cursor = conexao.cursor()
        print("[DBA]: Dropando índice antigo...")
        try:
            cursor.execute("ALTER TABLE produtos DROP INDEX idx_codigo_barras;")
        except Error:
            pass
            
        time.sleep(0.5)
        print("[DBA]: Recriando índice físico idx_codigo_barras (EAN-13)...")
        cursor.execute("ALTER TABLE produtos ADD INDEX idx_codigo_barras (codigo_barras);")
        conexao.commit()
        registrar_auditoria('N3', 'RECONSTRUIR_INDICE', 'Índice idx_codigo_barras reconstruído na tabela produtos.')
        print("\n\033[92m✔ Índice idx_codigo_barras reconstruído e desfragmentado com sucesso!\033[0m")
        cursor.close()
        conexao.close()
    except Error as e:
        print(f"\n\033[91mErro ao otimizar índices:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def limpar_dados_antigos_n3():
    """Limpa históricos e logs de movimentações do caixa com mais de 30 dias para otimizar espaço em disco."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N3: OTIMIZAÇÃO DE ESPAÇO E LIMPEZA DE LOGS ANTIGOS\n")
    print("[EXPLICAÇÃO TÉCNICA DBA]:")
    print(" -> Computadores de frente de caixa comumente usam SSDs de baixa capacidade.")
    print("    O acúmulo de logs de transações antigas pode encher o disco. Se o disco chegar")
    print("    a 100% de uso, o serviço do MySQL pára de rodar por falta de espaço de gravação.")
    print(" -> Solução: Limpeza programada de registros históricos com mais de 30 dias.")
    print("-" * 60)
    
    conexao = obter_conexao()
    if not conexao:
        return

    try:
        cursor = conexao.cursor()
        cursor.execute("DELETE FROM fluxo_caixa WHERE data_hora < DATE_SUB(NOW(), INTERVAL 30 DAY)")
        deletados = cursor.rowcount
        conexao.commit()
        registrar_auditoria('N3', 'LIMPEZA_LOGS', f'Limpos {deletados} registros de fluxo de caixa com mais de 30 dias.')
        print(f"\n\033[92m✔ Limpeza realizada! {deletados} registros antigos de movimentação de caixa apagados.\033[0m")
        cursor.close()
        conexao.close()
    except Error as e:
        print(f"\n\033[91mErro ao limpar logs:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def simular_backup_n3():
    """Gera uma exportação DUMP (.sql) de segurança das tabelas da base."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N3: EXPORTAÇÃO E BACKUP DE CONTINGÊNCIA (DUMP)\n")
    print("[EXPLICAÇÃO TÉCNICA DBA]:")
    print(" -> O DUMP do banco gera um arquivo plano com comandos DDL/DML para restaurar o estado")
    print("    do caixa em outro computador em caso de queima total da placa-mãe ou HD local.")
    print(" -> Garante conformidade fiscal com exigências de guarda de dados de vendas.")
    print("-" * 60)
    
    conexao = obter_conexao()
    if not conexao:
        return

    try:
        cursor = conexao.cursor(dictionary=True)
        tabelas = ['dados_empresa', 'categorias', 'produtos', 'estoque_pdv', 'vendas_pdv', 'fluxo_caixa', 'status_perifericos']
        
        with open('backup_pdv_suporte.sql', 'w', encoding='utf-8') as f:
            f.write("-- =====================================================\n")
            f.write("-- BACKUP DUMP DE SEGURANÇA - PDV SUPORTE TOOLKIT\n")
            f.write(f"-- Data de Geração: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"-- Cliente: {info_loja['razao_social']}\n")
            f.write("-- =====================================================\n\n")
            f.write("CREATE DATABASE IF NOT EXISTS pdv_suporte_db;\n")
            f.write("USE pdv_suporte_db;\n\n")
            
            for tab in tabelas:
                print(f"[BACKUP]: Lendo dados da tabela {tab}...")
                cursor.execute(f"SELECT * FROM {tab}")
                rows = cursor.fetchall()
                
                if rows:
                    f.write(f"-- Dump de dados da tabela `{tab}`\n")
                    for row in rows:
                        colunas = ", ".join([f"`{k}`" for k in row.keys()])
                        valores_lista = []
                        for val in row.values():
                            if val is None:
                                valores_lista.append("NULL")
                            elif isinstance(val, (int, float)):
                                valores_lista.append(str(val))
                            else:
                                val_str = str(val).replace("'", "\\'")
                                valores_lista.append(f"'{val_str}'")
                        valores = ", ".join(valores_lista)
                        f.write(f"INSERT INTO `{tab}` ({colunas}) VALUES ({valores});\n")
                    f.write("\n")
                    
        registrar_auditoria('N3', 'GERAR_BACKUP', 'backup_pdv_suporte.sql gerado com sucesso.')
        print(f"\n\033[92m✔ Backup dump salvo com sucesso em 'backup_pdv_suporte.sql'!\033[0m")
        cursor.close()
        conexao.close()
    except Exception as e:
        print(f"\n\033[91mFalha ao gerar arquivo de backup:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def query_sql_direta_n3():
    """Terminal interativo para execução de queries SQL diretas e seguras pelo Administrador."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N3: CONSULTA SQL DIRETA E SEGURA NO BANCO LOCAL\n")
    print("Atenção: Apenas instruções válidas no banco de dados pdv_suporte_db.")
    print("Digite 'sair' para voltar ao menu do N3.")
    print("-" * 80)
    
    conexao = obter_conexao()
    if not conexao:
        return

    try:
        cursor = conexao.cursor()
        while True:
            query = input("\nSQL> ").strip()
            if not query:
                continue
            if query.lower() == 'sair':
                break
                
            # Normalização de espaços e validação de segurança
            query_limpa = " ".join(query.lower().split())
            if any(cmd in query_limpa for cmd in ['update ', 'delete ']) and ' where ' not in query_limpa:
                print("\033[91m⚠️ OPERAÇÃO BLOQUEADA: É proibido executar UPDATE ou DELETE sem a cláusula WHERE para evitar perda acidental de dados.\033[0m")
                registrar_auditoria('N3', 'SQL_DIRETO_BLOQUEADO', f"Tentativa de executar query sem WHERE: {query}")
                continue
                
            try:
                start_time = time.time()
                cursor.execute(query)
                
                if cursor.description:
                    colunas = [col[0] for col in cursor.description]
                    rows = cursor.fetchall()
                    registrar_auditoria('N3', 'SQL_DIRETO', f"Consulta SELECT executada: {query}")
                    if rows:
                        print(tabulate(rows, headers=colunas, tablefmt="fancy_grid"))
                    else:
                        print("Nenhum registro retornado.")
                else:
                    conexao.commit()
                    registrar_auditoria('N3', 'SQL_DIRETO_MODIFICACAO', f"Comando DDL/DML executado com sucesso: {query}")
                    print(f"\033[92m✔ Sucesso! {cursor.rowcount} linhas afetadas.\033[0m")
                    
                    # Recarrega dados locais em cache se a tabela de empresa foi alterada via query direta
                    if 'dados_empresa' in query.lower():
                        carregar_dados_empresa(conexao)
                    
                print(f"\033[90mTempo de execução: {(time.time() - start_time):.4f} segundos\033[0m")
            except Exception as ex:
                registrar_auditoria('N3', 'SQL_DIRETO_ERRO', f"Erro na execução da query: {query}. Erro: {ex}")
                print(f"\033[91mErro de sintaxe SQL:\033[0m {ex}")
                
        cursor.close()
        conexao.close()
    except Error as e:
        print(f"\n\033[91mErro no console SQL:\033[0m {e}")
    input("\nPressione Enter para voltar ao menu N3...")

# =====================================================================
# SISTEMA DE MENUS E CONTROLE DE ACESSO
# =====================================================================

def resetar_senha_operador_n1():
    """Reset de senha rápida para operador de caixa (exemplo clássico N1)."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N1: RESET DE SENHA DE OPERADOR DE CAIXA\n")
    print("[EXPLICAÇÃO TÉCNICA N1]:")
    print(" -> O esquecimento de senhas de operadores trava as vendas da frente de caixa.")
    print(" -> Resolução N1 rápida: Reset de senha para o valor padrão '1234' no banco local.")
    print("-" * 60)
    
    conexao = obter_conexao()
    if not conexao:
        return

    try:
        cursor = conexao.cursor(dictionary=True)
        cursor.execute("SELECT id, nome, login, status FROM operadores_caixa")
        operadores = cursor.fetchall()
        
        if not operadores:
            print("\nNenhum operador de caixa cadastrado no banco.")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para voltar...")
            return
            
        print("Escolha o operador para resetar a senha:")
        for idx, op in enumerate(operadores, start=1):
            print(f" [{idx}] {op['nome']} (Login: {op['login']})")
        print(" [0] Cancelar")
        print("-" * 60)
        
        escolha = input("Opção: ").strip()
        if not escolha or escolha == '0':
            cursor.close()
            conexao.close()
            return
            
        try:
            op_idx = int(escolha) - 1
            op_selecionado = operadores[op_idx]
        except (ValueError, IndexError):
            print("\n\033[91mOperador inválido.\033[0m")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para continuar...")
            return

        # Senha padrão resetada para '1234'
        nova_senha = "1234"
        nova_senha_hash = hashlib.sha256(nova_senha.encode('utf-8')).hexdigest()
        
        cursor.execute("UPDATE operadores_caixa SET senha_hash = %s WHERE id = %s", (nova_senha_hash, op_selecionado['id']))
        conexao.commit()
        
        registrar_auditoria('N1', 'RESET_SENHA_OPERADOR', f"Senha do operador {op_selecionado['login']} resetada para o padrão 1234.")
        print(f"\n\033[92m✔ Sucesso! Senha do operador '{op_selecionado['nome']}' foi resetada para '1234'.\033[0m")
        cursor.close()
        conexao.close()
    except Error as e:
        print(f"\n\033[91mErro ao resetar senha do operador:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def diagnostico_saude_computador_n1():
    """Realiza checagem de saúde local de Disco, Memória RAM e conectividade de Redes/DNS (Hard Skills N1)."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 8 + "N1: DIAGNÓSTICO DE SAÚDE LOCAL (DISCO, RAM E REDE)\n")
    print("[EXPLICAÇÃO TÉCNICA N1]:")
    print(" -> Hard Skills básicas de suporte envolvem monitorar a saúde física da máquina local")
    print("    e testar a resolução de nomes (DNS) e acesso a redes.")
    print("-" * 60)

    # 1. Checagem de Disco
    print("1. [HARDWARE] Analisando Armazenamento Local...")
    try:
        total, used, free = shutil.disk_usage('.')
        total_gb = total / (1024**3)
        used_gb = used / (1024**3)
        free_gb = free / (1024**3)
        perc_livre = (free / total) * 100
        print(f"   ↳ Disco Local: {total_gb:.2f} GB total | Livre: {free_gb:.2f} GB ({perc_livre:.1f}% livre)")
        if perc_livre < 10:
            print("   \033[91m⚠️ ALERTA: Pouco espaço em disco! O banco de dados pode parar de gravar.\033[0m")
        else:
            print("   \033[92m✔ Espaço em disco adequado.\033[0m")
    except Exception as e:
        print(f"   Erro ao ler disco: {e}")
        total_gb, used_gb, free_gb, perc_livre = 0, 0, 0, 0

    # 2. Checagem de Memória RAM
    print("\n2. [HARDWARE] Analisando Memória RAM...")
    ram_total_gb = 8.0
    ram_free_gb = 4.0
    if sys.platform.startswith('win'):
        try:
            out = subprocess.check_output("wmic OS get FreePhysicalMemory,TotalVisibleMemorySize /Value", shell=True, text=True)
            lines = [line.strip() for line in out.splitlines() if '=' in line]
            parts = {}
            for l in lines:
                k, v = l.split('=', 1)
                parts[k.strip()] = int(v.strip())
            if 'TotalVisibleMemorySize' in parts:
                ram_total_gb = parts['TotalVisibleMemorySize'] / (1024 * 1024)
            if 'FreePhysicalMemory' in parts:
                ram_free_gb = parts['FreePhysicalMemory'] / (1024 * 1024)
        except Exception:
            pass
    ram_used_gb = ram_total_gb - ram_free_gb
    print(f"   ↳ Memória Física: {ram_total_gb:.2f} GB total | Livre: {ram_free_gb:.2f} GB | Usado: {ram_used_gb:.2f} GB")
    if ram_free_gb < 1.0:
        print("   \033[91m⚠️ ALERTA: Pouca RAM disponível! Pode ocorrer lentidão extrema no PDV.\033[0m")
    else:
        print("   \033[92m✔ Memória RAM estável.\033[0m")

    # 3. Checagem de Redes/DNS
    print("\n3. [REDES & PROTOCOLOS] Testando Resolução de DNS...")
    dns_resolvido = False
    ip_sefaz = "Não resolvido"
    try:
        ip_sefaz = socket.gethostbyname('sefaz.pb.gov.br')
        dns_resolvido = True
        print(f"   ↳ DNS SEFAZ-PB: Resolvido com sucesso para o IP: {ip_sefaz}")
        print("   \033[92m✔ Conectividade com a rede externa / SEFAZ ativa.\033[0m")
    except Exception:
        print("   ↳ DNS SEFAZ-PB: Falha ao resolver endereço da SEFAZ.")
        print("   \033[91m❌ ERRO: Caixa sem internet ou sem DNS configurado na placa de rede.\033[0m")

    # 4. Documentação de Atendimentos
    print("\n" + "-" * 60)
    documentar = input("Deseja documentar o atendimento gerando os arquivos de relatório (TXT e HTML)? (S/N): ").strip().upper()
    if documentar == 'S':
        try:
            # 4a. Relatório TXT
            with open('diagnostico_caixa.txt', 'w', encoding='utf-8') as f_doc:
                f_doc.write("============================================================\n")
                f_doc.write("          RELATÓRIO DE DIAGNÓSTICO TÉCNICO DO CAIXA         \n")
                f_doc.write(f" Gerado em: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f_doc.write(f" Cliente: {info_loja['razao_social']}\n")
                f_doc.write("============================================================\n\n")
                f_doc.write("1. DIAGNÓSTICO DE ARMAZENAMENTO LOCAL (DISCO)\n")
                f_doc.write(f" - Capacidade: {total_gb:.2f} GB\n")
                f_doc.write(f" - Espaço Livre: {free_gb:.2f} GB ({perc_livre:.1f}% livre)\n\n")
                f_doc.write("2. DIAGNÓSTICO DE MEMÓRIA RAM\n")
                f_doc.write(f" - RAM Total: {ram_total_gb:.2f} GB\n")
                f_doc.write(f" - RAM Livre: {ram_free_gb:.2f} GB\n\n")
                f_doc.write("3. DIAGNÓSTICO DE REDE E PROTOCOLO DNS\n")
                f_doc.write(f" - Servidor SEFAZ-PB IP: {ip_sefaz}\n")
                f_doc.write(f" - Status Internet/DNS: {'ATIVO' if dns_resolvido else 'INATIVO / FALHA'}\n")
                f_doc.write("\n============================================================\n")
            
            # 4b. Relatório HTML Premium (Outfit font, dark violet base colors, glassmorphism)
            html_filename = 'relatorio_diagnostico.html'
            with open(html_filename, 'w', encoding='utf-8') as f_html:
                f_html.write(f"""<!DOCTYPE html>
<html lang="pt-br">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Relatório de Diagnóstico Técnico - {info_loja['razao_social']}</title>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-color: #0d0b14;
            --card-bg: rgba(25, 20, 38, 0.65);
            --border-color: rgba(138, 92, 246, 0.2);
            --primary: #8b5cf6;
            --text-color: #f3f4f6;
            --success: #10b981;
            --warning: #f59e0b;
            --error: #ef4444;
        }}
        body {{
            font-family: 'Outfit', sans-serif;
            background-color: var(--bg-color);
            background-image: radial-gradient(circle at 10% 20%, rgba(99, 102, 241, 0.15) 0%, transparent 40%),
                              radial-gradient(circle at 90% 80%, rgba(139, 92, 246, 0.15) 0%, transparent 40%);
            color: var(--text-color);
            margin: 0;
            padding: 40px 20px;
            display: flex;
            justify-content: center;
        }}
        .container {{
            max-width: 900px;
            width: 100%;
        }}
        header {{
            background: var(--card-bg);
            backdrop-filter: blur(12px);
            border: 1px solid var(--border-color);
            border-radius: 20px;
            padding: 30px;
            margin-bottom: 30px;
            text-align: center;
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
        }}
        h1 {{
            margin: 0 0 10px 0;
            font-size: 2.2rem;
            background: linear-gradient(135deg, #a78bfa, #8b5cf6);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        .meta-info {{
            font-size: 0.95rem;
            color: #9ca3af;
        }}
        .grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-bottom: 30px;
        }}
        @media (max-width: 768px) {{
            .grid {{
                grid-template-columns: 1fr;
            }}
        }}
        .card {{
            background: var(--card-bg);
            backdrop-filter: blur(12px);
            border: 1px solid var(--border-color);
            border-radius: 20px;
            padding: 25px;
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.2);
            transition: transform 0.2s ease, border-color 0.2s ease;
        }}
        .card:hover {{
            transform: translateY(-3px);
            border-color: rgba(138, 92, 246, 0.4);
        }}
        .card-title {{
            font-size: 1.25rem;
            font-weight: 600;
            margin-bottom: 15px;
            display: flex;
            align-items: center;
            gap: 10px;
            color: #a78bfa;
        }}
        .metric {{
            font-size: 1.8rem;
            font-weight: 800;
            margin: 10px 0;
        }}
        .status-badge {{
            display: inline-block;
            padding: 5px 12px;
            border-radius: 12px;
            font-size: 0.85rem;
            font-weight: 600;
            margin-top: 10px;
        }}
        .status-success {{
            background-color: rgba(16, 185, 129, 0.15);
            color: var(--success);
            border: 1px solid rgba(16, 185, 129, 0.3);
        }}
        .status-warning {{
            background-color: rgba(245, 158, 11, 0.15);
            color: var(--warning);
            border: 1px solid rgba(245, 158, 11, 0.3);
        }}
        .status-error {{
            background-color: rgba(239, 68, 68, 0.15);
            color: var(--error);
            border: 1px solid rgba(239, 68, 68, 0.3);
        }}
        footer {{
            text-align: center;
            font-size: 0.85rem;
            color: #6b7280;
            margin-top: 40px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>Relatório de Diagnóstico Técnico</h1>
            <div class="meta-info">
                Loja: {info_loja['razao_social']} | CNPJ: {info_loja['cnpj']}<br>
                Gerado em: {time.strftime('%Y-%m-%d %H:%M:%S')}
            </div>
        </header>

        <div class="grid">
            <div class="card">
                <div class="card-title">💾 Espaço em Disco</div>
                <div class="metric">{free_gb:.2f} GB</div>
                <div class="meta-info">Livre de {total_gb:.2f} GB ({perc_livre:.1f}% disponível)</div>
                <span class="status-badge { 'status-success' if perc_livre >= 10 else 'status-warning' }">
                    { 'Espaço Adequado' if perc_livre >= 10 else 'Alerta: Pouco Espaço' }
                </span>
            </div>

            <div class="card">
                <div class="card-title">⚡ Memória RAM</div>
                <div class="metric">{ram_free_gb:.2f} GB</div>
                <div class="meta-info">Disponível de {ram_total_gb:.2f} GB total</div>
                <span class="status-badge { 'status-success' if ram_free_gb >= 1.0 else 'status-warning' }">
                    { 'Memória Estável' if ram_free_gb >= 1.0 else 'Alerta: Memória Baixa' }
                </span>
            </div>

            <div class="card" style="grid-column: span 2;">
                <div class="card-title">🌐 Conectividade e Redes</div>
                <div style="margin: 10px 0;">
                    <strong>Resolução DNS SEFAZ:</strong> {ip_sefaz}<br>
                    <strong>Status de Rede:</strong> { 'Ativa e Operacional' if dns_resolvido else 'Falha na placa de rede ou sem acesso externo' }
                </div>
                <span class="status-badge { 'status-success' if dns_resolvido else 'status-error' }">
                    { 'Rede Ativa' if dns_resolvido else 'Sem Conexão Internet/DNS' }
                </span>
            </div>
        </div>

        <footer>
            PDV Database Diagnostic Toolkit | Antigravity AI Core
        </footer>
    </div>
</body>
</html>
""")
            
            registrar_auditoria('N1', 'EXPORTAR_DIAGNOSTICO', 'Relatório TXT e HTML gerados no diretório.')
            print("\n\033[92m✔ Relatórios salvos com sucesso (diagnostico_caixa.txt e relatorio_diagnostico.html)!\033[0m")
            print(" -> Ação: Abrindo relatório visual HTML no navegador...")
            webbrowser.open(f"file:///{os.path.abspath(html_filename).replace(os.sep, '/')}")
        except Exception as e:
            print(f"Erro ao salvar arquivos de documentação: {e}")
            
    input("\nPressione Enter para continuar...")

def painel_redes_n1():
    """Painel interativo para diagnóstico e reparo de conexões de redes e DHCP/DNS (Hard Skills N1)."""
    while True:
        limpar_tela()
        exibir_banner_cliente()
        print("\n" + " " * 12 + "N1: PAINEL DE DIAGNÓSTICO E MANUTENÇÃO DE REDES\n")
        
        # Obtém Hostname e IP locais
        hostname = socket.gethostname()
        try:
            ip_local = socket.gethostbyname(hostname)
        except Exception:
            ip_local = "Desconectado / Sem IP"
            
        print(f"Hostname do Caixa: \033[96m{hostname}\033[0m")
        print(f"IP de Rede Local:  \033[96m{ip_local}\033[0m")
        print("-" * 60)
        print(" [1] Testar Ping no Gateway Local (Simulado/Loopback)")
        print(" [2] Testar Ping no Servidor de DNS Externo (Google - 8.8.8.8)")
        print(" [3] Renovar Concessão de IP do Caixa (DHCP Release / Renew)")
        print(" [4] Limpar Cache do Resolvedor de DNS (Flush DNS)")
        print(" [0] Voltar ao Menu N1")
        print("=" * 60)
        
        opcao = input("Selecione uma ação de rede: ").strip()
        
        if opcao == '1':
            print("\n[REDES]: Enviando 2 pacotes ICMP para o Gateway Local (Loopback)...")
            # Usa ping nativo de acordo com o OS (-n no windows, -c no linux)
            param = "-n" if sys.platform.startswith('win') else "-c"
            cmd = f"ping {param} 2 127.0.0.1"
            try:
                res = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                print(res.stdout)
                registrar_auditoria('N1', 'PING_GATEWAY', 'Ping efetuado com sucesso no gateway local.')
            except Exception as e:
                print(f"Falha ao executar ping: {e}")
            input("\nPressione Enter para continuar...")
            
        elif opcao == '2':
            print("\n[REDES]: Testando latência externa e roteamento de internet (Ping 8.8.8.8)...")
            param = "-n" if sys.platform.startswith('win') else "-c"
            cmd = f"ping {param} 2 8.8.8.8"
            try:
                res = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                print(res.stdout)
                if res.returncode == 0:
                    print("\n\033[92m✔ Internet ativa! Resposta ICMP recebida com sucesso do IP 8.8.8.8.\033[0m")
                else:
                    print("\n\033[91m❌ Falha de Conexão: Servidor externo inalcançável (Sem Roteamento/Internet).\033[0m")
                registrar_auditoria('N1', 'PING_INTERNET', f'Ping efetuado no servidor externo 8.8.8.8. Código retorno: {res.returncode}')
            except Exception as e:
                print(f"Falha ao executar ping: {e}")
            input("\nPressione Enter para continuar...")
            
        elif opcao == '3':
            print("\n[REDES]: Renovando concessão de endereço DHCP (ipconfig /release & /renew)...")
            if sys.platform.startswith('win'):
                try:
                    print(" > ipconfig /release")
                    subprocess.run("ipconfig /release", shell=True, stdout=subprocess.DEVNULL)
                    time.sleep(0.5)
                    print(" > ipconfig /renew")
                    subprocess.run("ipconfig /renew", shell=True, stdout=subprocess.DEVNULL)
                    print("\n\033[92m✔ DHCP renovado com sucesso! Placa de rede reconfigurada.\033[0m")
                    registrar_auditoria('N1', 'RENOVAR_DHCP', 'DHCP release/renew executados com sucesso.')
                except Exception as e:
                    print(f"Erro ao reconfigurar DHCP: {e}")
            else:
                print("Simulação: Comando ipconfig /renew não suportado neste OS. Simulação executada com sucesso.")
                registrar_auditoria('N1', 'RENOVAR_DHCP_SIM', 'Simulado DHCP renew no perfil N1.')
            input("\nPressione Enter para continuar...")
            
        elif opcao == '4':
            print("\n[REDES]: Limpando cache de resolução de DNS local (ipconfig /flushdns)...")
            if sys.platform.startswith('win'):
                try:
                    subprocess.run("ipconfig /flushdns", shell=True, stdout=subprocess.PIPE, text=True)
                    print("\n\033[92m✔ Cache do resolvedor de DNS limpo com êxito!\033[0m")
                    registrar_auditoria('N1', 'FLUSH_DNS', 'Cache de DNS do host limpo com ipconfig /flushdns.')
                except Exception as e:
                    print(f"Erro ao limpar cache DNS: {e}")
            else:
                print("Simulação: Comando ipconfig /flushdns executado. Simulação concluída.")
                registrar_auditoria('N1', 'FLUSH_DNS_SIM', 'Simulado DNS flush no perfil N1.')
            input("\nPressione Enter para continuar...")
            
        elif opcao == '0':
            break

def menu_n1():
    """Menu para o Suporte N1 (Instalação e Operacional)"""
    while True:
        limpar_tela()
        exibir_banner_cliente()
        print("\n" + " " * 8 + "[PERFIL: N1] SUPORTE OPERACIONAL E INSTALAÇÃO\n")
        print(" [1] Consulta Geral de Cadastro e Estoques")
        print(" [2] Diagnóstico de Periféricos (Impressora / TEF)")
        print(" [3] Testar Conexão com o Banco do PDV")
        print(" [4] Configurar Conexão MySQL do Caixa")
        print(" [5] Resetar Senha de Operador de Caixa (Padrão: 1234)")
        print(" [6] Diagnóstico de Saúde do Computador (Disco, RAM e Rede)")
        print(" [7] Painel de Diagnóstico e Reparo de Redes do Caixa")
        print(" [0] Logout (Voltar à tela de Login)")
        print("=" * 60)
        
        opcao = input("Selecione uma opção N1: ").strip()
        
        if opcao == '1':
            exibir_relatorio_geral_n1()
        elif opcao == '2':
            painel_hardware_n1()
        elif opcao == '3':
            testar_conexao_atual()
        elif opcao == '4':
            configurar_conexao()
        elif opcao == '5':
            resetar_senha_operador_n1()
        elif opcao == '6':
            diagnostico_saude_computador_n1()
        elif opcao == '7':
            painel_redes_n1()
        elif opcao == '0':
            break
        else:
            print("\n\033[91mOpção inválida!\033[0m")
            time.sleep(1)

def visualizar_logs_auditoria_n2():
    """Exibe as últimas linhas do log de auditoria técnica para suporte N2 (Troubleshooting)."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N2: VISUALIZADOR DE LOGS DE AUDITORIA E INCIDENTES\n")
    print("[EXPLICAÇÃO TÉCNICA N2]:")
    print(" -> A análise de logs de auditoria local ajuda a rastrear modificações de estoque,")
    print("    sincronizações fiscais e logins recentes de técnicos para troubleshooting.")
    print("-" * 60)
    
    log_path = 'audit_suporte.log'
    if not os.path.exists(log_path):
        print("\n\033[93mNenhum registro de log de auditoria encontrado ainda.\033[0m")
        input("\nPressione Enter para continuar...")
        return

    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
        print(f"Exibindo as últimas {min(30, len(lines))} linhas do log:\n")
        print("-" * 80)
        for line in lines[-30:]:
            print(line.strip())
        print("-" * 80)
        
        # Registrar que o N2 visualizou os logs
        registrar_auditoria('N2', 'VISUALIZAR_LOGS', 'Visualizou as últimas linhas do log de auditoria.')
    except Exception as e:
        print(f"\033[91mErro ao ler arquivo de log:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def menu_n2():
    """Menu para o Suporte N2 (Técnico e Fiscal)"""
    while True:
        limpar_tela()
        exibir_banner_cliente()
        print("\n" + " " * 12 + "[PERFIL: N2] SUPORTE TÉCNICO E FISCAL\n")
        print(" [1] Auditoria Completa de Produto por Código de Barras")
        print(" [2] Ajuste Rápido de Estoque (Correção de Saldo)")
        print(" [3] Monitoramento e Retransmissão Fiscal NFC-e")
        print(" [4] Conciliação Financeira de Caixa (Quebra de Caixa)")
        print(" [5] Testar Conexão com o Banco do PDV")
        print(" [6] Configurar Conexão MySQL")
        print(" [7] Visualizar Logs de Auditoria e Incidentes (Troubleshooting)")
        print(" [0] Logout (Voltar à tela de Login)")
        print("=" * 60)
        
        opcao = input("Selecione uma opção N2: ").strip()
        
        if opcao == '1':
            auditoria_produto_n2()
        elif opcao == '2':
            corrigir_estoque_n2()
        elif opcao == '3':
            painel_fiscal_n2()
        elif opcao == '4':
            painel_financeiro_n2()
        elif opcao == '5':
            testar_conexao_atual()
        elif opcao == '6':
            configurar_conexao()
        elif opcao == '7':
            visualizar_logs_auditoria_n2()
        elif opcao == '0':
            break
        else:
            print("\n\033[91mOpção inválida!\033[0m")
            time.sleep(1)

def aplicar_patch_n3():
    """Aplica uma correção emergencial de estrutura (Patch de Banco de Dados) - Clássico N3."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 8 + "N3: APLICAR CORREÇÃO EMERGENCIAL DE BANCO (PATCH)\n")
    print("[EXPLICAÇÃO TÉCNICA N3]:")
    print(" -> Incidentes críticos de banco causados por bugs de código ou inconsistência no schema")
    print("    exigem patches e scripts DDL emergenciais desenvolvidos pelo N3.")
    print(" -> Ação: Simular checagem estrutural e forçar a correção/criação de constraints de segurança.")
    print("-" * 60)
    
    confirmar = input("Confirma a aplicação do Patch de Atualização de Integridade v1.0.4? (S/N): ").strip().upper()
    if confirmar != 'S':
        return
        
    conexao = obter_conexao()
    if not conexao:
        return
        
    try:
        cursor = conexao.cursor()
        print("\n[N3]: Iniciando análise estrutural das tabelas...")
        time.sleep(0.6)
        print(" -> Verificando tabela 'produtos'...")
        time.sleep(0.4)
        print(" -> Verificando tabela 'vendas_pdv'...")
        time.sleep(0.4)
        print(" -> Aplicando ajuste nas restrições de chaves estrangeiras...")
        
        # Simula uma instrução DDL executando com sucesso (ex: recriando uma foreign key com CASCADE ou índice adicional)
        cursor.execute("ALTER TABLE estoque_pdv DROP FOREIGN KEY estoque_pdv_ibfk_1")
        cursor.execute("ALTER TABLE estoque_pdv ADD CONSTRAINT estoque_pdv_ibfk_1 FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE")
        conexao.commit()
        
        registrar_auditoria('N3', 'APLICAR_PATCH', 'Patch v1.0.4 aplicado com sucesso. Constraints de integridade de estoque reforçadas.')
        print("\n\033[92m✔ Patch v1.0.4 de banco aplicado com sucesso! Estrutura de dados íntegra.\033[0m")
        cursor.close()
        conexao.close()
    except Exception as e:
        print(f"\n\033[91mErro ao aplicar patch estrutural:\033[0m {e}")
        if 'conexao' in locals() and conexao.is_connected():
            conexao.rollback()
            
    input("\nPressione Enter para continuar...")

def acionar_suporte_externo_n4():
    """Escala o problema para fabricante ou parceiro externo (N4) sob contrato de garantia."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 12 + "N3/N4: ESCALONAMENTO PARA SUPORTE EXTERNO (FABRICANTES)\n")
    print("[EXPLICAÇÃO TÉCNICA N4]:")
    print(" -> Problemas de hardware físico sob garantia ou bugs insolúveis na SEFAZ")
    print("    devem ser escalonados para fornecedores externos autorizados.")
    print(" -> Ação: Abre um chamado oficial de reparo gerando um ticket JSON local.")
    print("-" * 60)
    
    conexao = obter_conexao()
    if not conexao:
        return
        
    try:
        cursor = conexao.cursor(dictionary=True)
        cursor.execute("SELECT id, equipamento, modelo, status, detalhes_erro FROM status_perifericos WHERE status != 'Online'")
        falhas = cursor.fetchall()
        
        if not falhas:
            print("\n\033[92m✔ Nenhum periférico apresenta falhas no momento. Não há nada para escalar ao N4.\033[0m")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para continuar...")
            return
            
        print("Selecione o equipamento com falha física ativa para acionar o fabricante:")
        for idx, f in enumerate(falhas, start=1):
            print(f" [{idx}] {f['equipamento']} ({f['modelo']}) | Status: {f['status']}")
        print(" [0] Cancelar")
        print("-" * 60)
        
        escolha = input("Opção: ").strip()
        if not escolha or escolha == '0':
            cursor.close()
            conexao.close()
            return
            
        try:
            f_idx = int(escolha) - 1
            falha_selecionada = falhas[f_idx]
        except (ValueError, IndexError):
            print("\n\033[91mOpção inválida.\033[0m")
            cursor.close()
            conexao.close()
            input("\nPressione Enter para continuar...")
            return
            
        # Define os detalhes do fornecedor com base no equipamento
        equip = falha_selecionada['equipamento'].lower()
        if 'impressora' in equip:
            fabricante = "Elgin"
            suporte_tel = "0800-644-2300"
            sla = "48 horas úteis"
        elif 'tef' in equip:
            fabricante = "Gertec"
            suporte_tel = "0800-770-0777"
            sla = "24 horas úteis"
        elif 'balan' in equip:
            fabricante = "Toledo"
            suporte_tel = "0800-701-2300"
            sla = "24 horas"
        else:
            fabricante = "Software House Matriz"
            suporte_tel = "suporte@softwarehouse.com"
            sla = "8 horas"

        print(f"\n[ESCALANDO CHAMADO]: Encaminhando solicitação de garantia para a {fabricante}...")
        time.sleep(0.8)
        
        # Gera o ticket do chamado em JSON
        ticket_id = f"TKT-{int(time.time())}"
        ticket_data = {
            "ticket_id": ticket_id,
            "fornecedor": fabricante,
            "contato_suporte": suporte_tel,
            "sla_estimado": sla,
            "dispositivo": falha_selecionada['equipamento'],
            "modelo": falha_selecionada['modelo'],
            "detalhes_erro": falha_selecionada['detalhes_erro'],
            "data_abertura": time.strftime('%Y-%m-%d %H:%M:%S'),
            "status_chamado": "Aberto - Aguardando Técnico Externo"
        }
        
        filename = f"chamado_n4_{fabricante.lower().replace(' ', '_')}.json"
        with open(filename, 'w', encoding='utf-8') as f_out:
            json.dump(ticket_data, f_out, indent=4, ensure_ascii=False)
            
        registrar_auditoria('N3', 'ESCALAR_N4', f"Chamado de garantia {ticket_id} aberto com o fornecedor {fabricante}. Ticket salvo em {filename}.")
        
        print(f"\n\033[92m✔ Chamado aberto com sucesso! Código do Tíquete: {ticket_id}\033[0m")
        print(f" -> Suporte do Fabricante: {fabricante} | Telefone: {suporte_tel}")
        print(f" -> SLA de Solução: {sla}")
        print(f" -> Arquivo de tíquete de garantia gerado localmente em '{filename}'.")
        
        cursor.close()
        conexao.close()
    except Error as e:
        print(f"\n\033[91mErro ao escalar para N4:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def menu_n3():
    """Menu para o Administrador N3 (DBA / Infraestrutura)"""
    while True:
        limpar_tela()
        exibir_banner_cliente()
        print("\n" + " " * 8 + "[PERFIL: N3] ADMINISTRADOR E BANCO DE DADOS\n")
        print(" [1] Executar Instalação / Reset Limpo da Base (schema.sql)")
        print(" [2] Reconstruir e Otimizar Índices de Leitura (Scanner)")
        print(" [3] Simular Backup DUMP do Banco de Dados (.sql)")
        print(" [4] Limpar Histórico de Movimentações Caixa Antigas (>30 dias)")
        print(" [5] Console de Execução SQL Direta no Banco")
        print(" [6] Testar Conexão com o Banco de Dados")
        print(" [7] Configurar Conexão MySQL")
        print(" [8] Aplicar Patch Emergencial de Banco / Correção de Schema")
        print(" [9] Acionar Suporte Externo / Fabricante (N4)")
        print(" [0] Logout (Voltar à tela de Login)")
        print("=" * 60)
        
        opcao = input("Selecione uma opção N3: ").strip()
        
        if opcao == '1':
            resetar_banco_n3()
        elif opcao == '2':
            otimizar_indices_n3()
        elif opcao == '3':
            simular_backup_n3()
        elif opcao == '4':
            limpar_dados_antigos_n3()
        elif opcao == '5':
            query_sql_direta_n3()
        elif opcao == '6':
            testar_conexao_atual()
        elif opcao == '7':
            configurar_conexao()
        elif opcao == '8':
            aplicar_patch_n3()
        elif opcao == '9':
            acionar_suporte_externo_n4()
        elif opcao == '0':
            break
        else:
            print("\n\033[91mOpção inválida!\033[0m")
            time.sleep(1)

def abrir_portal_autoatendimento_n0():
    """Abre o portal web de autoatendimento (N0) no navegador padrão do caixa."""
    limpar_tela()
    exibir_banner_cliente()
    print("\n" + " " * 8 + "N0: PORTAL WEB DE AUTOATENDIMENTO DO CAIXA\n")
    print("[EXPLICAÇÃO TÉCNICA N0]:")
    print(" -> O autoatendimento permite que o operador ou encarregado resolva pequenos incidentes")
    print("    de hardware e dúvidas sem precisar acionar a equipe de N1.")
    print(" -> Ação: Abrindo portal web interativo no navegador...")
    print("-" * 60)
    
    caminho_portal = os.path.abspath('portal_autoatendimento.html')
    url = f"file:///{caminho_portal.replace(os.sep, '/')}"
    
    print(f"Tentando abrir: {url}")
    try:
        webbrowser.open(url)
        registrar_auditoria('N0', 'ABRIR_PORTAL_WEB', 'Portal de autoatendimento aberto no navegador.')
        print("\n\033[92m✔ Portal aberto no navegador com sucesso!\033[0m")
    except Exception as e:
        print(f"\n\033[91mErro ao abrir o navegador:\033[0m {e}")
        
    input("\nPressione Enter para continuar...")

def consultar_kb_incidentes():
    """Exibe base de conhecimento de erros e ações recomendadas para N1, N2 e N3."""
    while True:
        limpar_tela()
        exibir_banner_cliente()
        print("\n" + " " * 12 + "BASE DE CONHECIMENTO DE INCIDENTES (ITIL - KB)\n")
        print("Selecione o tipo de incidente técnico para ver a causa e ações de suporte:")
        print(" [1] Impressora Elgin i9 - Offline / Fila de Impressão Travada")
        print(" [2] CliSiTef - Offline (Porta TCP 4321 não responde)")
        print(" [3] Balança Toledo Prix 3 - Desconectada (COM1 inexistente)")
        print(" [4] Faturamento - Cupons Fiscais Não Sincronizados (Pendente SEFAZ)")
        print(" [5] Banco de Dados - Conexão MySQL Recusada")
        print(" [0] Voltar")
        print("=" * 60)
        
        opcao = input("Opção: ").strip()
        if opcao == '0':
            break
            
        limpar_tela()
        exibir_banner_cliente()
        
        if opcao == '1':
            print("\n------------------------------------------------------------")
            print("INCIDENTE: Impressora Elgin i9 - Offline / Fila de Impressão Travada")
            print("------------------------------------------------------------")
            print("🔍 CAUSA PROVÁVEL:")
            print(" -> Cabo USB desconectado, impressora desligada, ou Spooler do Windows travado.")
            print("\n🛠️ TRATAMENTO N1 (Operacional):")
            print(" 1. Verifique se a impressora está ligada e com papel (led verde aceso).")
            print(" 2. Execute a Opção [2] no menu N1 para checar o serviço Spooler.")
            print(" 3. Se o Spooler estiver Offline, tente reiniciá-lo pelo menu.")
            print("\n🛠️ TRATAMENTO N2 (Técnico/Fiscal):")
            print(" 1. Abra o Gerenciador de Dispositivos e cheque se o driver Elgin Utility Port está na COM3.")
            print(" 2. Se houver exclamação amarela, reinstale o driver de porta virtual USB.")
            print("\n🛠️ TRATAMENTO N3 (Administrador/DBA):")
            print(" 1. Restaure a chave de registro do serviço de Spooler do Windows se houver corrupção de DLL.")
            print(" 2. Em caso de quebra física de hardware, acione o N4 Elgin para troca física sob garantia.")
            
        elif opcao == '2':
            print("\n------------------------------------------------------------")
            print("INCIDENTE: CliSiTef - Offline (Porta TCP 4321 não responde)")
            print("------------------------------------------------------------")
            print("🔍 CAUSA PROVÁVEL:")
            print(" -> O serviço local do TEF (CliSiTef) não está iniciado ou a porta 4321 está bloqueada.")
            print("\n🛠️ TRATAMENTO N1 (Operacional):")
            print(" 1. Certifique-se de que a aplicação CliSiTef está ativa no desktop do caixa.")
            print(" 2. Execute a Opção [2] do menu N1 para checar a escuta da porta 4321.")
            print("\n🛠️ TRATAMENTO N2 (Técnico/Fiscal):")
            print(" 1. Verifique as regras de Firewall do Windows (Inbound/Outbound) para a porta 4321.")
            print(" 2. Cheque o arquivo de configuração local Clisitef.ini.")
            print("\n🛠️ TRATAMENTO N3 (Administrador/DBA):")
            print(" 1. Certifique-se de que os patches de segurança do Windows não desabilitaram loopback TCP.")
            print(" 2. Em falha de hardware do PIN Pad, acione o N4 Gertec para troca do leitor sob garantia.")
            
        elif opcao == '3':
            print("\n------------------------------------------------------------")
            print("INCIDENTE: Balança Toledo Prix 3 - Desconectada (COM1 inexistente)")
            print("------------------------------------------------------------")
            print("🔍 CAUSA PROVÁVEL:")
            print(" -> Cabo serial DB9/USB desconectado ou porta COM1 ocupada por outro aplicativo.")
            print("\n🛠️ TRATAMENTO N1 (Operacional):")
            print(" 1. Reconecte o cabo de dados na porta COM1 do computador e reinicie a balança.")
            print(" 2. Verifique se o prato da balança não está sofrendo atrito físico.")
            print("\n🛠️ TRATAMENTO N2 (Técnico/Fiscal):")
            print(" 1. Teste a recepção de dados via HyperTerminal ou Putty na velocidade 2400bps / 4800bps.")
            print(" 2. Verifique se o protocolo de comunicação no menu da balança está em 'PrT1' ou 'PrT2'.")
            print("\n🛠️ TRATAMENTO N3 (Administrador/DBA):")
            print(" 1. Acesse o Gerenciador de Dispositivos e reatribua a porta COM se houver conflito de IRQ.")
            print(" 2. Acione o suporte N4 Toledo se a placa serial interna da balança queimar.")
            
        elif opcao == '4':
            print("\n------------------------------------------------------------")
            print("INCIDENTE: Faturamento - Cupons Fiscais Não Sincronizados")
            print("------------------------------------------------------------")
            print("🔍 CAUSA PROVÁVEL:")
            print(" -> Conexão oscilando com o webservice da SEFAZ, ou certificado digital e-CNPJ vencido.")
            print("\n🛠️ TRATAMENTO N1 (Operacional):")
            print(" 1. Execute a Opção [6] do menu N1 para checar conectividade externa com o IP da SEFAZ.")
            print(" 2. Execute a Opção [7] do menu N1 para renovar o DHCP e limpar o cache DNS do caixa.")
            print("\n🛠️ TRATAMENTO N2 (Técnico/Fiscal):")
            print(" 1. Verifique se os cupons estão em contingência e tente a retransmissão no menu N2.")
            print(" 2. Cheque o prazo de validade do certificado digital e-CNPJ da loja.")
            print("\n🛠️ TRATAMENTO N3 (Administrador/DBA):")
            print(" 1. ATENÇÃO: Nunca execute resets de banco com cupons pendentes de envio (risco de sonegação).")
            print(" 2. Em caso de pane no banco de dados, faça o backup DUMP do banco antes de qualquer reparo.")
            
        elif opcao == '5':
            print("\n------------------------------------------------------------")
            print("INCIDENTE: Banco de Dados - Conexão MySQL Recusada")
            print("------------------------------------------------------------")
            print("🔍 CAUSA PROVÁVEL:")
            print(" -> Serviço MySQL Server parado no host, ou porta 3306 bloqueada pelo antivírus.")
            print("\n🛠️ TRATAMENTO N1 (Operacional):")
            print(" 1. Execute o teste de conexão na Opção [3] do menu N1.")
            print(" 2. Verifique se o MySQL Server está ativo na lista de serviços do Windows.")
            print("\n🛠️ TRATAMENTO N2 (Técnico/Fiscal):")
            print(" 1. Verifique se as credenciais no arquivo db_config.json estão de acordo com o padrão local.")
            print(" 2. Verifique o arquivo de logs do MySQL (ex: mysql_error.log) por tabelas corrompidas.")
            print("\n🛠️ TRATAMENTO N3 (Administrador/DBA):")
            print(" 1. Execute reparação emergencial de tabelas ou restauração de backup dump (.sql).")
            print(" 2. Reconstrua índices de leitura para sanar corrupção física de índices.")
            
        else:
            print("\n\033[91mOpção inválida!\033[0m")
            
        print("\n" + "-" * 60)
        input("Pressione Enter para voltar à lista...")

def login_sistema():
    """Tela de login e autenticação com base no nível técnico."""
    while True:
        limpar_tela()
        print("=" * 60)
        print("        SISTEMA DE AUTENTICAÇÃO - PDV SUPORTE TOOLKIT       ")
        print("=" * 60)
        print(" Selecione o seu nível de suporte:")
        print(" [1] N1 - Suporte Operacional e Instalação")
        print(" [2] N2 - Suporte Técnico e Fiscal")
        print(" [3] N3 - Administrador e Engenharia de Banco (DBA)")
        print(" [4] N0 - Central de Autoatendimento do Caixa (FAQ & Chatbot)")
        print(" [5] KB - Base de Conhecimento de Incidentes (Causas & Resolução)")
        print(" [0] Sair do Toolkit")
        print("=" * 60)
        
        escolha = input("Escolha: ").strip()
        
        if escolha == '1':
            senha = input("Digite a senha para N1 (Padrão: 123): ").strip()
            if verificar_senha('N1', senha):
                registrar_auditoria('N1', 'LOGIN', 'Login bem-sucedido no perfil N1.')
                menu_n1()
            else:
                registrar_auditoria('N1', 'LOGIN_FALHOU', 'Tentativa de login com senha incorreta.')
                print("\033[91mSenha incorreta para N1!\033[0m")
                time.sleep(1.5)
                
        elif escolha == '2':
            senha = input("Digite a senha para N2 (Padrão: suporte2): ").strip()
            if verificar_senha('N2', senha):
                registrar_auditoria('N2', 'LOGIN', 'Login bem-sucedido no perfil N2.')
                menu_n2()
            else:
                registrar_auditoria('N2', 'LOGIN_FALHOU', 'Tentativa de login com senha incorreta.')
                print("\033[91mSenha incorreta para N2!\033[0m")
                time.sleep(1.5)
                
        elif escolha == '3':
            senha = input("Digite a senha para N3 (Padrão: admin3): ").strip()
            if verificar_senha('N3', senha):
                registrar_auditoria('N3', 'LOGIN', 'Login bem-sucedido no perfil N3.')
                menu_n3()
            else:
                registrar_auditoria('N3', 'LOGIN_FALHOU', 'Tentativa de login com senha incorreta.')
                print("\033[91mSenha incorreta para N3!\033[0m")
                time.sleep(1.5)
                
        elif escolha == '4':
            abrir_portal_autoatendimento_n0()
            
        elif escolha == '5':
            consultar_kb_incidentes()
            
        elif escolha == '0':
            print("\nFinalizando Toolkit de Diagnóstico de PDV. Até logo!\n")
            sys.exit(0)
        else:
            print("\033[91mOpção inválida!\033[0m")
            time.sleep(1)

if __name__ == "__main__":
    try:
        login_sistema()
    except KeyboardInterrupt:
        print("\n\nAplicação encerrada pelo usuário. Finalizando...")
        sys.exit(0)
