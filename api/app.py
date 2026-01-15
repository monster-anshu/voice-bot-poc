from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from state.lifespan import lifespan


def create_app() -> FastAPI:
    app = FastAPI(lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from api.health import router as health_router
    from api.webrtc import router as webrtc_router
    from api.websocket import router as ws_router

    app.include_router(health_router)
    app.include_router(ws_router)
    app.include_router(webrtc_router)

    return app
