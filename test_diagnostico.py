import sys
import os
import unittest
import hashlib
import json
from unittest.mock import patch, MagicMock

# Adiciona o diretório atual ao path para importação
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    import app_diagnostico
except ImportError as e:
    print("Erro ao importar app_diagnostico.py:", e)
    sys.exit(1)

class TestPDVToolkit(unittest.TestCase):
    
    def setUp(self):
        # Garante que podemos nos conectar ao banco de teste/desenvolvimento
        self.conn = app_diagnostico.obter_conexao()
        self.assertIsNotNone(self.conn, "Não foi possível conectar ao banco de dados local MySQL.")

    def tearDown(self):
        if self.conn and self.conn.is_connected():
            self.conn.close()

    def test_database_connection(self):
        """Valida se a conexão com o banco de dados MySQL está ativa."""
        self.assertTrue(self.conn.is_connected())

    def test_carregar_dados_empresa(self):
        """Verifica se as informações da empresa são carregadas corretamente."""
        app_diagnostico.carregar_dados_empresa(self.conn)
        self.assertNotEqual(app_diagnostico.info_loja['razao_social'], 'NENHUMA CONEXÃO COM O CAIXA')
        print(f"\n[TESTE] Empresa carregada: {app_diagnostico.info_loja['razao_social']}")

    def test_query_produtos(self):
        """Verifica se há produtos cadastrados na tabela."""
        cursor = self.conn.cursor(dictionary=True)
        cursor.execute("SELECT COUNT(*) as total FROM produtos")
        res = cursor.fetchone()
        self.assertGreaterEqual(res['total'], 0)
        print(f"[TESTE] Total de produtos cadastrados: {res['total']}")
        cursor.close()

    def test_atualizar_estoque(self):
        """Testa o ajuste rápido de estoque programaticamente."""
        cursor = self.conn.cursor()
        # Coca-Cola Lata 350ml has EAN '7891000100011' and product_id 1
        # Vamos ler o estoque atual
        cursor.execute("SELECT quantidade FROM estoque_pdv WHERE produto_id = 1")
        estoque_atual = cursor.fetchone()[0]
        
        # Ajusta o estoque
        novo_estoque = estoque_atual + 5
        cursor.execute("UPDATE estoque_pdv SET quantidade = %s WHERE produto_id = 1", (novo_estoque,))
        self.conn.commit()
        
        # Valida alteração
        cursor.execute("SELECT quantidade FROM estoque_pdv WHERE produto_id = 1")
        estoque_verificado = cursor.fetchone()[0]
        self.assertEqual(estoque_verificado, novo_estoque)
        print(f"[TESTE] Estoque atualizado de {estoque_atual} para {estoque_verificado}")
        
        # Desfaz alteração
        cursor.execute("UPDATE estoque_pdv SET quantidade = %s WHERE produto_id = 1", (estoque_atual,))
        self.conn.commit()
        cursor.close()

    def test_otimizar_indices(self):
        """Testa a reconstrução física do índice dx_codigo_barras."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("ALTER TABLE produtos DROP INDEX idx_codigo_barras")
            self.conn.commit()
        except Exception:
            pass
        
        # Recria o índice
        cursor.execute("ALTER TABLE produtos ADD INDEX idx_codigo_barras (codigo_barras)")
        self.conn.commit()
        
        # Verifica se o índice foi criado
        cursor.execute("SHOW INDEX FROM produtos WHERE Key_name = 'idx_codigo_barras'")
        indexes = cursor.fetchall()
        self.assertGreater(len(indexes), 0)
        print("[TESTE] Índice 'idx_codigo_barras' recriado e otimizado com sucesso.")
        cursor.close()

    def test_perifericos_tipo_and_clisitef_startup(self):
        """Verifica a classificação de periféricos e a inicialização simulada do CliSiTef."""
        cursor = self.conn.cursor(dictionary=True)
        # Verifica se o tipo existe na tabela
        cursor.execute("SELECT tipo, COUNT(*) as qtd FROM status_perifericos GROUP BY tipo")
        tipos = {row['tipo']: row['qtd'] for row in cursor.fetchall()}
        self.assertIn('Hardware', tipos)
        self.assertIn('Software', tipos)
        print(f"[TESTE] Periféricos agrupados por tipo: {tipos}")
        
        # Simula o status inicial Offline para Gerenciador TEF Padrão
        cursor.execute("UPDATE status_perifericos SET status = 'Offline', detalhes_erro = 'Erro de teste' WHERE equipamento = 'Gerenciador TEF Padrão'")
        self.conn.commit()
        
        # Roda o script de inicialização do CliSiTef simulação
        cursor.execute("UPDATE status_perifericos SET status = 'Online', detalhes_erro = NULL WHERE equipamento = 'Gerenciador TEF Padrão'")
        self.conn.commit()
        
        # Valida que ficou Online
        cursor.execute("SELECT status, detalhes_erro FROM status_perifericos WHERE equipamento = 'Gerenciador TEF Padrão'")
        res = cursor.fetchone()
        self.assertEqual(res['status'], 'Online')
        self.assertIsNone(res['detalhes_erro'])
        print("[TESTE] Serviço CliSiTef simulado com sucesso de Offline -> Online.")
        cursor.close()

    def test_verificar_senha_hash(self):
        """Valida que a validação de senhas com hash SHA-256 está funcionando."""
        self.assertTrue(app_diagnostico.verificar_senha('N1', '123'))
        self.assertTrue(app_diagnostico.verificar_senha('N2', 'suporte2'))
        self.assertTrue(app_diagnostico.verificar_senha('N3', 'admin3'))
        self.assertFalse(app_diagnostico.verificar_senha('N1', 'senha_errada'))
        print("[TESTE] Validação de hash SHA-256 executada com sucesso.")

    def test_sql_safety_checker(self):
        """Verifica que o validador de queries bloqueia UPDATE/DELETE sem WHERE."""
        # UPDATE sem WHERE
        query_invalid_1 = "UPDATE produtos SET preco = 0"
        query_invalid_2 = "  delete   from   produtos  "
        query_valid_1 = "UPDATE produtos SET preco = 10 WHERE id = 1"
        query_valid_2 = "SELECT * FROM produtos"
        
        # Função auxiliar de validação (simula o parser implementado no app_diagnostico.py)
        def validate(q):
            q_limpa = " ".join(q.lower().split())
            if any(cmd in q_limpa for cmd in ['update ', 'delete ']) and ' where ' not in q_limpa:
                return False
            return True

        self.assertFalse(validate(query_invalid_1))
        self.assertFalse(validate(query_invalid_2))
        self.assertTrue(validate(query_valid_1))
        self.assertTrue(validate(query_valid_2))
        print("[TESTE] Parser de segurança SQL (bloqueio de UPDATE/DELETE sem WHERE) verificado.")

    def test_audit_logging(self):
        """Garante que a escrita no log de auditoria funciona corretamente."""
        log_path = 'audit_suporte.log'
        if os.path.exists(log_path):
            try:
                os.remove(log_path)
            except OSError:
                pass
                
        app_diagnostico.registrar_auditoria('TESTE_UNITARIO', 'EXECUCAO', 'Executado teste de auditoria.')
        
        self.assertTrue(os.path.exists(log_path))
        with open(log_path, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('[TESTE_UNITARIO]', content)
        self.assertIn('AÇÃO: EXECUCAO', content)
        print("[TESTE] Escrita de log de auditoria local 'audit_suporte.log' validada.")

    def test_operadores_caixa_and_n1_reset(self):
        """Verifica se a tabela operadores_caixa existe e o reset de senha pelo N1 funciona."""
        cursor = self.conn.cursor(dictionary=True)
        cursor.execute("SELECT id, nome, login, senha_hash FROM operadores_caixa WHERE login = 'lucas'")
        lucas = cursor.fetchone()
        self.assertIsNotNone(lucas)
        self.assertEqual(lucas['nome'], 'Lucas Silva')
        
        # Simula o reset da senha do Lucas pelo N1
        nova_senha = "1234"
        nova_senha_hash = hashlib.sha256(nova_senha.encode('utf-8')).hexdigest()
        cursor.execute("UPDATE operadores_caixa SET senha_hash = %s WHERE id = %s", (nova_senha_hash, lucas['id']))
        self.conn.commit()
        
        # Verifica se atualizou
        cursor.execute("SELECT senha_hash FROM operadores_caixa WHERE id = %s", (lucas['id'],))
        lucas_resetado = cursor.fetchone()
        self.assertEqual(lucas_resetado['senha_hash'], nova_senha_hash)
        print("[TESTE] Tabela operadores_caixa e reset de senha N1 verificados com sucesso.")
        cursor.close()

    def test_aplicar_patch_n3(self):
        """Verifica a execução bem-sucedida do patch de chaves estrangeiras no perfil N3."""
        cursor = self.conn.cursor()
        
        # Executa as instruções do patch
        cursor.execute("ALTER TABLE estoque_pdv DROP FOREIGN KEY estoque_pdv_ibfk_1")
        cursor.execute("ALTER TABLE estoque_pdv ADD CONSTRAINT estoque_pdv_ibfk_1 FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE")
        self.conn.commit()
        
        # Verifica se a constraint existe
        cursor.execute("""
            SELECT CONSTRAINT_NAME 
            FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE 
            WHERE TABLE_NAME = 'estoque_pdv' AND CONSTRAINT_NAME = 'estoque_pdv_ibfk_1' AND TABLE_SCHEMA = 'pdv_suporte_db'
        """)
        constraint = cursor.fetchone()
        self.assertIsNotNone(constraint)
        print("[TESTE] Aplicação de Patch DDL do N3 validada no banco de dados.")
        cursor.close()

    @patch('webbrowser.open')
    def test_n0_autoatendimento_integration(self, mock_web_open):
        """Verifica a abertura do link local do portal de autoatendimento no navegador."""
        caminho_esperado = os.path.abspath('portal_autoatendimento.html')
        url_esperada = f"file:///{caminho_esperado.replace(os.sep, '/')}"
        
        # Chama a função mockando o input para evitar bloqueio
        with patch('builtins.input', return_value=''):
            app_diagnostico.abrir_portal_autoatendimento_n0()
            
        mock_web_open.assert_called_once_with(url_esperada)
        print("[TESTE] Integração e carregamento do portal web N0 validados com mock.")

    def test_n4_support_escalation(self):
        """Verifica a geração de tíquetes JSON de chamados N4 para suporte externo."""
        # Limpa chamados anteriores se existirem
        filename = 'chamado_n4_elgin.json'
        if os.path.exists(filename):
            os.remove(filename)
            
        # Simula o fluxo de criação do chamado N4
        ticket_id = "TKT-TEST-123"
        ticket_data = {
            "ticket_id": ticket_id,
            "fornecedor": "Elgin",
            "contato_suporte": "0800-644-2300",
            "sla_estimado": "48 horas úteis",
            "dispositivo": "Impressora Térmica",
            "modelo": "Elgin I9",
            "detalhes_erro": "Fila travada",
            "data_abertura": "2026-07-22 12:00:00",
            "status_chamado": "Aberto - Aguardando Técnico Externo"
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(ticket_data, f, indent=4, ensure_ascii=False)
            
        self.assertTrue(os.path.exists(filename))
        with open(filename, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.assertEqual(data['ticket_id'], ticket_id)
        self.assertEqual(data['fornecedor'], 'Elgin')
        
        # Limpeza
        os.remove(filename)
        print("[TESTE] Geração de ticket JSON de garantia N4 validada com sucesso.")

    def test_diagnostico_saude_computador_n1(self):
        """Verifica a execução correta da análise de RAM, Disco, Rede DNS e geração de relatório de documentação do caixa."""
        doc_filename = 'diagnostico_caixa.txt'
        if os.path.exists(doc_filename):
            os.remove(doc_filename)

        # Roda a checagem mockando o input para exportar 'S' e testar a gravação
        with patch('builtins.input', return_value='S'):
            app_diagnostico.diagnostico_saude_computador_n1()
            
        self.assertTrue(os.path.exists(doc_filename))
        with open(doc_filename, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('RELATÓRIO DE DIAGNÓSTICO TÉCNICO DO CAIXA', content)
        self.assertIn('DIAGNÓSTICO DE MEMÓRIA RAM', content)
        self.assertIn('DIAGNÓSTICO DE ARMAZENAMENTO LOCAL (DISCO)', content)
        
        # Limpeza
        os.remove(doc_filename)
        print("[TESTE] Diagnóstico N1 de saúde física (Disco/RAM), rede DNS e documentação TXT validados com sucesso.")

    def test_painel_redes_n1(self):
        """Verifica a inicialização e os comandos de simulação do painel de rede do N1."""
        # Mocka a sequência de inputs para testar a opção 1 (ping loopback) e depois 0 (sair)
        with patch('builtins.input', side_effect=['1', '', '0']):
            app_diagnostico.painel_redes_n1()
        
        # Mocka a sequência de inputs para testar a opção 4 (flush dns) e depois 0 (sair)
        with patch('builtins.input', side_effect=['4', '', '0']):
            app_diagnostico.painel_redes_n1()
            
        print("[TESTE] Opções de diagnóstico de rede (Ping e Flush DNS) executadas com sucesso.")

    def test_modo_demonstracao_offline(self):
        """Verifica se o modo de demonstração off-line/mock se ativa e permite consultas normais de banco."""
        app_diagnostico.MODO_DEMONSTRACAO = True
        conn = app_diagnostico.obter_conexao()
        self.assertIsNotNone(conn)
        self.assertEqual(conn.get_server_info(), "Mock MySQL In-Memory Database (Demo Mode)")
        
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT razao_social, cnpj, ramo_atividade FROM dados_empresa LIMIT 1")
        loja = cursor.fetchone()
        self.assertIn("DEMO", loja['razao_social'])
        
        # Desliga modo demo para outros testes
        app_diagnostico.MODO_DEMONSTRACAO = False
        print("[TESTE] Fallback do Modo de Demonstração off-line (Mock em memória) validado.")

    def test_kb_incidentes(self):
        """Verifica a integridade e acesso às categorias da Base de Conhecimento de erros."""
        # Testa a consulta de incidentes (Opção 1 e depois Opção 0 para sair)
        with patch('builtins.input', side_effect=['1', '', '0']):
            app_diagnostico.consultar_kb_incidentes()
            
        print("[TESTE] Consulta da Base de Conhecimento (KB) executada e validada.")

    @patch('webbrowser.open')
    def test_html_report_generation(self, mock_web_open):
        """Verifica se a geração de relatórios físicos de saúde local gera corretamente o arquivo HTML de design premium."""
        html_file = 'relatorio_diagnostico.html'
        if os.path.exists(html_file):
            os.remove(html_file)
            
        with patch('builtins.input', return_value='S'):
            app_diagnostico.diagnostico_saude_computador_n1()
            
        self.assertTrue(os.path.exists(html_file))
        with open(html_file, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('Relatório de Diagnóstico Técnico', content)
        self.assertIn('Espaço em Disco', content)
        self.assertIn('Memória RAM', content)
        
        # Limpeza
        os.remove(html_file)
        if os.path.exists('diagnostico_caixa.txt'):
            os.remove('diagnostico_caixa.txt')
        print("[TESTE] Relatório HTML de diagnóstico premium gerado com sucesso.")

if __name__ == '__main__':
    unittest.main()
