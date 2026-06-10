from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    WHISPER_MODEL: str = "whisper-1"

    BACKEND_MCP_BASE_URL: str = "http://bpm-backend:8080/api/mcp/tools"
    MCP_INTERNAL_API_KEY: str = "internal-secret-key"

    HARNESS_SDK_KEY: str = ""

    LOG_LEVEL: str = "INFO"
    ENVIRONMENT: str = "development"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
