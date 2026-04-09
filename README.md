# App Streamlit – Crítica de Pedidos (CSV)

Este projeto cria um painel em **Streamlit** para analisar o relatório diário de crítica de pedidos (CSV).

## ✅ O que já vem pronto
- Leitura do CSV (padrão **;** e encoding **ISO-8859-1**, mas tenta outros se precisar)
- **Filtros** no menu lateral: PDV, nome, operação, status, GV, período, produto e código de crítica
- **Páginas**:
  - **Crítica**: tabela completa (linhas do relatório) + download do CSV filtrado
  - **Município/UNB**: resumo por Município/UNB/Origem (usa a melhor coluna disponível)
  - **Clientes**: resumo por cliente
  - **Pedidos Duplicados**: detecção por (Cod. PDV, Pedido, Data Pedido)
  - **Produto**: resumo por produto/SKU
  - **RN**: resumo por Setor/RN/GV (usa a melhor coluna disponível)
- KPIs no topo (Clientes, Pedidos, Linhas, Volume, Valor, % com crítica)

> Importante: cada empresa tem um layout de CSV diferente. O código foi feito para ser **tolerante**: ele procura colunas “equivalentes” e se adapta. Depois você pode ir “afinando” as regras.

---

## 1) Estrutura de pastas sugerida
```
critica_app/
  app.py
  utils.py
  requirements.txt
  .streamlit/
    secrets.toml
  data/
    Critica.csv
```

## 2) Como rodar localmente
### Windows (PowerShell)
```powershell
cd critica_app
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

### Linux
```bash
cd critica_app
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

---

## 3) Apontar para o CSV do servidor
Você pode fazer de 2 formas:

### Opção A) Pelo campo “Caminho do CSV” na sidebar
Ex: `C:\Relatorios\Critica.csv`

### Opção B) Via `.streamlit/secrets.toml`
Crie o arquivo `.streamlit/secrets.toml`:
```toml
csv_path = "C:/Relatorios/Critica.csv"
```

---

## 4) Atualização diária do CSV
Se o arquivo é sobrescrito todo dia (mesmo nome), basta manter o caminho fixo.
Se quiser “forçar” reload sem reiniciar, use:
- menu do Streamlit (⋮) → **Clear cache**

---

## 5) Próximos upgrades (que eu posso fazer contigo)
- “Mapa de críticas” (código → descrição)
- Regras de “bonificação”, “buffer”, “palete”, “mix”, etc. igual ao seu print
- Exportar planilhas por tela
- Tema visual igual ao print (cards com ícones, cabeçalho, etc.)
- Leitura de múltiplos CSVs por data (pasta com arquivos)
