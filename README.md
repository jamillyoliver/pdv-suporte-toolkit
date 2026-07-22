# PDV Database Diagnostic Toolkit - Suporte Avançado de TI 🛠️🏪

Este repositório contém uma ferramenta prática de diagnóstico, suporte e administração de banco de dados para sistemas de Ponto de Venda (PDV) e Automação Comercial. 

O projeto foi estruturado simulando a **segregação de funções e governança de acessos (ITIL/Segurança)** de uma grande empresa de tecnologia comercial, sendo dividido em três perfis técnicos: **N1 (Operacional)**, **N2 (Técnico/Fiscal)** e **N3 (Administrador/DBA)**.

---

## 🚪 Credenciais Padrão de Simulação (Login)

Ao iniciar a aplicação, você passará pela tela de autenticação. Use as seguintes credenciais para testar cada perfil:

| Nível de Acesso | Tipo de Conta | Senha Padrão | Escopo de Ação Comercial |
| :--- | :--- | :--- | :--- |
| **N1** | Suporte Operacional e Instalação | `123` | Instalação, troca de conexões COM, spooler e testes físicos. |
| **N2** | Suporte Técnico e Fiscal | `suporte2` | Auditoria de produtos (EAN), ajustes de estoque e notas fiscais. |
| **N3** | Administrador de Banco (DBA) | `admin3` | Limpeza de logs, reconstrução de índices, backups e SQL direto. |

---

## 🏗️ Arquitetura das Tabelas (Modelagem Relacional)

Abaixo está a modelagem relacional (Engine InnoDB) que suporta os três níveis de diagnóstico:

```mermaid
erDiagram
    CATEGORIAS {
        int id PK
        varchar nome "Único"
    }
    PRODUTOS {
        int id PK
        varchar codigo_barras "UK, Indexado"
        varchar nome
        decimal preco
        varchar ncm "Aceita Nulo"
        int categoria_id FK
        enum status "'Ativo', 'Inativo'"
    }
    ESTOQUE_PDV {
        int id PK
        int produto_id FK "Único"
        int quantidade
        varchar localizacao
        timestamp ultima_atualizacao
    }
    VENDAS_PDV {
        int id PK
        varchar numero_cupom "Único"
        decimal total
        varchar chave_acesso "Único"
        enum status "'Transmitida', 'Contingencia', 'Rejeitada'"
        varchar motivo_rejeicao "Mensagem SEFAZ"
        timestamp data_venda
    }
    FLUXO_CAIXA {
        int id PK
        varchar operador_nome
        enum tipo "'Abertura', 'Venda', 'Sangria', 'Suprimento'"
        decimal valor
        timestamp data_hora
    }
    STATUS_PERIFERICOS {
        int id PK
        varchar equipamento
        varchar modelo
        varchar porta_conexao
        enum status "'Online', 'Offline', 'Alerta'"
        varchar detalhes_erro
        timestamp ultima_checagem
    }

    CATEGORIAS ||--o{ PRODUTOS : "possui"
    PRODUTOS ||--|| ESTOQUE_PDV : "tem estoque em"
```

---

## 🛠️ Detalhamento de Menus e Recursos por Nível (N0 a N4)

### 0. Perfil N0: Central de Autoatendimento do Caixa (FAQ & Chatbot) 💻
Portal web interativo e responsivo (`portal_autoatendimento.html`) desenhado para operadores de caixa resolverem pequenos incidentes sem acionar o suporte técnico.
* **Tutoriais Visuais por Abas:** Guias dinâmicos para problemas físicos (troca de bobina Elgin i9, portas USB do PIN Pad Gertec, atrito na balança Toledo).
* **Assistente Virtual (Chatbot):** Chatbot em JS que responde na hora a dúvidas frequentes.
* **Escalonamento Automático:** Formulário de chamado que envia dados de triagem para a fila N1.
* **Abertura Integrada:** Acessível diretamente pelo menu inicial da aplicação (inicia o navegador padrão).

### 1. Perfil N1: Suporte Operacional e Instalação 🖨️
Focado em triagem rápida de check-out parado, conexões físicas e rede local.
* **Consulta Geral de Cadastros:** Visualiza de forma limpa a lista de produtos da loja.
* **Diagnóstico de Periféricos:** Valida conexões nas portas COM virtuais da impressora Elgin, balança Toledo e leitor TEF.
* **Reiniciar Spooler de Impressão:** Executa comandos administrativos do Windows (`sc query Spooler` e restarts) para liberar fila travada.
* **Reset de Senha de Operador:** Reseta esquecimentos de senhas dos operadores Lucas e Ana para o valor padrão `1234` no banco.
* **Diagnóstico de Saúde Local (Hard Skills):** Monitora ativamente espaço em disco (`shutil`), memória RAM física (`wmic`) e resolução de nomes de domínio DNS externa para a SEFAZ. Gera e abre no navegador um relatório visual completo em HTML (`relatorio_diagnostico.html`) e um arquivo técnico `diagnostico_caixa.txt`.
* **Painel de Manutenção de Redes:** Permite realizar testes ativos de Ping local e externo (8.8.8.8) e ações de correção de IP/rede (`ipconfig /release & /renew` e `flushdns`).

### 2. Perfil N2: Suporte Técnico e Fiscal 📊
Focado na análise fiscal de faturamento, conciliação e logs de auditoria técnica.
* **Auditoria de Código de Barras (EAN):** Realiza validação de NCM ausente, status inativo e estoque negativo.
* **Ajuste Emergencial de Estoque:** Correção manual rápida de saldos para liberação de vendas.
* **Monitoramento Fiscal NFC-e:** Identifica notas em contingência e rejeitadas e força retransmissão.
* **Logs de Auditoria (Troubleshooting):** Permite ler as últimas 30 linhas do arquivo de log técnico `audit_suporte.log`.

### 3. Perfil N3: Administrador e Engenharia de Banco (DBA) 🗄️
Focado na infraestrutura local do banco de dados, governança, segurança e mitigação de desastres.
* **Reset Seguro da Base:** Recria a base MySQL, mas bloqueia o reset caso existam cupons fiscais locais **não sincronizados** com a SEFAZ, prevenindo perda de faturamento.
* **Desfragmentação de Índices:** Recria o índice físico `idx_codigo_barras` da tabela de produtos.
* **Backup de Contingência (DUMP):** Exporta todas as estruturas e registros para `backup_pdv_suporte.sql`.
* **Console SQL Seguro:** Executa comandos SQL diretos bloqueando de forma segura instruções `UPDATE`/`DELETE` sem `WHERE`.
* **Acionar Suporte Externo (N4):** Permite escalonar chamados físicos para fabricantes parceiros (Elgin, Toledo, Gertec) salvando um arquivo JSON com o ticket do chamado (`chamado_n4_<fabricante>.json`).

### 4. Modo de Demonstração Offline (Fallback Sem Banco) 🔌
Caso a conexão MySQL local falhe, a ferramenta entra em modo mock de memória (classes `MockConexao` e `MockCursor`), permitindo executar todas as rotinas, cadastros, resets e auditorias sem necessidade de um servidor MySQL ativo.

### 5. Base de Conhecimento de Incidentes (ITIL - KB) 📚
Disponibiliza manuais passo-a-passo detalhando as causas prováveis e resoluções sugeridas para os incidentes comuns de hardware e software do caixa, divididos especificamente por atribuição N1, N2 e N3.

---

## 🚀 Como Executar o Projeto Passo a Passo

### Passo 1: Navegar até a pasta do projeto
```bash
cd pdv_suporte_toolkit
```

### Passo 2: Instalar as Dependências do Python
```bash
pip install -r requirements.txt
```

### Passo 3: Inicializar a Aplicação
```bash
python app_diagnostico.py
```
*(Se for a primeira execução, acesse como **N3** com a senha `admin3` e selecione a **Opção 1** para criar e popular o banco automaticamente no MySQL).*

---

*Projeto desenvolvido para demonstração prática de competências completas em Python CLI (menus, modularidade, IO de arquivos), Banco de Dados Relacional MySQL (queries complexas, DDL/DML, backup DUMP, otimização de índices), Integração Comercial (ESC/POS, TEF/CliSiTef) e regras fiscais (NFC-e/SEFAZ).*
