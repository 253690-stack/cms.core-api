from fastapi import FastAPI

app = FastAPI()

@app.get("/estudiantes/saludo")
def saludar_estudiante():
    return "Portal de estudiantes listo"

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("estudiantes:app", reload=True)