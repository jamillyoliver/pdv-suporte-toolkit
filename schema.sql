-- =====================================================================
-- SCRIPT DE CRIAÇÃO DO BANCO DE DADOS E TABELAS (schema.sql)
-- Focado em diagnóstico de suporte para PDV, Fiscal, Hardware e Emitente
-- =====================================================================

-- 1. Criação do Banco de Dados
CREATE DATABASE IF NOT EXISTS pdv_suporte_db
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE pdv_suporte_db;

-- 2. Tabela Local de Dados da Empresa (Identificação do Banco do Cliente)
-- Permite ao analista de suporte identificar qual cliente ele está atendendo ao acessar o banco local
CREATE TABLE IF NOT EXISTS dados_empresa (
    id INT AUTO_INCREMENT PRIMARY KEY,
    razao_social VARCHAR(150) NOT NULL,
    nome_fantasia VARCHAR(100) NOT NULL,
    cnpj VARCHAR(18) NOT NULL UNIQUE,
    inscricao_estadual VARCHAR(15) DEFAULT NULL,
    ramo_atividade VARCHAR(50) NOT NULL,
    cidade VARCHAR(50) DEFAULT 'João Pessoa',
    uf VARCHAR(2) DEFAULT 'PB'
) ENGINE=InnoDB;

-- 3. Tabela de Categorias
CREATE TABLE IF NOT EXISTS categorias (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(100) NOT NULL UNIQUE
) ENGINE=InnoDB;

-- 4. Tabela de Produtos (com campo NCM e código de barras indexado para PDV)
CREATE TABLE IF NOT EXISTS produtos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    codigo_barras VARCHAR(14) NOT NULL UNIQUE,
    nome VARCHAR(150) NOT NULL,
    preco DECIMAL(10, 2) NOT NULL,
    ncm VARCHAR(8) DEFAULT NULL, -- Campo NCM (Nomenclatura Comum do Mercosul)
    categoria_id INT,
    status ENUM('Ativo', 'Inativo') DEFAULT 'Ativo' NOT NULL,
    FOREIGN KEY (categoria_id) REFERENCES categorias(id) ON DELETE SET NULL,
    INDEX idx_codigo_barras (codigo_barras)
) ENGINE=InnoDB;

-- 5. Tabela de Estoque (relacionamento 1:1 com produtos)
CREATE TABLE IF NOT EXISTS estoque_pdv (
    id INT AUTO_INCREMENT PRIMARY KEY,
    produto_id INT UNIQUE NOT NULL,
    quantidade INT NOT NULL DEFAULT 0,
    localizacao VARCHAR(50) DEFAULT 'Geral',
    ultima_atualizacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (produto_id) REFERENCES produtos(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 6. Tabela de Vendas e Cupons Fiscais (NFC-e / SAT)
CREATE TABLE IF NOT EXISTS vendas_pdv (
    id INT AUTO_INCREMENT PRIMARY KEY,
    numero_cupom VARCHAR(10) NOT NULL UNIQUE,
    total DECIMAL(10, 2) NOT NULL,
    chave_acesso VARCHAR(44) NOT NULL UNIQUE,
    status ENUM('Transmitida', 'Contingencia', 'Rejeitada') DEFAULT 'Transmitida' NOT NULL,
    motivo_rejeicao VARCHAR(250) DEFAULT NULL,
    sincronizado TINYINT(1) DEFAULT 0 NOT NULL,
    data_venda TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 7. Tabela de Fluxo de Caixa (Sangrias, Suprimentos e Movimentação Financeira)
CREATE TABLE IF NOT EXISTS fluxo_caixa (
    id INT AUTO_INCREMENT PRIMARY KEY,
    operador_nome VARCHAR(100) NOT NULL,
    tipo ENUM('Abertura', 'Venda', 'Sangria', 'Suprimento') NOT NULL,
    valor DECIMAL(10, 2) NOT NULL,
    data_hora TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 8. Tabela de Status de Periféricos (Hardware do PDV / Check-out)
CREATE TABLE IF NOT EXISTS status_perifericos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    equipamento VARCHAR(100) NOT NULL,
    modelo VARCHAR(100) NOT NULL,
    porta_conexao VARCHAR(50) NOT NULL,
    tipo ENUM('Hardware', 'Software') NOT NULL DEFAULT 'Hardware',
    status ENUM('Online', 'Offline', 'Alerta') NOT NULL,
    detalhes_erro VARCHAR(250) DEFAULT NULL,
    ultima_checagem TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 9. Tabela de Operadores de Caixa (Usuários do sistema do PDV)
CREATE TABLE IF NOT EXISTS operadores_caixa (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(100) NOT NULL,
    login VARCHAR(50) NOT NULL UNIQUE,
    senha_hash VARCHAR(64) NOT NULL, -- Senha criptografada em SHA-256
    status ENUM('Ativo', 'Bloqueado') DEFAULT 'Ativo' NOT NULL
) ENGINE=InnoDB;




-- =====================================================================
-- INSERÇÃO DE DADOS DE SIMULAÇÃO DE SUPORTE
-- Cada registro foi planejado para simular um erro clássico de PDV
-- =====================================================================

-- Inserindo dados da empresa local (Por padrão: Posto da Maria)
-- NOTA: O técnico pode rodar o UPDATE (comentado abaixo) para simular o banco da Boutique da Julia
INSERT INTO dados_empresa (id, razao_social, nome_fantasia, cnpj, inscricao_estadual, ramo_atividade) VALUES
(1, 'Maria Auto Posto de Combustíveis Ltda', 'Posto da Maria', '12.345.678/0001-90', '109876543', 'Posto de Gasolina');

-- [COMANDO DE SIMULAÇÃO DE OUTRA LOJA]:
-- Para alternar o banco local para a Boutique da Julia, execute no console SQL:
-- UPDATE dados_empresa SET razao_social = 'Julia Confecções & Varejo Ltda', nome_fantasia = 'Boutique da Julia', cnpj = '98.765.432/0001-21', ramo_atividade = 'Boutique / Vestuário' WHERE id = 1;

-- Inserindo categorias
INSERT INTO categorias (nome) VALUES 
('Bebidas'),
('Higiene Pessoal'),
('Alimentos'),
('Limpeza');

-- Inserindo produtos
INSERT INTO produtos (id, codigo_barras, nome, preco, ncm, categoria_id, status) VALUES
(1, '7891000100011', 'Coca-Cola Lata 350ml', 4.50, '22021000', 1, 'Ativo'),
(2, '7892000200022', 'Sabonete Dove Original 90g', 3.20, NULL, 2, 'Ativo'),
(3, '7893000300033', 'Arroz Integral Tio Urbano 1kg', 8.90, '10063021', 3, 'Inativo'),
(4, '7894000400044', 'Detergente Ypê Neutro 500ml', 2.15, '34022000', 4, 'Ativo'),
(5, '7895000500055', 'Chocolate Barra Lacta 90g', 7.99, '18063210', 3, 'Ativo');

-- Inserindo estoque correspondente aos produtos
INSERT INTO estoque_pdv (produto_id, quantidade, localizacao) VALUES
(1, 150, 'Corredor A - Prateleira 2'),
(2, 45,  'Corredor B - Prateleira 1'),
(3, 20,  'Deposito Central'),
(4, -12, 'Corredor D - Prateleira 3'),
(5, 0,   'Corredor C - Prateleira 5');

-- Inserindo cupons fiscais (Vendas) para simular o módulo de auditoria de NFC-e
INSERT INTO vendas_pdv (numero_cupom, total, chave_acesso, status, motivo_rejeicao, sincronizado, data_venda) VALUES
('000101', 52.40,  '35260712345678901234550010000001011987654321', 'Transmitida', NULL, 1, '2026-07-21 09:15:00'),
('000102', 89.90,  '35260712345678901234550010000001021987654322', 'Contingencia', NULL, 0, '2026-07-21 10:30:00'),
('000103', 15.60,  '35260712345678901234550010000001031987654323', 'Rejeitada', 'Rejeição 610: Código de Regime Tributário do Emitente inválido', 0, '2026-07-21 11:45:00'),
('000104', 120.00, '35260712345678901234550010000001041987654324', 'Contingencia', NULL, 0, '2026-07-21 13:00:00'),
('000105', 7.99,   '35260712345678901234550010000001051987654325', 'Rejeitada', 'Rejeição 539: Duplicidade de NFC-e com diferença na Chave de Acesso', 0, '2026-07-21 14:15:00');

-- Inserindo registros de fluxo de caixa para simular auditoria de quebras de caixa
INSERT INTO fluxo_caixa (operador_nome, tipo, valor, data_hora) VALUES
('Lucas', 'Abertura', 100.00, '2026-07-21 08:00:00'),
('Lucas', 'Venda', 50.00, '2026-07-21 08:30:00'),
('Lucas', 'Suprimento', 30.00, '2026-07-21 09:00:00'),
('Lucas', 'Sangria', 120.00, '2026-07-21 11:30:00'),
('Lucas', 'Venda', 85.00, '2026-07-21 12:00:00'),
('Ana', 'Abertura', 50.00, '2026-07-21 13:00:00'),
('Ana', 'Venda', 120.00, '2026-07-21 14:30:00'),
('Ana', 'Sangria', 100.00, '2026-07-21 17:00:00');

-- Inserindo status de periféricos do caixa para diagnóstico físico
INSERT INTO status_perifericos (equipamento, modelo, porta_conexao, tipo, status, detalhes_erro) VALUES
('Impressora Térmica', 'Elgin I9', 'COM3 (Virtual USB)', 'Hardware', 'Offline', 'Cabo USB desconectado ou serviço do Spooler de impressão travado no Windows.'),
('PIN Pad TEF', 'Gertec PPC930', 'USB COM4', 'Hardware', 'Alerta', 'Dispositivo não responde aos comandos. Handshake falhou (Erro USB Código 43).'),
('Gerenciador TEF Padrão', 'CliSiTef Local', 'IP Local (Porta 4321)', 'Software', 'Offline', 'Serviço do cliente CliSiTef não está ativo. Impossível iniciar pagamento em cartão.'),
('Balança de Check-out', 'Toledo Prix 3 Fit', 'COM1', 'Hardware', 'Online', NULL);

-- Inserindo operadores de caixa iniciais
INSERT INTO operadores_caixa (nome, login, senha_hash, status) VALUES
('Lucas Silva', 'lucas', '5994471abb01112afcc92e9dee7fbc67020d21e27364d1c11e3b187bc76b24f8', 'Ativo'),
('Ana Costa', 'ana', '435cfdd171542f741d4022c0709cd98910014a0f4433de2057778b7bdf01a733', 'Ativo');
