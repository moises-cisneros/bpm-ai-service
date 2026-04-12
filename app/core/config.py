from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    project_name: str = "bpm-ai-service"
    debug: bool = True

    internal_secret: str = Field(default="", alias="INTERNAL_SECRET")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    tesseract_cmd: str | None = Field(default=None, alias="TESSERACT_CMD")


settings = Settings()
