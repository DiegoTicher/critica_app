from __future__ import annotations
import pandas as pd
import streamlit as st
import re
import os
from typing import Dict, Any, List, Optional, Union, Tuple

BR_NUMBER_RE = re.compile(r"^-?\s*[\d\.\,]+$")

def parse_br_number(x):
    """Converte número em formato PT-BR para float (ex: '11.167,71' -> 11167.71)."""
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return None
    s = str(x).strip()
    if s == "" or s.lower() == "nan":
        return None
    # remove thousands separators
    s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None

def safe_col(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    """Retorna a primeira coluna existente no df dentre os candidatos (case-sensitive e case-insensitive)."""
    cols = list(df.columns)
    lower_map = {str(c).lower(): c for c in cols}
    for c in candidates:
        if c in cols:
            return c
        if str(c).lower() in lower_map:
            return lower_map[str(c).lower()]
    return None

@st.cache_data(show_spinner=False)
def load_data(csv_path: str, mtime: float = 0) -> Tuple[Optional[pd.DataFrame], Dict[str, Any]]:
    meta: Dict[str, Any] = {"filename": csv_path}
    try:
        # tenta ; + latin1 (muito comum)
        df = pd.read_csv(csv_path, sep=";", encoding="ISO-8859-1", low_memory=False)
    except Exception as e1:
        try:
            df = pd.read_csv(csv_path, sep=None, engine="python", low_memory=False)
        except Exception as e2:
            meta["error"] = f"{e1} | {e2}"
            return None, meta

    # normaliza espaços no nome das colunas
    df.columns = [str(c).strip() for c in df.columns]

    # converter datas típicas
    for c in df.columns:
        if str(c).lower() in ["data pedido", "data", "data_pedido"]:
            df[c] = pd.to_datetime(df[c], errors="coerce")

    # converter colunas monetárias/volumes típicas (se existirem)
    likely_numeric = [
        "Total Pedido", "Total Cliente", "Volume Pedido", "Volume Total",
        "Peso", "PesoTT", "Peso (KG)", "Volume (HL)"
    ]
    for c in df.columns:
        if c in likely_numeric or any(k.lower() == str(c).lower() for k in likely_numeric):
            df[c] = df[c].map(parse_br_number)

    meta["rows"] = len(df)
    meta["cols"] = len(df.columns)
    return df, meta

@st.cache_data(show_spinner=False)
def load_product_weights(path: str = "data/01.11.csv", mtime: float = 0) -> Dict[str, float]:
    """Carrega pesos dos produtos do arquivo data/01.11.csv."""
    try:
        df_w = pd.read_csv(path, sep=";", encoding="ISO-8859-1", low_memory=False)
        # Código está na primeira coluna, Peso Bruto Kg na 13ª (índice 12)
        # Vamos usar safe_col just in case
        c_code = safe_col(df_w, ["Código", "Codigo", "CÓDIGO", "CODIGO"])
        c_weight = safe_col(df_w, ["Peso Bruto Kg", "Peso Bruto", "PESO BRUTO KG"])
        
        if not c_code or not c_weight:
            # Fallback por índice se os nomes não baterem
            c_code = df_w.columns[0]
            c_weight = df_w.columns[12]

        df_w = df_w[[c_code, c_weight]].dropna()
        df_w[c_code] = df_w[c_code].astype(str).str.strip().str.replace(".0", "", regex=False)
        df_w[c_weight] = df_w[c_weight].map(parse_br_number)
        
        return df_w.set_index(c_code)[c_weight].to_dict()
    except Exception:
        return {}

def _contains_series(s: pd.Series, needle: str) -> pd.Series:
    needle = (needle or "").strip()
    if not needle:
        return pd.Series([True] * len(s), index=s.index)
    return s.astype(str).str.contains(re.escape(needle), case=False, na=False)

def apply_filters(
    df: pd.DataFrame,
    filters: Dict[str, Any],
    col_pdv: Optional[str],
    col_nome: Optional[str],
    col_oper: Optional[str],
    col_status: Optional[str],
    col_gv: Optional[str],
    col_data: Optional[str],
    col_prod: Optional[str],
    crit_cols: List[str],
) -> pd.DataFrame:

    m = pd.Series([True] * len(df), index=df.index)

    # PDV exact / contains
    pdv = (filters.get("pdv") or "").strip()
    if pdv and col_pdv:
        m &= df[col_pdv].astype(str).str.contains(re.escape(pdv), na=False)

    nome = (filters.get("nome") or "").strip()
    if nome and col_nome:
        m &= _contains_series(df[col_nome], nome)

    if col_oper and "operacao" in filters:
        m &= df[col_oper].astype(str).isin([str(x) for x in filters["operacao"]])

    if col_status and "status" in filters:
        m &= df[col_status].astype(str).isin([str(x) for x in filters["status"]])

    if col_gv and "gv" in filters:
        m &= df[col_gv].astype(str).isin([str(x) for x in filters["gv"]])

    if col_data and "date_range" in filters and pd.api.types.is_datetime64_any_dtype(df[col_data]):
        start, end = filters["date_range"]
        m &= df[col_data].between(start, end)

    if col_prod and filters.get("produto_search"):
        m &= _contains_series(df[col_prod], filters["produto_search"])

    if crit_cols and "criticas" in filters:
        selected = set([str(x) for x in filters["criticas"]])
        # mantém linhas que tenham pelo menos 1 crítica selecionada
        crit_m = pd.Series([False] * len(df), index=df.index)
        for c in crit_cols:
            crit_m |= df[c].astype(str).str.strip().isin(selected)
        # se o usuário selecionou "todas", crit_m vira True para qualquer linha com crítica
        # mas também queremos manter linhas SEM crítica se ele não quiser restringir:
        # então só aplicamos o filtro se ele mudou algo (selecionou subset)
        all_codes = set(pd.unique(pd.concat([df[c].astype(str).str.strip() for c in crit_cols]).replace("nan","")))
        all_codes.discard("")
        if selected != all_codes and len(selected) > 0:
            m &= crit_m

    return df.loc[m].copy()

def kpi_cards(fdf: pd.DataFrame, df_all: pd.DataFrame, col_pdv=None, col_nome=None, col_prod=None):
    # Duas linhas de 4 colunas para melhor visualização
    r1_cols = st.columns(4)
    r2_cols = st.columns(4)
    
    c1, c2, c3, c4 = r1_cols
    c5, c6, c7, c8 = r2_cols
    
    # Espaçamento entre as linhas
    st.markdown("<div style='margin-bottom: 10px;'></div>", unsafe_allow_html=True)

    total_clients = fdf[col_pdv].nunique() if col_pdv else None
    total_pedidos = fdf["Pedido"].nunique() if "Pedido" in fdf.columns else None
    total_linhas = len(fdf)
    total_volume = None
    for vcol in ["Volume Pedido", "Volume Total", "Volume (HL)", "VolumeTT"]:
        if vcol in fdf.columns and pd.api.types.is_numeric_dtype(fdf[vcol]):
            total_volume = float(fdf[vcol].fillna(0).sum())
            break
        
    total_valor = None

    # Prioriza "Total Pedido" somando 1x por Pedido (evita duplicidade por item)
    if "Total Pedido" in fdf.columns and pd.api.types.is_numeric_dtype(fdf["Total Pedido"]):
        if "Pedido" in fdf.columns:
            total_valor = float(
                fdf.groupby("Pedido", dropna=False)["Total Pedido"]
                   .max()
                   .fillna(0)
                   .sum()
            )
        else:
            total_valor = float(fdf["Total Pedido"].fillna(0).sum())

    # Se não existir "Total Pedido", tenta "Total Cliente"
    elif "Total Cliente" in fdf.columns and pd.api.types.is_numeric_dtype(fdf["Total Cliente"]):
        if col_pdv and col_pdv in fdf.columns:
            # soma 1 vez por cliente
            total_valor = float(
                fdf.dropna(subset=[col_pdv])
                  .drop_duplicates(subset=[col_pdv])["Total Cliente"]
                  .fillna(0)
                  .sum()
            )
        else:
            total_valor = float(fdf["Total Cliente"].fillna(0).sum())

    total_boni = 0.0
    total_peso_vendido = 0.0
    
    col_oper = safe_col(fdf, ["Operação", "Operacao", "OPERACAO"])
    col_qtd = safe_col(fdf, ["Quantidade", "Qtd", "Qtde", "QTD"])
    col_preco = safe_col(fdf, ["Preco S/ ADF", "Preço S/ ADF", "Preco s/ ADF", "Preço s/ ADF", "PRECO S/ ADF"])
    
    if col_oper and col_qtd and col_preco:
        try:
            m_oper = fdf[col_oper].astype(str).str.strip().str.replace(".0", "", regex=False) == "2"
            fdf_boni = fdf[m_oper]
            if not fdf_boni.empty:
                q = fdf_boni[col_qtd].map(parse_br_number).fillna(0)
                p = fdf_boni[col_preco].map(parse_br_number).fillna(0)
                total_boni = float((q * p).sum())
        except Exception:
            pass

    if col_prod and col_qtd:
        try:
            w_path = "data/01.11.csv"
            w_mtime = os.path.getmtime(w_path) if os.path.exists(w_path) else 0
            weights_dict = load_product_weights(w_path, mtime=w_mtime)
            if weights_dict:
                prods = fdf[col_prod].astype(str).str.strip().str.replace(".0", "", regex=False)
                qtds = fdf[col_qtd].map(parse_br_number).fillna(0)
                # Multiplica cada quantidade pelo peso correspondente do dicionário
                pesos_unitarios = prods.map(weights_dict).fillna(0)
                total_peso_vendido = float((qtds * pesos_unitarios).sum())
        except Exception:
            pass

    with c1:
        val_clients = int(total_clients) if total_clients is not None else "—"
        st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">Clientes</div>'
f'<div class="kpi-value">{val_clients}</div>'
'<div class="kpi-sub">Total de PDVs selecionados</div>'
            '</div>',
            unsafe_allow_html=True
        )
    with c2:
        val_pedidos = int(total_pedidos) if total_pedidos is not None else "—"
        st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">Pedidos</div>'
f'<div class="kpi-value">{val_pedidos}</div>'
'<div class="kpi-sub">Total de pedidos únicos</div>'
            '</div>',
            unsafe_allow_html=True
        )

    with c3:
        idade_col = next((c for c in fdf.columns if str(c).strip().lower() == "idade"), None)

        if col_pdv and col_pdv in fdf.columns and idade_col:
            idade_num = pd.to_numeric(fdf[idade_col], errors="coerce").fillna(0).astype(int)

            tmpb = fdf[[col_pdv]].copy()
            tmpb["_idade"] = idade_num

            idade_por_cliente = tmpb.groupby(col_pdv, dropna=False)["_idade"].max()
            idade_por_cliente = idade_por_cliente[idade_por_cliente > 0]

            if idade_por_cliente.empty:
                st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">Buffer (clientes)</div>'
'<div class="kpi-value">0</div>'
'<div class="kpi-sub">Sem clientes com buffer</div>'
                    '</div>',
                    unsafe_allow_html=True
                )
            else:
                cont = idade_por_cliente.value_counts().sort_index()
                items = list(cont.items())

                top = items[:3]
                extra = max(0, len(items) - 3)

                minis_parts = []
                for dias, qtd in top:
                    minis_parts.append(
f'<div class="kpi-mini">'
  f'<div class="t">{int(dias)} dia(s)</div>'
  f'<div class="v">{int(qtd)}</div>'
                        f'</div>'
                    )

                if extra > 0:
                    minis_parts.append(
f'<div class="kpi-mini">'
  f'<div class="t">+{extra} idades</div>'
  f'<div class="v"></div>'
                        f'</div>'
                    )

                minis_html = "".join(minis_parts)

                st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">Buffer (clientes)</div>'
f'<div class="kpi-mini-wrap">{minis_html}</div>'
                    '</div>',
                    unsafe_allow_html=True
                )

        else:
            st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">Buffer</div>'
'<div class="kpi-value">—</div>'
'<div class="kpi-sub">Precisa de coluna Idade e PDV</div>'
                '</div>',
                unsafe_allow_html=True
            )  


    with c4:
        val_volume = f"{total_volume:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if total_volume is not None else "—"
        st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">Volume</div>'
f'<div class="kpi-value">{val_volume}</div>'
'<div class="kpi-sub">Volume total em HL/KG</div>'
            '</div>',
            unsafe_allow_html=True
        )

    with c5:
        val_valor = f"{total_valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if total_valor is not None else "—"
        st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">Valor</div>'
f'<div class="kpi-value">{val_valor}</div>'
'<div class="kpi-sub">R$ total dos pedidos</div>'
            '</div>',
            unsafe_allow_html=True
        )

    # % linhas com crítica
    with c6:
        crit_cols = [c for c in fdf.columns if str(c).lower().startswith("critica")]
        if crit_cols:
            has_crit = pd.Series([False] * len(fdf), index=fdf.index)
            for c in crit_cols:
                has_crit |= fdf[c].astype(str).str.strip().replace("nan","").ne("")
            pct = (has_crit.mean() * 100) if len(fdf) else 0
            val_crit = f"{pct:.1f}%"
        else:
            val_crit = "—"
            
        st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">% com crítica</div>'
f'<div class="kpi-value">{val_crit}</div>'
'<div class="kpi-sub">Base: total de linhas</div>'
            '</div>',
            unsafe_allow_html=True
        )

    with c7:
        val_boni = f"{total_boni:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if total_boni > 0 else "0,00"
        st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">Bonificação</div>'
f'<div class="kpi-value">{val_boni}</div>'
'<div class="kpi-sub">Total (Operação 2)</div>'
            '</div>',
            unsafe_allow_html=True
        )

    with c8:
        val_peso = f"{total_peso_vendido:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if total_peso_vendido > 0 else "0,00"
        st.markdown(
'<div class="kpi-card">'
'<div class="kpi-title">Peso Vendido</div>'
f'<div class="kpi-value">{val_peso}</div>'
'<div class="kpi-sub">Total (Kg)</div>'
            '</div>',
            unsafe_allow_html=True
        )

def group_summary(fdf: pd.DataFrame, dim: Union[str, List[str]], col_pdv=None, col_prod=None) -> pd.DataFrame:
    if isinstance(dim, str):
        group_cols = [dim]
    else:
        group_cols = dim

    tmp = fdf.copy()

    # Normaliza valores
    for c in ["Total Pedido", "Total Cliente", "Volume Pedido", "Volume Total"]:
        if c in tmp.columns and not pd.api.types.is_numeric_dtype(tmp[c]):
            tmp[c] = tmp[c].map(parse_br_number)

    agg = {}
    if col_pdv and col_pdv in tmp.columns:
        agg["total_clientes"] = (col_pdv, "nunique")
    if "Pedido" in tmp.columns:
        agg["total_pedidos"] = ("Pedido", "nunique")
    agg["total_linhas"] = ("Pedido" if "Pedido" in tmp.columns else group_cols[0], "size")

    for c in ["Volume Pedido", "Volume Total"]:
        if c in tmp.columns and pd.api.types.is_numeric_dtype(tmp[c]):
            agg["total_volume"] = (c, "sum")
            break

    for c in ["Total Pedido", "Total Cliente"]:
        if c in tmp.columns and pd.api.types.is_numeric_dtype(tmp[c]):
            agg["total_valor"] = (c, "sum")
            break

    if col_prod and col_prod in tmp.columns:
        agg["total_produtos"] = (col_prod, "nunique")

    # críticas
    crit_cols = [c for c in tmp.columns if str(c).lower().startswith("critica")]
    if crit_cols:
        def crit_count(s):
            # conta linhas com qualquer crítica preenchida
            idx = s.index
            sub = tmp.loc[idx, crit_cols]
            has = pd.Series([False]*len(sub), index=sub.index)
            for c in crit_cols:
                has |= sub[c].astype(str).str.strip().replace("nan","").ne("")
            return int(has.sum())
        agg["linhas_com_critica"] = ("Pedido" if "Pedido" in tmp.columns else group_cols[0], crit_count)

    out = tmp.groupby(group_cols, dropna=False).agg(**agg).reset_index()

    # ordena por volume/valor/linhas
    sort_cols = [c for c in ["total_volume", "total_valor", "total_linhas"] if c in out.columns]
    if sort_cols:
        out = out.sort_values(sort_cols, ascending=False)

    return out

def find_duplicates(fdf: pd.DataFrame, keys: List[str]):
    # fallback keys
    if not keys:
        keys = [c for c in ["Pedido", "Cod. PDV", "Data Pedido"] if c in fdf.columns]

    tmp = fdf.copy()

    if not keys:
        empty = pd.DataFrame()
        return (
            {
                "clientes_duplicados": 0,
                "pedidos_duplicados": 0,
                "linhas_duplicadas": 0,
                "resumo_cliente": empty
            },
            empty
        )

    grp = tmp.groupby(keys, dropna=False).size().reset_index(name="qtd")
    dup_keys = grp.loc[grp["qtd"] > 1, keys]
    if dup_keys.empty:
        empty = pd.DataFrame()
        return (
            {
                "clientes_duplicados": 0,
                "pedidos_duplicados": 0,
                "linhas_duplicadas": 0,
                "resumo_cliente": empty
            },
            empty
        )

    det = tmp.merge(dup_keys.assign(_dup=1), on=keys, how="inner").drop(columns=["_dup"])
    # KPIs
    clientes_dup = det["Cod. PDV"].nunique() if "Cod. PDV" in det.columns else None
    pedidos_dup = det["Pedido"].nunique() if "Pedido" in det.columns else None

    # resumo cliente
    if "Cod. PDV" in det.columns and "Nome PDV" in det.columns:
        resumo = det.groupby(["Cod. PDV", "Nome PDV"], dropna=False).agg(
            qtd_linhas=("Pedido", "size"),
            qtd_pedidos=("Pedido", "nunique"),
        ).reset_index().sort_values(["qtd_pedidos","qtd_linhas"], ascending=False)
    else:
        resumo = det.groupby(keys[0], dropna=False).size().reset_index(name="qtd_linhas")

    return (
        {
            "clientes_duplicados": int(clientes_dup) if clientes_dup is not None else 0,
            "pedidos_duplicados": int(pedidos_dup) if pedidos_dup is not None else 0,
            "linhas_duplicadas": int(len(det)),
            "resumo_cliente": resumo
        },
        det.sort_values(keys).reset_index(drop=True)
    )
def cards_clientes_buffer_por_idade(fdf: pd.DataFrame, col_pdv: str, col_idade: str = "idade", titulo: str = "Clientes com Buffer por Idade"):
    """
    Cards dinâmicos: quantidade de clientes por idade (dias).
    - Conta 1x por cliente (PDV), usando a MAIOR idade do cliente no filtro atual.
    - Considera somente idade > 0 (buffer).
    """

    if not col_pdv or col_pdv not in fdf.columns:
        st.warning("Coluna do cliente (PDV) não encontrada para calcular buffer por idade.")
        return

    if col_idade not in fdf.columns:
        st.info(f"Coluna '{col_idade}' não encontrada no arquivo.")
        return

    # Converte idade para inteiro (se vier como texto)
    idade = pd.to_numeric(fdf[col_idade], errors="coerce").fillna(0).astype(int)

    tmp = fdf[[col_pdv]].copy()
    tmp[col_idade] = idade

    # 1 linha por cliente com a maior idade encontrada
    por_cliente = tmp.groupby(col_pdv, dropna=False)[col_idade].max()

    # Só clientes com buffer (idade > 0)
    por_cliente = por_cliente[por_cliente > 0]

    if por_cliente.empty:
        st.info("Nenhum cliente com buffer (idade > 0) no filtro atual.")
        return

    # Contagem por idade (1,2,3,...)
    contagem = por_cliente.value_counts().sort_index()

    st.subheader(titulo)

    # Cards dinâmicos (até 6 por linha)
    items = list(contagem.items())
    for start in range(0, len(items), 6):
        row = items[start:start+6]
        cols = st.columns(len(row))
        for i, (dias, qtd) in enumerate(row):
            cols[i].metric(f"{int(dias)} dia(s)", int(qtd))