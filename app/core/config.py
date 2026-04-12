from pydantic import BaseSettings


class Settings(BaseSettings):
    project_name: str = "bpm-ai-service"
    debug: bool = True

    class Config:
        env_file = ".env"


settings = Settings()
