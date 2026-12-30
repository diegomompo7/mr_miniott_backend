# mr_miniott_backend

API (FastAPI) para una plataforma de vídeos de clases de baile alojados en Mux. Los datos se guardan en PostgreSQL (Supabase) y el servicio se publica en Railway.

📖 **Documentación:**

- [Arquitectura](docs/ARQUITECTURA.md): qué piezas hay y cómo se conectan
- [Lógica de negocio](docs/LOGICA_DE_NEGOCIO.md): qué reglas se cumplen
- [Funcionalidad](docs/FUNCIONALIDAD.md): qué se puede hacer y con qué ruta
- [Guía](docs/GUIA.md): cómo se construyó, paso a paso

## Requisitos

- [uv](https://docs.astral.sh/uv/) (gestiona Python y las librerías)

## Puesta en marcha

```powershell
uv sync                      # instala las librerías
copy .env.example .env       # y rellena DATABASE_URL, MUX_TOKEN_ID, MUX_TOKEN_SECRET, SUPABASE_URL y ADMIN_USER_ID
uv run fastapi dev src/mr_miniott_backend/main.py
```

La documentación interactiva de la API queda en http://127.0.0.1:8000/docs.

## Comandos

| Comando | Para qué |
|---|---|
| `uv run pytest` | Ejecutar los tests |
| `uv run ruff check .` | Revisar el estilo |
| `uv run ruff format .` | Formatear el código |
