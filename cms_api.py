from fastapi import FastAPI, HTTPException, Query, Response, status, Header
from pydantic import BaseModel
from typing import Optional, List
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="CMS Headless API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# TOKEN DE ADMINISTRADOR SIMULADO
TOKEN_SECRETO = "Bearer token_admin_123"

# --- BASE DE DATOS EN MEMORIA ---
db_landing = {
    "perfil": {
        "nombre": "Brandon Cruz",
        "titulo": "Ingeniero en Sistemas",
        "descripcion": "Especializado en aplicaciones web robustas y optimizadas."
    },
    "skills": ["C", "C++", "Java", "Python", "HTML", "Figma"],
    "proyectos": [
        {"id": 1, "titulo": "Teorema de Bayes en Python", "tech": ["Python", "VS Code"]},
        {"id": 2, "titulo": "VitalDent", "tech": ["Java", "MySQL"]}
    ]
}

db_posts = [
    {
        "id": "post-101",
        "titulo": "Mi primer entrada sobre APIs",
        "contenido": "Las APIs REST son fundamentales...",
        "imagen_url": "https://midominio.com/img1.jpg",
        "estado": "published"
    },
    {
        "id": "post-102",
        "titulo": "Borrador sobre FastAPI",
        "contenido": "Aprendiendo a estructurar endpoints...",
        "imagen_url": None,
        "estado": "draft"
    }
]

# --- MODELOS ---
class PostIn(BaseModel):
    titulo: str
    contenido: str
    imagen_url: Optional[str] = None
    estado: str = "draft"

class PostOut(BaseModel):
    id: str
    titulo: str
    contenido: str
    imagen_url: Optional[str] = None
    estado: str


# --- FUNCIÓN PARA VALIDAR TOKEN ---
def verificar_token_admin(authorization: str):
    if authorization != TOKEN_SECRETO:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token no válido o no proporcionado"
        )


# --- ENDPOINTS ---

# 1. Lectura de Landing Page (Pública)
@app.get("/api/v1/admin/landing")
def obtener_landing():
    return {"status": 200, "data": db_landing}


# 2. Consultar Posts (Pública o filtrada)
@app.get("/api/v1/admin/posts", response_model=List[PostOut])
def obtener_posts(status: Optional[str] = Query(None)):
    if status:
        return [p for p in db_posts if p["estado"] == status]
    return db_posts


# 3. Crear nuevo Borrador/Post (PROTEGIDO CON TOKEN)
@app.post("/api/v1/admin/posts", response_model=PostOut, status_code=status.HTTP_201_CREATED)
def crear_post(post: PostIn, authorization: str = Header(...)):
    verificar_token_admin(authorization)
    
    nuevo_id = f"post-{len(db_posts) + 101}"
    nuevo_post = {
        "id": nuevo_id,
        "titulo": post.titulo,
        "contenido": post.contenido,
        "imagen_url": post.imagen_url,
        "estado": post.estado
    }
    db_posts.append(nuevo_post)
    return nuevo_post


# 4. Cambiar Estado / Editar Post (PROTEGIDO CON TOKEN)
@app.put("/api/v1/admin/posts/{post_id}", response_model=PostOut)
def actualizar_post(post_id: str, post_actualizado: PostIn, authorization: str = Header(...)):
    verificar_token_admin(authorization)
    
    for post in db_posts:
        if post["id"] == post_id:
            post["titulo"] = post_actualizado.titulo
            post["contenido"] = post_actualizado.contenido
            post["imagen_url"] = post_actualizado.imagen_url
            post["estado"] = post_actualizado.estado
            return post
    raise HTTPException(status_code=404, detail="Post no encontrado")