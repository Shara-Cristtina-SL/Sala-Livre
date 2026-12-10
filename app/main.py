from fastapi import FastAPI

from app.api.routes import auth, users, rooms, reservations

app = FastAPI(
    title="Sala Livre API",
    description="API para gerenciamento de reservas de salas de reunião.",
    version="1.0.0",
)


app.include_router(
    users.router,
    prefix="/api/v1",
)

app.include_router(
    auth.router,
    prefix="/api/v1",
)

app.include_router(
    rooms.router,
    prefix="/api/v1",
    )

app.include_router(
    reservations.router,
    prefix="/api/v1",
)

@app.get("/")
def root():
    return {"message": "Sala Livre API está funcionando!"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}
