import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="Grupo de Pesquisa", page_icon="🔬", layout="wide")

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

# Esta chamada precisa existir antes de usar 'planilha' no login:
try:
    planilha = conectar_planilha()
except Exception as e:
    st.error(f"Erro ao conectar na planilha: {e}")
    st.stop()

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
            aba_membros = planilha.worksheet("Membros")
            df_membros = pd.DataFrame(aba_membros.get_all_records())
            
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

# --- ABAS PRINCIPAIS ---
tab_tarefas, tab_agenda, tab_links = st.tabs([
    "✅ Tarefas", "📅 Agenda", "🔗 Links Úteis"
])

# --- ABA 1: TAREFAS ---
with tab_tarefas:
    aba_tarefas = planilha.worksheet("Tarefas")
    df_tarefas = pd.DataFrame(aba_tarefas.get_all_records())
    aba_membros = planilha.worksheet("Membros")
    df_membros = pd.DataFrame(aba_membros.get_all_records())

    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader("Quadro de Execução")
        st.caption("Edite o Status diretamente na tabela abaixo e clique em Salvar.")
        if not df_tarefas.empty:
            df_editado = st.data_editor(
                df_tarefas,
                num_rows="dynamic",
                use_container_width=True,
                column_config={
                    "Status": st.column_config.SelectboxColumn(
                        "Status", options=["A Fazer", "Em Andamento", "Concluído"], required=True
                    )
                }
            )
            if st.button("💾 Salvar Alterações nas Tarefas", type="primary"):
                aba_tarefas.clear()
                aba_tarefas.update([df_editado.columns.values.tolist()] + df_editado.values.tolist())
                st.success("Tarefas atualizadas na planilha!")
                st.rerun()
        else:
            st.info("Nenhuma tarefa cadastrada ainda.")

    with col2:
        st.subheader("Nova Tarefa")
        with st.form("form_tarefa", clear_on_submit=True):
            nova_tarefa = st.text_input("Descrição da Tarefa")
            responsavel = st.selectbox(
                "Responsável", 
                df_membros["Nome"].tolist() if not df_membros.empty else [st.session_state.usuario_nome]
            )
            prazo = st.date_input("Prazo")
            status = st.selectbox("Status Inicial", ["A Fazer", "Em Andamento"])
            if st.form_submit_button("Adicionar Tarefa"):
                if nova_tarefa:
                    aba_tarefas.append_row([nova_tarefa, responsavel, str(prazo), status])
                    st.success("Tarefa adicionada!")
                    st.rerun()

# --- ABA 2: AGENDA GOOGLE ---
with tab_agenda:
    st.subheader("Agenda do Grupo")
    st.caption("Substitua o link no código pela URL de incorporação da agenda do seu grupo.")
    url_agenda = "https://calendar.google.com/calendar/embed?src=c_5669b379dbaac3c9cbd02fa56c4a3c3ad92aca75669b2f9903d882f87fa4a5ed%40group.calendar.google.com&ctz=America%2FSao_Paulo"
    components.iframe(url_agenda, height=600, scrolling=True)

# --- ABA 3: LINKS ÚTEIS ---
with tab_links:
    aba_links = planilha.worksheet("Links")
    df_links = pd.DataFrame(aba_links.get_all_records())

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
                if titulo_link and url_link:
                    aba_links.append_row([titulo_link, url_link, cat_link])
                    st.success("Link salvo!")
                    st.rerun()
