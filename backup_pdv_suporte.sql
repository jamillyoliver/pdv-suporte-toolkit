-- =====================================================
-- BACKUP DUMP DE SEGURANÇA - PDV SUPORTE TOOLKIT
-- Data de Geração: 2026-07-21 16:56:03
-- =====================================================

CREATE DATABASE IF NOT EXISTS pdv_suporte_db;
USE pdv_suporte_db;

-- Dump de dados da tabela `categorias`
INSERT INTO `categorias` (`id`, `nome`) VALUES (3, 'Alimentos');
INSERT INTO `categorias` (`id`, `nome`) VALUES (1, 'Bebidas');
INSERT INTO `categorias` (`id`, `nome`) VALUES (2, 'Higiene Pessoal');
INSERT INTO `categorias` (`id`, `nome`) VALUES (4, 'Limpeza');

-- Dump de dados da tabela `produtos`
INSERT INTO `produtos` (`id`, `codigo_barras`, `nome`, `preco`, `ncm`, `categoria_id`, `status`) VALUES (1, '7891000100011', 'Coca-Cola Lata 350ml', '4.50', '22021000', 1, 'Ativo');
INSERT INTO `produtos` (`id`, `codigo_barras`, `nome`, `preco`, `ncm`, `categoria_id`, `status`) VALUES (2, '7892000200022', 'Sabonete Dove Original 90g', '3.20', NULL, 2, 'Ativo');
INSERT INTO `produtos` (`id`, `codigo_barras`, `nome`, `preco`, `ncm`, `categoria_id`, `status`) VALUES (3, '7893000300033', 'Arroz Integral Tio Urbano 1kg', '8.90', '10063021', 3, 'Inativo');
INSERT INTO `produtos` (`id`, `codigo_barras`, `nome`, `preco`, `ncm`, `categoria_id`, `status`) VALUES (4, '7894000400044', 'Detergente Ypê Neutro 500ml', '2.15', '34022000', 4, 'Ativo');
INSERT INTO `produtos` (`id`, `codigo_barras`, `nome`, `preco`, `ncm`, `categoria_id`, `status`) VALUES (5, '7895000500055', 'Chocolate Barra Lacta 90g', '7.99', '18063210', 3, 'Ativo');

-- Dump de dados da tabela `estoque_pdv`
INSERT INTO `estoque_pdv` (`id`, `produto_id`, `quantidade`, `localizacao`, `ultima_atualizacao`) VALUES (1, 1, 150, 'Corredor A - Prateleira 2', '2026-07-21 16:38:34');
INSERT INTO `estoque_pdv` (`id`, `produto_id`, `quantidade`, `localizacao`, `ultima_atualizacao`) VALUES (2, 2, 45, 'Corredor B - Prateleira 1', '2026-07-21 16:38:34');
INSERT INTO `estoque_pdv` (`id`, `produto_id`, `quantidade`, `localizacao`, `ultima_atualizacao`) VALUES (3, 3, 20, 'Deposito Central', '2026-07-21 16:38:34');
INSERT INTO `estoque_pdv` (`id`, `produto_id`, `quantidade`, `localizacao`, `ultima_atualizacao`) VALUES (4, 4, -12, 'Corredor D - Prateleira 3', '2026-07-21 16:38:34');
INSERT INTO `estoque_pdv` (`id`, `produto_id`, `quantidade`, `localizacao`, `ultima_atualizacao`) VALUES (5, 5, 0, 'Corredor C - Prateleira 5', '2026-07-21 16:38:34');

-- Dump de dados da tabela `vendas_pdv`
INSERT INTO `vendas_pdv` (`id`, `numero_cupom`, `total`, `chave_acesso`, `status`, `motivo_rejeicao`, `data_venda`) VALUES (1, '000101', '52.40', '35260712345678901234550010000001011987654321', 'Transmitida', NULL, '2026-07-21 09:15:00');
INSERT INTO `vendas_pdv` (`id`, `numero_cupom`, `total`, `chave_acesso`, `status`, `motivo_rejeicao`, `data_venda`) VALUES (2, '000102', '89.90', '35260712345678901234550010000001021987654322', 'Contingencia', NULL, '2026-07-21 10:30:00');
INSERT INTO `vendas_pdv` (`id`, `numero_cupom`, `total`, `chave_acesso`, `status`, `motivo_rejeicao`, `data_venda`) VALUES (3, '000103', '15.60', '35260712345678901234550010000001031987654323', 'Rejeitada', 'Rejeição 610: Código de Regime Tributário do Emitente inválido', '2026-07-21 11:45:00');
INSERT INTO `vendas_pdv` (`id`, `numero_cupom`, `total`, `chave_acesso`, `status`, `motivo_rejeicao`, `data_venda`) VALUES (4, '000104', '120.00', '35260712345678901234550010000001041987654324', 'Contingencia', NULL, '2026-07-21 13:00:00');
INSERT INTO `vendas_pdv` (`id`, `numero_cupom`, `total`, `chave_acesso`, `status`, `motivo_rejeicao`, `data_venda`) VALUES (5, '000105', '7.99', '35260712345678901234550010000001051987654325', 'Rejeitada', 'Rejeição 539: Duplicidade de NFC-e com diferença na Chave de Acesso', '2026-07-21 14:15:00');

-- Dump de dados da tabela `fluxo_caixa`
INSERT INTO `fluxo_caixa` (`id`, `operador_nome`, `tipo`, `valor`, `data_hora`) VALUES (1, 'Lucas', 'Abertura', '100.00', '2026-07-21 08:00:00');
INSERT INTO `fluxo_caixa` (`id`, `operador_nome`, `tipo`, `valor`, `data_hora`) VALUES (2, 'Lucas', 'Venda', '50.00', '2026-07-21 08:30:00');
INSERT INTO `fluxo_caixa` (`id`, `operador_nome`, `tipo`, `valor`, `data_hora`) VALUES (3, 'Lucas', 'Suprimento', '30.00', '2026-07-21 09:00:00');
INSERT INTO `fluxo_caixa` (`id`, `operador_nome`, `tipo`, `valor`, `data_hora`) VALUES (4, 'Lucas', 'Sangria', '120.00', '2026-07-21 11:30:00');
INSERT INTO `fluxo_caixa` (`id`, `operador_nome`, `tipo`, `valor`, `data_hora`) VALUES (5, 'Lucas', 'Venda', '85.00', '2026-07-21 12:00:00');
INSERT INTO `fluxo_caixa` (`id`, `operador_nome`, `tipo`, `valor`, `data_hora`) VALUES (6, 'Ana', 'Abertura', '50.00', '2026-07-21 13:00:00');
INSERT INTO `fluxo_caixa` (`id`, `operador_nome`, `tipo`, `valor`, `data_hora`) VALUES (7, 'Ana', 'Venda', '120.00', '2026-07-21 14:30:00');
INSERT INTO `fluxo_caixa` (`id`, `operador_nome`, `tipo`, `valor`, `data_hora`) VALUES (8, 'Ana', 'Sangria', '100.00', '2026-07-21 17:00:00');

-- Dump de dados da tabela `status_perifericos`
INSERT INTO `status_perifericos` (`id`, `equipamento`, `modelo`, `porta_conexao`, `status`, `detalhes_erro`, `ultima_checagem`) VALUES (1, 'Impressora Térmica', 'Elgin I9', 'COM3 (Virtual USB)', 'Online', NULL, '2026-07-21 16:39:02');
INSERT INTO `status_perifericos` (`id`, `equipamento`, `modelo`, `porta_conexao`, `status`, `detalhes_erro`, `ultima_checagem`) VALUES (2, 'PIN Pad TEF', 'Gertec PPC930', 'USB COM4', 'Online', NULL, '2026-07-21 16:44:16');
INSERT INTO `status_perifericos` (`id`, `equipamento`, `modelo`, `porta_conexao`, `status`, `detalhes_erro`, `ultima_checagem`) VALUES (3, 'Gerenciador TEF Padrão', 'CliSiTef Local', 'IP Local (Porta 4321)', 'Online', NULL, '2026-07-21 16:39:04');
INSERT INTO `status_perifericos` (`id`, `equipamento`, `modelo`, `porta_conexao`, `status`, `detalhes_erro`, `ultima_checagem`) VALUES (4, 'Balança de Check-out', 'Toledo Prix 3 Fit', 'COM1', 'Online', NULL, '2026-07-21 16:38:34');

