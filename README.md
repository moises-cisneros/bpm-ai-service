# bpm-ai-service

Esqueleto base para un servicio FastAPI.

Para ejecutar en desarrollo:

```bash
python -m pip install -r requirements.txt
uvicorn main:app --reload
```

Rutas básicas:
- `/` - prueba simple
- `/api/v1/health` - estado del servicio
