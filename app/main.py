
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, users, rooms, reservations
from app.core.config import settings


app = FastAPI(
    title="Sala Livre API",
    description="API para gerenciamento de reservas de salas de reunião.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(rooms.router, prefix="/api/v1")
app.include_router(reservations.router, prefix="/api/v1")


@app.get("/")
def root():
    return {"message": "Sala Livre API está funcionando!"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}
