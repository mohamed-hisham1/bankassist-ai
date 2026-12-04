from pydantic_settings import BaseSettings , SettingsConfigDict

class Settings(BaseSettings):
    app_name : str = "BankAssist AI"
    environment: str = "dev"
    llm_api_key : str = ""
    llm_model : str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

Settings = Settings() 