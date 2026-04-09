import streamlit as st
import pandas as pd
import os
from utils import (
    load_data, parse_br_number, apply_filters, kpi_cards,
    group_summary, find_duplicates, safe_col
)

st.set_page_config(
    page_title="Crítica de Pedidos",
    page_icon="🍺",
    layout="wide",
)

st.markdown("""
<style>
.block-container { padding-top: 4.5rem; }

.kpi-card {
  background: #0b2b5b0f;
  border: 1px solid #0b2b5b1f;
  border-radius: 14px;
  padding: 12px 14px;
  box-shadow: 0 6px 16px rgba(0,0,0,.06);
  height: 100%;
  min-height: 135px;
  margin-bottom: 20px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.kpi-title { 
  font-size: 0.8rem; 
  font-weight: 600;
  opacity: .75;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.kpi-value {
  font-size: 1.7rem;
  font-weight: 800;
  line-height: 1.1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.kpi-sub {
  font-size: 0.72rem;
  opacity: .70;
  margin-top: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.kpi-mini-wrap { display:flex; gap:6px; margin-top:auto; flex-wrap:nowrap; }
.kpi-mini {
  background: white;
  border: 1px solid rgba(0,0,0,.06);
  border-radius: 8px;
  padding: 8px;
  flex: 1;
  text-align: center;
}
.kpi-mini .t { font-size:.70rem; opacity:.70; font-weight:600; white-space:nowrap; }
.kpi-mini .v { font-size:1.1rem; font-weight:800; margin-top:2px; }

@media (prefers-color-scheme: dark) {
  .kpi-card { background: rgba(14, 45, 92, .35); border-color: rgba(255,255,255,.08); }
  .kpi-mini { background: rgba(255,255,255,.06); border-color: rgba(255,255,255,.10); }
}

/* Escurece sutilmente o tom da tabela e suas linhas alternadas para facilitar leitura */
  --secondary-background-color: rgba(128, 128, 128, 0.80) !important;
  --table-border: 1px solid rgba(128, 128, 128, 0.80) !important;
}

.title-bar {
  background: linear-gradient(135deg, #2b2b2b 0%, #1a1a1a 100%);
  padding: 15px 30px;
  border-radius: 20px;
  border-left: none;
  margin-bottom: 45px;
  color: white;
  display: flex;
  align-items: center;
  justify-content: space-between;
  box-shadow: 0 10px 35px rgba(0,0,0,0.3);
}

.title-content {
  display: flex;
  align-items: center;
  gap: 15px;
}

.title-text {
  font-weight: 800;
  font-size: 1.6rem;
  letter-spacing: -0.5px;
}

.version-badge {
  background: #ffd700;
  border: none;
  padding: 4px 14px;
  border-radius: 50px;
  font-size: 0.75rem;
  color: #333333;
  font-weight: 700;
  width: fit-content;
  white-space: nowrap;
  flex-shrink: 0;
  margin-left: auto;
}

@media (prefers-color-scheme: dark) {
  .title-bar {
    background: linear-gradient(90deg, #12141d 0%, #1e2129 100%);
    color: #f0f0f0;
    border-left-color: #00d2ff;
  }
}
</style>
""", unsafe_allow_html=True)



# --- Sidebar
st.sidebar.title("🍺 Crítica de Pedidos")
page = st.sidebar.radio(
    "Menu",
    ["Crítica", "Município/UNB", "Clientes", "Pedidos Duplicados", "Produto", "RN"],
    index=0,
)

st.sidebar.markdown("---")
st.sidebar.caption("Fonte: relatório .CSV gerado diariamente")

# --- Data source (default local file)
default_path = st.secrets.get("csv_path", "Critica.csv")
csv_path = st.sidebar.text_input("Caminho do CSV", value=default_path)

mtime = os.path.getmtime(csv_path) if os.path.exists(csv_path) else 0
df, meta = load_data(csv_path, mtime=mtime)

if df is None:
    st.error(
        "Não consegui carregar o CSV. Verifique o caminho e o separador/encoding.\n\n"
        f"Detalhe: {meta.get('error','')}"
    )
    st.stop()

# --- Global filters (work for all pages)
st.sidebar.markdown("## 🔎 Filtros")

col_pdv = safe_col(df, ["Cod. PDV", "Cod PDV", "COD_PDV", "PDV"])
col_nome = safe_col(df, ["Nome PDV", "Nome Cliente", "Cliente", "NOME_PDV"])
col_data = safe_col(df, ["Data Pedido", "Data", "DATA_PEDIDO"])
col_oper = safe_col(df, ["Operacao", "Operação", "OPERACAO"])
col_status = safe_col(df, ["Status Pedido", "Status", "STATUS_PEDIDO"])
col_gv = safe_col(df, ["GV", "Codigo GV", "Cód. GV", "COD_GV"])
col_prod = safe_col(df, ["Produto", "SKU", "Cod Produto", "COD_PRODUTO"])
crit_cols = [c for c in df.columns if str(c).lower().startswith("critica")]

filters = {}

# PDV filter
if col_pdv:
    filters["pdv"] = st.sidebar.text_input("Cod. PDV", value="")
else:
    st.sidebar.info("Coluna 'Cod. PDV' não encontrada (filtro desativado).")

# Nome
if col_nome:
    filters["nome"] = st.sidebar.text_input("Nome Cliente (contém)", value="")

# Operação
if col_oper:
    ops = sorted(df[col_oper].dropna().astype(str).unique().tolist())
    filters["operacao"] = st.sidebar.multiselect("Operação", options=ops, default=ops)

# Status
if col_status:
    sts = sorted(df[col_status].dropna().astype(str).unique().tolist())
    filters["status"] = st.sidebar.multiselect("Status Pedido", options=sts, default=sts)

# GV
if col_gv:
    gvs = sorted(df[col_gv].dropna().astype(str).unique().tolist())
    filters["gv"] = st.sidebar.multiselect("GV", options=gvs, default=gvs)

# Data range
if col_data:
    dts = pd.to_datetime(df[col_data], errors="coerce")
    dmin, dmax = dts.min(), dts.max()
    if pd.notna(dmin) and pd.notna(dmax):
        start, end = st.sidebar.date_input(
            "Período",
            value=(dmin.date(), dmax.date()),
            min_value=dmin.date(),
            max_value=dmax.date(),
        )
        filters["date_range"] = (pd.Timestamp(start), pd.Timestamp(end) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1))

# Produto
if col_prod:
    prod_search = st.sidebar.text_input("Produto/SKU (contém)", value="")
    filters["produto_search"] = prod_search

# Critica code
if crit_cols:
    # collect codes (non-empty)
    codes = pd.unique(
        pd.concat([df[c].astype(str).str.strip() for c in crit_cols], axis=0)
            .replace("nan", "")
            .loc[lambda s: s.ne("")]
    )
    codes = sorted([c for c in codes if c])
    selected = st.sidebar.multiselect("Crítica (código)", options=codes, default=codes)
    filters["criticas"] = selected

# Apply filters
fdf = apply_filters(df, filters, col_pdv, col_nome, col_oper, col_status, col_gv, col_data, col_prod, crit_cols)

# --- Header
st.markdown("""
<div class="title-bar">
    <div class="title-content">
        <span style="font-size: 2.2rem;">🍺</span>
        <div class="title-text">Crítica de Pedidos Brapira</div>
    </div>
    <div class="version-badge">v1.0 • Fulvio Tchola pra caralho</div>
</div>
""", unsafe_allow_html=True)

kpi_cards(fdf, df, col_pdv=col_pdv, col_nome=col_nome, col_prod=col_prod)

# Mostra data de modificação no canto direito abaixo dos cards
if mtime > 0:
    import datetime
    dt_str = datetime.datetime.fromtimestamp(mtime).strftime('%d/%m/%Y %H:%M:%S')
    st.markdown(f"<div style='text-align: right; font-size: 0.8rem; opacity: 0.6; margin-top: -10px;'>🕒 Última atualização do arquivo: {dt_str}</div>", unsafe_allow_html=True)

# --- Pages
if page == "Crítica":
    st.subheader("Dados dos pedidos (linhas do relatório)")
    st.caption(f"{len(fdf):,} registros filtrados | {len(df):,} total")
    cols_to_hide = [c for c in ["UNB", "UNB Origem"] if c in fdf.columns]
    st.dataframe(fdf.drop(columns=cols_to_hide), use_container_width=True, height=520)

    st.download_button(
        "⬇️ Baixar CSV filtrado",
        data=fdf.to_csv(index=False, sep=";").encode("utf-8"),
        file_name="critica_filtrada.csv",
        mime="text/csv",
    )

elif page == "Município/UNB":
    # no 'Município' in some reports; default to UNB Origem or UNB
    dim = safe_col(df, ["MUNICIPIO", "Municipio", "Município", "UNB Origem", "UNB", "Origem Pedido"])
    if not dim:
        st.warning("Não encontrei coluna de Município/UNB/Origem para resumir.")
    else:
        st.subheader(f"Resumo por {dim}")
        summary = group_summary(fdf, dim=dim, col_pdv=col_pdv, col_prod=col_prod)
        st.dataframe(summary, use_container_width=True, height=520)

elif page == "Clientes":
    if not (col_pdv and col_nome):
        st.warning("Para esta tela, preciso das colunas 'Cod. PDV' e 'Nome PDV' (ou equivalente).")
    else:
        st.subheader("Resumo de clientes")
        summary = group_summary(fdf, dim=[col_pdv, col_nome], col_pdv=col_pdv, col_prod=col_prod)
        st.dataframe(summary, use_container_width=True, height=520)

elif page == "Pedidos Duplicados":
    st.subheader("Detecção de pedidos duplicados")
    dups, det = find_duplicates(fdf, keys=[c for c in [col_pdv, "Pedido", col_data] if c and c in fdf.columns])
    c1, c2, c3 = st.columns(3)
    c1.metric("Clientes duplicados", int(dups["clientes_duplicados"]))
    c2.metric("Pedidos duplicados", int(dups["pedidos_duplicados"]))
    c3.metric("Total linhas (duplicadas)", int(dups["linhas_duplicadas"]))

    st.markdown("#### Resumo por cliente duplicado")
    st.dataframe(dups["resumo_cliente"], use_container_width=True, height=240)

    st.markdown("#### Detalhamento das linhas duplicadas")
    st.dataframe(det, use_container_width=True, height=520)

elif page == "Produto":
    if not col_prod:
        st.warning("Não encontrei coluna de Produto/SKU.")
    else:
        st.subheader("Resumo por produto/SKU")
        summary = group_summary(fdf, dim=col_prod, col_pdv=col_pdv, col_prod=col_prod)
        st.dataframe(summary, use_container_width=True, height=520)

elif page == "RN":
    # RN normalmente vira 'Setor' (no seu CSV existe)
    dim = safe_col(df, ["RN", "Setor", "Setor RN", "Codigo RN", "Codigo GV"])
    if not dim:
        st.warning("Não encontrei coluna de RN/Setor/GV para resumir.")
    else:
        st.subheader(f"Resumo por {dim}")
        summary = group_summary(fdf, dim=dim, col_pdv=col_pdv, col_prod=col_prod)
        st.dataframe(summary, use_container_width=True, height=520)

st.sidebar.markdown("---")
st.sidebar.caption(f"Arquivo carregado: {meta.get('filename','')} | Linhas: {meta.get('rows','-')}")