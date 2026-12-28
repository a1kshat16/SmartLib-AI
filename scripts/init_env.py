"""Generate local configuration once, without overwriting an existing .env."""

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    path = ROOT / ".env"
    password = secrets.token_hex(24)
    secret_key = secrets.token_hex(32)
    content = (
        "POSTGRES_DB=smartlib\n"
        "POSTGRES_USER=smartlib\n"
        f"POSTGRES_PASSWORD={password}\n"
        "POSTGRES_PORT=5436\n"
        "REDIS_PORT=6381\n"
        f"DATABASE_URL=postgresql+psycopg://smartlib:{password}@127.0.0.1:5436/smartlib\n"
        "REDIS_URL=redis://127.0.0.1:6381/0\n"
        f"SECRET_KEY={secret_key}\n"
        "APP_ENV=development\nDEBUG=true\n"
        "API_HOST=127.0.0.1\nAPI_PORT=8000\n"
        "AI_MODE=hybrid\nRAG_MODE=multimodal\nALLOW_CLOUD_PROCESSING=false\n"
        "PUBLIC_APP_URL=http://127.0.0.1:8000\n"
        "SMTP_ENABLED=true\nSMTP_HOST=127.0.0.1\nSMTP_PORT=1025\nSMTP_SECURITY=none\n"
        "SMTP_USERNAME=\nSMTP_PASSWORD=\nSMTP_FROM=SmartLib AI <library@smartlib.local>\n"
        "SMTP_ALLOW_DEMO_RECIPIENTS=true\nSMTP_LOGIN_OTP=true\nSELF_REGISTRATION_ENABLED=true\nREGISTRATION_EMAIL_DOMAIN=\n"
        "AI_PROVIDER=ollama\nOLLAMA_BASE_URL=http://127.0.0.1:11434\n"
        "OLLAMA_TEXT_MODEL=qwen2.5:3b\nOLLAMA_VISION_MODEL=\nAI_EMBED_MODEL=\n"
        "TESSERACT_CMD=\nGEMINI_API_KEY=\nGEMINI_MODEL=\n"
    )
    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(content)
    except FileExistsError:
        print(".env already exists; no file changed.")
        return
    print("Generated local .env with random database password and JWT key.")


if __name__ == "__main__":
    main()
