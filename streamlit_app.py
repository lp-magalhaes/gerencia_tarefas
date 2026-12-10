import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
import smtplib
from email.message import EmailMessage

st.set_page_config(page_title="Grupo de Pesquisa", page_icon="🔬", layout="wide")

# --- CONEXÃO COM GOOGLE SHEETS ---
@st.cache_resource
def conectar_planilha():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"], scopes=scopes)
    client = gspread.authorize(creds)
    return client.open("Organizacao_Grupo_Pesquisa")

try:
    planilha = conectar_planilha()
except Exception as e:
    st.error(f"Erro ao conectar na planilha: {e}")
    st.stop()

# --- 1. CONTROLE DE ACESSO (LOGIN GOOGLE) ---
if not st.user.is_logged_in:
    st.title("🔬 Portal do Grupo de Pesquisa")
    st.info("Acesso restrito aos membros cadastrados.")
    st.button("Entrar com Conta Google", on_click=st.login, type="primary")
    st.stop()

# Verifica se o e-mail logado está na aba 'Membros'
aba_membros = planilha.worksheet("Membros")
df_membros = pd.DataFrame(aba_membros.get_all_records())
emails_autorizados = df_membros["Email"].str.strip().str.lower().tolist() if not df_membros.empty else []

if st.user.email.lower() not in emails_autorizados:
    st.error(f"Acesso negado! O e-mail **{st.user.email}** não está cadastrado no grupo.")
    st.button("Sair", on_click=st.logout)
    st.stop()

# --- BARRA LATERAL ---
with st.sidebar:
    st.write(f"Olá, **{st.user.name}**!")
    st.caption(st.user.email)
    if st.button("Sair / Trocar Conta"):
        st.logout()

st.title("🔬 Painel do Grupo de Pesquisa")

# --- ABAS PRINCIPAIS ---
tab_tarefas, tab_agenda, tab_links, tab_email = st.tabs([
    "✅ Tarefas", "📅 Agenda", "🔗 Links Úteis", "✉️ Enviar E-mail"
])

# --- ABA 1: TAREFAS ---
with tab_tarefas:
    aba_tarefas = planilha.worksheet("Tarefas")
    df_tarefas = pd.DataFrame(aba_tarefas.get_all_records())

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
            responsavel = st.selectbox("Responsável", df_membros["Nome"].tolist() if not df_membros.empty else [st.user.name])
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
    st.caption("Para exibir sua agenda: no Google Agenda web, vá em Configurações da Agenda > Integrar agenda > copie o código 'Incorporar' ou o link público.")
    # Substitua a URL abaixo pela URL de incorporação da agenda do seu grupo
    url_agenda = "https://google.com"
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

# --- ABA 4: ENVIO DE E-MAIL ---
with tab_email:
    st.subheader("Comunicação Rápida com Membros")
    with st.form("form_email", clear_on_submit=True):
        destinatarios = st.multiselect(
            "Para:",
            options=emails_autorizados,
            default=emails_autorizados
        )
        assunto = st.text_input("Assunto")
        mensagem = st.text_area("Mensagem", height=150)
        
        if st.form_submit_button("Enviar E-mail", type="primary"):
            if destinatarios and assunto and mensagem:
                try:
                    msg = EmailMessage()
                    msg.set_content(f"{mensagem}\n\n---\nEnviado por {st.user.name} via Portal do Grupo de Pesquisa.")
                    msg["Subject"] = f"[Grupo de Pesquisa] {assunto}"
                    msg["From"] = st.secrets["email"]["remetente"]
                    msg["To"] = ", ".join(destinatarios)

                    with smtplib.SMTP_SSL("https://gmail.com", 465) as smtp:
                        smtp.login(st.secrets["email"]["remetente"], st.secrets["email"]["senha_app"])
                        smtp.send_message(msg)
                    st.success("E-mail enviado com sucesso!")
                except Exception as e:
                    st.error(f"Falha ao enviar e-mail: {e}")
            else:
                st.warning("Preencha todos os campos antes de enviar.")

