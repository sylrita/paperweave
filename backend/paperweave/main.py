import uvicorn

from paperweave.api import create_app
from paperweave.config import get_settings

settings = get_settings()
app = create_app(settings)


if __name__ == "__main__":
    uvicorn.run("paperweave.main:app", host=settings.host, port=settings.port, reload=True)
