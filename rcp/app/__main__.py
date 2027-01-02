import os
import threading

import uvicorn


def serve_public() -> None:
    """Drugi port, tylko strona pracownika i tylko lokalnie (patrz app/public.py)."""
    port = int(os.getenv("RCP_PUBLIC_PORT") or 8001)
    if port:
        config = uvicorn.Config("app.public:app", host="127.0.0.1", port=port, lifespan="off")
        threading.Thread(target=uvicorn.Server(config).run, name="public", daemon=True).start()


if __name__ == "__main__":
    serve_public()
    # Zawsze jeden proces: blokada terminala i harmonogram żyją w pamięci.
    uvicorn.run(
        "app.main:app",
        host=os.getenv("RCP_HOST") or "0.0.0.0",
        port=int(os.getenv("RCP_PORT") or 8000),
        workers=1,
    )
