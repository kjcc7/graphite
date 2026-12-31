import os

import uvicorn

if __name__ == "__main__":
    # Zawsze jeden proces: blokada terminala i harmonogram żyją w pamięci.
    uvicorn.run(
        "app.main:app",
        host=os.getenv("RCP_HOST") or "0.0.0.0",
        port=int(os.getenv("RCP_PORT") or 8000),
        workers=1,
    )
