import os
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

st.set_page_config(page_title="SingleCare MVP", layout="wide")

def obter_credencial(nome: str):
    try:
        return st.secrets[nome]
    except Exception:
        return os.getenv(nome)

url = obter_credencial("SUPABASE_URL")
key = obter_credencial("SUPABASE_KEY")

if not url or not key:
    st.error("Credenciais do Supabase não encontradas.")
    st.stop()

supabase: Client = create_client(url, key)


@st.cache_data
def carregar_dados():
    response_pacientes = supabase.table("pacientes").select("*").execute()
    response_agendamentos = supabase.table("agendamentos").select("*").execute()

    df_pacientes = pd.DataFrame(response_pacientes.data)
    df_agendamentos = pd.DataFrame(response_agendamentos.data)

    df = df_agendamentos.merge(df_pacientes, on="id_paciente", how="inner")

    df["data_agendamento"] = pd.to_datetime(df["data_agendamento"])
    df["data_consulta"] = pd.to_datetime(df["data_consulta"])

    df["antecedencia_dias"] = (df["data_consulta"] - df["data_agendamento"]).dt.days

    def calcular_score(row):
        score = 0

        if row["historico_faltas"] >= 3:
            score += 3
        elif row["historico_faltas"] == 2:
            score += 2
        elif row["historico_faltas"] == 1:
            score += 1

        if row["antecedencia_dias"] <= 2:
            score += 2
        elif row["antecedencia_dias"] <= 5:
            score += 1

        if row["idade"] >= 60:
            score += 1

        return score

    def classificar_risco(score):
        if score >= 5:
            return "Alto"
        elif score >= 3:
            return "Médio"
        else:
            return "Baixo"

    def recomendar_acao(risco):
        if risco == "Alto":
            return "Contato imediato"
        elif risco == "Médio":
            return "Enviar lembrete preventivo"
        else:
            return "Acompanhamento padrão"

    df["score_risco"] = df.apply(calcular_score, axis=1)
    df["classificacao_risco"] = df["score_risco"].apply(classificar_risco)
    df["recomendacao"] = df["classificacao_risco"].apply(recomendar_acao)

    return df


df = carregar_dados()

st.title("SingleCare - MVP Preliminar")
st.subheader("Painel de apoio à identificação de risco de não comparecimento")

total_agendamentos = len(df)
total_alto_risco = (df["classificacao_risco"] == "Alto").sum()
total_medio_risco = (df["classificacao_risco"] == "Médio").sum()
percentual_alto_risco = (total_alto_risco / total_agendamentos) * 100 if total_agendamentos > 0 else 0

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total de agendamentos", total_agendamentos)
col2.metric("Casos de alto risco", total_alto_risco)
col3.metric("Casos de médio risco", total_medio_risco)
col4.metric("% de alto risco", f"{percentual_alto_risco:.1f}%")

st.divider()

filtro_risco = st.selectbox(
    "Filtrar por classificação de risco",
    ["Todos", "Baixo", "Médio", "Alto"]
)

if filtro_risco == "Todos":
    df_filtrado = df.copy()
else:
    df_filtrado = df[df["classificacao_risco"] == filtro_risco].copy()

st.subheader("Agendamentos analisados")
st.dataframe(
    df_filtrado[
        [
            "id_agendamento",
            "nome_paciente",
            "idade",
            "sexo",
            "especialidade",
            "data_agendamento",
            "data_consulta",
            "historico_faltas",
            "antecedencia_dias",
            "score_risco",
            "classificacao_risco",
            "recomendacao",
        ]
    ],
    use_container_width=True
)

st.subheader("Pacientes com maior prioridade de ação")
df_prioridade = df[df["classificacao_risco"].isin(["Alto", "Médio"])].copy()

st.dataframe(
    df_prioridade[
        [
            "nome_paciente",
            "especialidade",
            "historico_faltas",
            "antecedencia_dias",
            "score_risco",
            "classificacao_risco",
            "recomendacao",
        ]
    ],
    use_container_width=True
)

st.subheader("Distribuição dos agendamentos por classificação de risco")
st.bar_chart(df["classificacao_risco"].value_counts())