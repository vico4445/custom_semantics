from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    admin_password: str = "changeme"
    secret_key: str = "change-this-to-a-random-64-char-hex-string"
    jwt_expiry_hours: int = 4
    embeddings_path: str = "data/embeddings.npy"
    vocab_path: str = "data/vocab.json"
    max_vocab_size: int = 500_000

    model_config = {"env_file": ".env"}


settings = Settings()
