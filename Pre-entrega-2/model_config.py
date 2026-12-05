#Permite leer variables de entorno
import os

#Carga variables de entorno desde un archivo .env
from dotenv import load_dotenv
#Nos permite utilizar los modelos de OpenAI y Anthropic
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic

load_dotenv()

#Determina qué proveedor vamos a utilizar. Si no encuentra la variable, usa OpenAI por defecto
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai")
#Obtiene el nombre del modelo que queremos utilizar
LLM_MODEL = os.getenv("LLM_MODEL")

if not LLM_MODEL:
    raise ValueError("La variable LLM_MODEL no está configurada.")


def get_model():
    if LLM_PROVIDER == "openai":
        return ChatOpenAI(
            model=LLM_MODEL,
            temperature=0
        )

    elif LLM_PROVIDER == "anthropic":
        return ChatAnthropic(
            model=LLM_MODEL,
            temperature=0
        )

    else:
        raise ValueError(f"Proveedor no soportado: {LLM_PROVIDER}")