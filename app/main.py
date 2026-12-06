from fastapi import FastAPI

app = FastAPI(
    title="Sala Livre API",
    description="API para gerenciamento de reservas de salas de reunião.",
    version="1.0.0",
)


@app.get("/")
def root():
    return {"message": "Sala Livre API está funcionando!"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}