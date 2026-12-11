import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from datetime import datetime, timedelta

st.set_page_config(page_title="Grupo de Pesquisa", page_icon="🔬", layout="wide")

# --- CONSTANTES DE CONFIGURAÇÃO ---
ID_AGENDA = "c_5669b379dbaac3c9cbd02fa56c4a3c3ad92aca75669b2f9903d882f87fa4a5ed@group.calendar.google.com"
URL_AGENDA = f"https://calendar.google.com/calendar/embed?src={ID_AGENDA.replace('@', '%40')}&ctz=America%2FSao_Paulo"

# --- CONEXÃO COM GOOGLE SHEETS ---
@st.cache_resource
def conectar_planilha():
    dominio = "www." + "googleapis.com"
    caminho = "/auth/"
    scopes = [
        f"https://{dominio}{caminho}spreadsheets",
        f"https://{dominio}{caminho}drive"
    ]
    creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scopes)
    client = gspread.authorize(creds)
    return client.open("Organizacao_Grupo_Pesquisa")

try:
    planilha = conectar_planilha()
except Exception as e:
    st.error(f"Erro ao conectar na planilha: {e}")
    st.stop()

# --- FUNÇÃO PARA CRIAR EVENTO AUTOMÁTICO NA AGENDA GOOGLE ---
def adicionar_evento_agenda(titulo, data_inicio, data_fim, descricao=""):
    try:
        dominio = "www." + "googleapis.com"
        caminho = "/auth/"
        scopes = [f"https://{dominio}{caminho}calendar"]
        creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scopes)
        service = build("calendar", "v3", credentials=creds)

        # Na API do Google Calendar, eventos de dia inteiro usam data final exclusiva (+1 dia)
        data_fim_exclusiva = data_fim + timedelta(days=1)

        evento = {
            "summary": titulo,
            "description": descricao,
            "start": {"date": str(data_inicio)},
            "end": {"date": str(data_fim_exclusiva)},
        }
        service.events().insert(calendarId=ID_AGENDA, body=evento).execute()
        return True
    except Exception as e:
        st.warning(f"Salvo na planilha, mas não foi possível sincronizar com a Agenda Google: {e}")
        return False

# --- FUNÇÃO AUXILIAR PARA CARREGAR ABAS ---
def carregar_dados(nome_aba):
    try:
        aba = planilha.worksheet(nome_aba)
        return aba, pd.DataFrame(aba.get_all_records())
    except gspread.exceptions.WorksheetNotFound:
        st.warning(f"Aba '{nome_aba}' não encontrada na planilha. Crie-a com os cabeçalhos recomendados.")
        return None, pd.DataFrame()

# --- 1. CONTROLE DE ACESSO (E-MAIL + SENHA DO GRUPO) ---
if "logado" not in st.session_state:
    st.session_state.logado = False
    st.session_state.usuario_nome = ""
    st.session_state.usuario_email = ""

if not st.session_state.logado:
    st.title("🔬 Portal do Grupo de Pesquisa")
    st.info("Insira seu e-mail cadastrado e a senha de acesso do grupo.")

    with st.form("form_login"):
        email_input = st.text_input("E-mail Institucional").strip().lower()
        senha_input = st.text_input("Senha do Grupo", type="password")
        entrar = st.form_submit_button("Entrar", type="primary")

        if entrar:
            _, df_membros = carregar_dados("Membros")
            
            if not df_membros.empty:
                df_membros["Email_limpo"] = df_membros["Email"].str.strip().str.lower()
                usuario = df_membros[df_membros["Email_limpo"] == email_input]

                if not usuario.empty and senha_input == st.secrets["acesso"]["senha_grupo"]:
                    st.session_state.logado = True
                    st.session_state.usuario_nome = usuario.iloc[0]["Nome"]
                    st.session_state.usuario_email = email_input
                    st.rerun()
                else:
                    st.error("E-mail não autorizado ou senha incorreta.")
            else:
                st.error("Nenhum membro cadastrado na planilha.")
    st.stop()

# --- BARRA LATERAL ---
with st.sidebar:
    st.write(f"Olá, **{st.session_state.usuario_nome}**!")
    st.caption(st.session_state.usuario_email)
    if st.button("Sair"):
        st.session_state.logado = False
        st.rerun()

st.title("🔬 Painel do Grupo de Pesquisa")

# Carregamento prévio de Membros e Projetos para integração entre abas
_, df_membros = carregar_dados("Membros")
lista_membros = df_membros["Nome"].tolist() if not df_membros.empty else [st.session_state.usuario_nome]

aba_projetos, df_projetos = carregar_dados("Projetos")
lista_projetos = df_projetos["Titulo"].tolist() if not df_projetos.empty and "Titulo" in df_projetos.columns else ["Geral / Sem Projeto"]

# --- ABAS PRINCIPAIS ---
tab_tarefas, tab_projetos, tab_equipamentos, tab_producao, tab_agenda, tab_links = st.tabs([
    "✅ Tarefas", 
    "📂 Projetos e Linhas", 
    "🖥️ Equipamentos e Lab", 
    "📊 Produção Científica", 
    "📅 Agenda", 
    "🔗 Links Úteis"
])

# ==============================================================================
# ABA 1: TAREFAS
# ==============================================================================
with tab_tarefas:
    aba_tarefas, df_tarefas = carregar_dados("Tarefas")

    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader("Quadro de Execução")
        st.caption("Edite o Status diretamente na tabela abaixo e clique em Salvar.")
        if not df_tarefas.empty:
            df_editado = st.data_editor(
                df_tarefas,
                num_rows="dynamic",
                use_container_width=True,
                key="editor_tarefas",
                column_config={
                    "Status": st.column_config.SelectboxColumn(
                        "Status", options=["A Fazer", "Em Andamento", "Concluído"], required=True
                    )
                }
            )
            if st.button("💾 Salvar Alterações nas Tarefas", type="primary"):
                aba_tarefas.clear()
                aba_tarefas.update([df_editado.columns.values.tolist()] + df_editado.fillna("").values.tolist())
                st.success("Tarefas atualizadas na planilha!")
                st.rerun()
        else:
            st.info("Nenhuma tarefa cadastrada ainda.")

    with col2:
        st.subheader("Nova Tarefa")
        with st.form("form_tarefa", clear_on_submit=True):
            nova_tarefa = st.text_input("Descrição da Tarefa")
            responsavel = st.selectbox("Responsável", lista_membros)
            prazo = st.date_input("Prazo")
            status = st.selectbox("Status Inicial", ["A Fazer", "Em Andamento"])
            enviar_agenda_tarefa = st.checkbox("📅 Adicionar prazo na Agenda Google", value=True)
            
            if st.form_submit_button("Adicionar Tarefa"):
                if nova_tarefa and aba_tarefas:
                    aba_tarefas.append_row([nova_tarefa, responsavel, str(prazo), status])
                    if enviar_agenda_tarefa:
                        adicionar_evento_agenda(
                            titulo=f"[Prazo Tarefa] {nova_tarefa}",
                            data_inicio=prazo,
                            data_fim=prazo,
                            descricao=f"Responsável: {responsavel} | Status: {status}"
                        )
                    st.success("Tarefa adicionada!")
                    st.rerun()

# ==============================================================================
# ABA 2: CADASTRO DE PROJETOS E LINHAS DE PESQUISA
# ==============================================================================
with tab_projetos:
    st.subheader("Projetos e Linhas de Pesquisa")
    
    col_p1, col_p2 = st.columns([2, 1])
    
    with col_p1:
        st.markdown("#### Portfólio de Projetos")
        if not df_projetos.empty:
            filtro_status = st.multiselect(
                "Filtrar por Status:", 
                options=["Em Elaboração", "Em Andamento", "Concluído"],
                default=["Em Elaboração", "Em Andamento", "Concluído"]
            )
            df_proj_filtrado = df_projetos[df_projetos["Status"].isin(filtro_status)] if "Status" in df_projetos.columns else df_projetos

            df_proj_editado = st.data_editor(
                df_proj_filtrado,
                num_rows="dynamic",
                use_container_width=True,
                key="editor_projetos",
                column_config={
                    "Status": st.column_config.SelectboxColumn(
                        "Status", options=["Em Elaboração", "Em Andamento", "Concluído"], required=True
                    )
                }
            )
            if st.button("💾 Salvar Edições em Projetos", type="primary"):
                aba_projetos.clear()
                aba_projetos.update([df_proj_editado.columns.values.tolist()] + df_proj_editado.fillna("").values.tolist())
                st.success("Projetos atualizados!")
                st.rerun()
                
            st.markdown("#### Detalhamento Técnico")
            for _, row in df_proj_filtrado.iterrows():
                with st.expander(f"📌 {row.get('Titulo', 'Sem Título')} ({row.get('Status', '')})"):
                    st.write(f"**Linha de Pesquisa:** {row.get('Linha_Pesquisa', '-')}")
                    st.write(f"**Edital / Fomento:** {row.get('Edital', '-')}")
                    st.write(f"**Responsável:** {row.get('Responsavel', '-')}")
                    st.write(f"**Objetivos:** {row.get('Objetivos', '-')}")
                    st.write(f"**Hipóteses:** {row.get('Hipoteses', '-')}")
                    st.write(f"**Justificativa:** {row.get('Justificativa', '-')}")
                    st.write(f"**Escopo:** {row.get('Escopo', '-')}")
        else:
            st.info("Nenhum projeto cadastrado ainda.")

    with col_p2:
        st.markdown("#### Cadastrar Novo Projeto")
        with st.form("form_projeto", clear_on_submit=True):
            p_titulo = st.text_input("Título do Projeto*")
            p_linha = st.text_input("Linha de Pesquisa")
            p_edital = st.text_input("Edital / Agência de Fomento (opcional)")
            p_status = st.selectbox("Status", ["Em Elaboração", "Em Andamento", "Concluído"])
            p_resp = st.selectbox("Coordenador / Responsável", lista_membros)
            p_objetivos = st.text_area("Objetivos (Geral e Específicos)")
            p_hipoteses = st.text_area("Hipóteses")
            p_justificativa = st.text_area("Justificativa")
            p_escopo = st.text_area("Escopo e Metodologia Resumida")
            
            if st.form_submit_button("Registrar Projeto"):
                if p_titulo and aba_projetos:
                    aba_projetos.append_row([
                        p_titulo, p_linha, p_edital, p_status, 
                        p_objetivos, p_hipoteses, p_justificativa, p_escopo, p_resp
                    ])
                    st.success("Projeto cadastrado com sucesso!")
                    st.rerun()
                else:
                    st.warning("O título do projeto é obrigatório.")

# ==============================================================================
# ABA 3: GESTÃO DE EQUIPAMENTOS E LABORATÓRIOS
# ==============================================================================
with tab_equipamentos:
    aba_equip, df_equip = carregar_dados("Equipamentos")
    st.subheader("Gestão de Equipamentos, Softwares e Laboratórios")

    col_e1, col_e2 = st.columns([2, 1])

    with col_e1:
        st.markdown("#### Disponibilidade e Reservas Atuais")
        if not df_equip.empty:
            df_equip_editado = st.data_editor(
                df_equip,
                num_rows="dynamic",
                use_container_width=True,
                key="editor_equipamentos",
                column_config={
                    "Status_Atual": st.column_config.SelectboxColumn(
                        "Status", options=["Disponível", "Em Uso / Reservado", "Em Manutenção"], required=True
                    ),
                    "Tipo": st.column_config.SelectboxColumn(
                        "Tipo", options=["Equipamento Físico", "Servidor / Computacional", "Sala / Laboratório", "Software / Licença"]
                    )
                }
            )
            if st.button("💾 Atualizar Status dos Equipamentos", type="primary"):
                aba_equip.clear()
                aba_equip.update([df_equip_editado.columns.values.tolist()] + df_equip_editado.fillna("").values.tolist())
                st.success("Status dos recursos atualizado!")
                st.rerun()
        else:
            st.info("Nenhum equipamento ou reserva registrada.")

        with st.expander("📅 Consultar Calendário Geral do Grupo", expanded=False):
            components.iframe(URL_AGENDA, height=450, scrolling=True)

    with col_e2:
        st.markdown("#### Agendar / Registrar Recurso")
        with st.form("form_equipamento", clear_on_submit=True):
            e_nome = st.text_input("Nome do Equipamento ou Sala*")
            e_tipo = st.selectbox("Tipo de Recurso", ["Equipamento Físico", "Servidor / Computacional", "Sala / Laboratório", "Software / Licença"])
            e_status = st.selectbox("Status", ["Em Uso / Reservado", "Disponível", "Em Manutenção"])
            e_resp = st.selectbox("Responsável", lista_membros)
            e_inicio = st.date_input("Data Início")
            e_fim = st.date_input("Data Fim")
            e_obs = st.text_area("Horário / Observações / Detalhes de Manutenção")
            enviar_agenda_equip = st.checkbox("📅 Criar evento automaticamente na Agenda Google", value=True)

            if st.form_submit_button("Salvar Registro"):
                if e_nome and aba_equip:
                    aba_equip.append_row([
                        e_nome, e_tipo, e_status, e_resp, str(e_inicio), str(e_fim), e_obs
                    ])
                    if enviar_agenda_equip:
                        adicionar_evento_agenda(
                            titulo=f"[{e_status}] {e_nome} ({e_resp})",
                            data_inicio=e_inicio,
                            data_fim=e_fim,
                            descricao=f"Tipo: {e_tipo}\nResponsável: {e_resp}\nObs: {e_obs}"
                        )
                    st.success("Registro de equipamento salvo!")
                    st.rerun()

# ==============================================================================
# ABA 4: PRODUÇÃO CIENTÍFICA E INDICADORES
# ==============================================================================
with tab_producao:
    aba_prod, df_prod = carregar_dados("Producao")
    st.subheader("Produção Científica e Indicadores do Grupo")

    if not df_prod.empty:
        m1, m2, m3, m4 = st.columns(4)
        total_prod = len(df_prod)
        publicados = len(df_prod[df_prod["Status"] == "Publicado / Concluído"]) if "Status" in df_prod.columns else 0
        submetidos = len(df_prod[df_prod["Status"] == "Submetido / Em Avaliação"]) if "Status" in df_prod.columns else 0
        patentes = len(df_prod[df_prod["Tipo"] == "Patente / Software"]) if "Tipo" in df_prod.columns else 0

        m1.metric("Total de Produções", total_prod)
        m2.metric("Publicados / Concluídos", publicados)
        m3.metric("Em Avaliação", submetidos)
        m4.metric("Patentes / Softwares", patentes)

        st.divider()

        g1, g2 = st.columns(2)
        with g1:
            st.markdown("**Produção por Tipo**")
            if "Tipo" in df_prod.columns:
                contagem_tipo = df_prod["Tipo"].value_counts()
                st.bar_chart(contagem_tipo)
        with g2:
            st.markdown("**Evolução por Ano**")
            if "Ano" in df_prod.columns:
                contagem_ano = df_prod["Ano"].astype(str).value_counts().sort_index()
                st.bar_chart(contagem_ano)

        st.markdown("#### 📥 Exportar Relatório para Agências / Pós-Graduação")
        col_exp1, col_exp2 = st.columns(2)

        csv_data = df_prod.to_csv(index=False).encode('utf-8-sig')
        col_exp1.download_button(
            label="📄 Baixar Planilha Completa (CSV / Excel)",
            data=csv_data,
            file_name=f"relatorio_producao_cientifica_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
        )

        relatorio_txt = f"RELATÓRIO DE PRODUÇÃO CIENTÍFICA - GERADO EM {datetime.now().strftime('%d/%m/%Y')}\n"
        relatorio_txt += "="*70 + "\n\n"
        for idx, r in df_prod.iterrows():
            relatorio_txt += f"{idx+1}. [{r.get('Tipo', '')}] {r.get('Titulo', '')} ({r.get('Ano', '')})\n"
            relatorio_txt += f"   Autores: {r.get('Autores', '')}\n"
            relatorio_txt += f"   Veículo/Evento: {r.get('Veiculo_Evento', '')} | Qualis/Fator: {r.get('Qualis_Fator', '')}\n"
            relatorio_txt += f"   Status: {r.get('Status', '')} | Projeto: {r.get('Projeto_Vinculado', '')}\n\n"

        col_exp2.download_button(
            label="📝 Baixar Relatório Formatado (TXT)",
            data=relatorio_txt.encode('utf-8'),
            file_name=f"relatorio_agencias_{datetime.now().strftime('%Y%m%d')}.txt",
            mime="text/plain",
        )
        st.divider()

    col_pr1, col_pr2 = st.columns([2, 1])
    with col_pr1:
        st.markdown("#### Acervo Registrado")
        if not df_prod.empty:
            df_prod_editado = st.data_editor(
                df_prod,
                num_rows="dynamic",
                use_container_width=True,
                key="editor_producao",
                column_config={
                    "Status": st.column_config.SelectboxColumn(
                        "Status", options=["Em Redação", "Submetido / Em Avaliação", "Aceito", "Publicado / Concluído"]
                    )
                }
            )
            if st.button("💾 Salvar Alterações na Produção", type="primary"):
                aba_prod.clear()
                aba_prod.update([df_prod_editado.columns.values.tolist()] + df_prod_editado.fillna("").values.tolist())
                st.success("Acervo de produção atualizado!")
                st.rerun()
        else:
            st.info("Nenhuma produção científica registrada ainda.")

    with col_pr2:
        st.markdown("#### Registrar Nova Produção")
        with st.form("form_producao", clear_on_submit=True):
            pr_tipo = st.selectbox("Tipo", [
                "Artigo em Periódico", "Trabalho em Evento", "Capítulo de Livro / Livro",
                "Patente / Software", "Relatório Técnico", "Dissertação / Tese"
            ])
            pr_titulo = st.text_input("Título da Produção*")
            pr_autores = st.text_input("Autores (separados por ponto e vírgula)")
            pr_veiculo = st.text_input("Periódico, Evento ou Órgão")
            pr_status = st.selectbox("Status", ["Em Redação", "Submetido / Em Avaliação", "Aceito", "Publicado / Concluído"])
            pr_ano = st.number_input("Ano", min_value=2000, max_value=2035, value=datetime.now().year, step=1)
            pr_qualis = st.text_input("Qualis / Fator de Impacto / ISSN")
            pr_projeto = st.selectbox("Projeto Vinculado", ["Geral / Sem Projeto"] + lista_projetos)

            if st.form_submit_button("Adicionar Produção"):
                if pr_titulo and aba_prod:
                    aba_prod.append_row([
                        pr_tipo, pr_titulo, pr_autores, pr_veiculo,
                        pr_status, int(pr_ano), pr_qualis, pr_projeto
                    ])
                    st.success("Produção registrada!")
                    st.rerun()

# ==============================================================================
# ABA 5: AGENDA GOOGLE
# ==============================================================================
with tab_agenda:
    st.subheader("Agenda do Grupo")
    st.caption("Sincronizada com o Google Calendar do grupo de pesquisa.")
    components.iframe(URL_AGENDA, height=600, scrolling=True)

# ==============================================================================
# ABA 6: LINKS ÚTEIS
# ==============================================================================
with tab_links:
    aba_links, df_links = carregar_dados("Links")

    col_l1, col_l2 = st.columns([2, 1])
    with col_l1:
        st.subheader("Repositório de Links (Drive, Artigos, Atas)")
        if not df_links.empty:
            for _, row in df_links.iterrows():
                st.markdown(f"- **[{row['Categoria']}]** [{row['Titulo']}]({row['URL']})")
        else:
            st.info("Nenhum link salvo ainda.")

    with col_l2:
        st.subheader("Adicionar Novo Link")
        with st.form("form_link", clear_on_submit=True):
            titulo_link = st.text_input("Título (ex: Pasta Drive Artigos)")
            url_link = st.text_input("URL (começando com https://)")
            cat_link = st.selectbox("Categoria", ["Google Drive", "Bibliografia", "Reuniões", "Outros"])
            if st.form_submit_button("Salvar Link"):
                if titulo_link and url_link and aba_links:
                    aba_links.append_row([titulo_link, url_link, cat_link])
                    st.success("Link salvo!")
                    st.rerun()
