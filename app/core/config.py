from pydantic_settings import BaseSettings , SettingsConfigDict

class Settings(BaseSettings):
    app_name : str = "BankAssist AI"
    environment: str = "dev"
    llm_api_key : str = ""
    llm_model : str = "gemini-3.5-flash-lite"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    
    database_url: str = "postgresql+psycopg://bankassist:bankassist_dev@localhost:5433/bankassist"
    embedding_model: str = "gemini-embedding-2-preview"
    embedding_dimensions: int = 768
settings = Settings()