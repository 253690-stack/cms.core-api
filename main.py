import os
import sqlite3
import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, HTTPException, Header, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

DATABASE_URL = os.getenv("DATABASE_URL")
USE_POSTGRES = bool(DATABASE_URL)

if USE_POSTGRES:
    import psycopg2
    IntegrityError = psycopg2.IntegrityError
    PH = "%s"
else:
    IntegrityError = sqlite3.IntegrityError
    PH = "?"

app = FastAPI(title="CMS Core API - Producción", version="1.0.0")

# Habilitar CORS para React local (Vite) y producción (Vercel)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TOKEN_ADMIN = "Bearer token_admin_123"
DB_FILE = "cms_produccion.db"

def get_conn():
    if USE_POSTGRES:
        return psycopg2.connect(DATABASE_URL)
    return sqlite3.connect(DB_FILE)

# --- INICIALIZACIÓN DE BASE DE DATOS ---
def init_db():
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            document_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            status TEXT NOT NULL,
            canvas_blocks TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            published_at TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ssg_builds (
            build_id TEXT PRIMARY KEY,
            triggered_by TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_db()

# --- ESQUEMAS PYDANTIC ---
class CanvasBlock(BaseModel):
    block_id: Optional[str] = None
    block_type: str  # HEADING, SUBHEADING, PARAGRAPH, CODE, IMAGE
    order_index: int
    content_payload: Dict[str, Any]
    style_config: Dict[str, Any] = {
        "fontFamily": "Inter, sans-serif",
        "fontSize": "16px",
        "paddingTop": "12px",
        "paddingBottom": "12px",
        "textAlign": "left",
        "color": "#e6f1ff"
    }

class DocumentPayload(BaseModel):
    title: str
    slug: str
    status: str = "BORRADOR"  # BORRADOR | PUBLICADO
    canvas_blocks: List[CanvasBlock]

def verificar_auth(authorization: str):
    if authorization != TOKEN_ADMIN:
        raise HTTPException(status_code=401, detail="Token de administrador inválido")

def row_to_dict(row):
    return {
        "document_id": row[0],
        "title": row[1],
        "slug": row[2],
        "status": row[3],
        "canvas_blocks": json.loads(row[4]),
        "updated_at": row[5],
        "published_at": row[6]
    }

# --- API 1: ENDPOINTS DEL CMS ---

@app.get("/api/v1/documents")
def listar_documentos(status_filter: Optional[str] = Query(None, alias="status")):
    conn = get_conn()
    cursor = conn.cursor()
    if status_filter:
        cursor.execute(f"SELECT * FROM documents WHERE status = {PH} ORDER BY updated_at DESC", (status_filter,))
    else:
        cursor.execute("SELECT * FROM documents ORDER BY updated_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [row_to_dict(r) for r in rows]

@app.post("/api/v1/documents", status_code=status.HTTP_201_CREATED)
def crear_documento(doc: DocumentPayload, authorization: str = Header(...)):
    verificar_auth(authorization)
    doc_id = str(uuid.uuid4())
    ahora = datetime.now(timezone.utc).isoformat()
    pub_at = ahora if doc.status == "PUBLICADO" else None

    bloques = []
    for i, b in enumerate(doc.canvas_blocks):
        b_dict = b.model_dump()
        b_dict["block_id"] = b.block_id or str(uuid.uuid4())
        b_dict["order_index"] = i + 1
        bloques.append(b_dict)

    conn = get_conn()
    cursor = conn.cursor()
    try:
        cursor.execute(
            f"INSERT INTO documents VALUES ({PH}, {PH}, {PH}, {PH}, {PH}, {PH}, {PH})",
            (doc_id, doc.title, doc.slug, doc.status, json.dumps(bloques), ahora, pub_at)
        )
        conn.commit()
    except IntegrityError:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=409, detail="Ya existe un artículo con ese slug")
    conn.close()

    if doc.status == "PUBLICADO":
        disparar_build_ssg(f"Publicación directa: {doc.slug}")

    return {
        "document_id": doc_id,
        "title": doc.title,
        "slug": doc.slug,
        "status": doc.status,
        "canvas_blocks": bloques,
        "updated_at": ahora,
        "published_at": pub_at
    }

@app.put("/api/v1/documents/{document_id}")
def actualizar_documento(document_id: str, doc: DocumentPayload, authorization: str = Header(...)):
    verificar_auth(authorization)
    ahora = datetime.now(timezone.utc).isoformat()

    bloques = []
    for i, b in enumerate(doc.canvas_blocks):
        b_dict = b.model_dump()
        b_dict["block_id"] = b.block_id or str(uuid.uuid4())
        b_dict["order_index"] = i + 1
        bloques.append(b_dict)

    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(f"SELECT published_at FROM documents WHERE document_id = {PH}", (document_id,))
    existente = cursor.fetchone()
    if not existente:
        conn.close()
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    pub_at = existente[0] or (ahora if doc.status == "PUBLICADO" else None)

    try:
        cursor.execute(f"""
            UPDATE documents 
            SET title = {PH}, slug = {PH}, status = {PH}, canvas_blocks = {PH}, updated_at = {PH}, published_at = {PH}
            WHERE document_id = {PH}
        """, (doc.title, doc.slug, doc.status, json.dumps(bloques), ahora, pub_at, document_id))
        conn.commit()
    except IntegrityError:
        conn.rollback()
        conn.close()
        raise HTTPException(status_code=409, detail="Ya existe otro artículo con ese slug")
    conn.close()

    if doc.status == "PUBLICADO":
        disparar_build_ssg(f"Actualización de publicación: {doc.slug}")

    return {"message": "Documento actualizado", "document_id": document_id, "status": doc.status}

@app.delete("/api/v1/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_documento(document_id: str, authorization: str = Header(...)):
    verificar_auth(authorization)
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(f"SELECT slug, status FROM documents WHERE document_id = {PH}", (document_id,))
    doc = cursor.fetchone()
    if not doc:
        conn.close()
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    cursor.execute(f"DELETE FROM documents WHERE document_id = {PH}", (document_id,))
    conn.commit()
    conn.close()

    if doc[1] == "PUBLICADO":
        disparar_build_ssg(f"Eliminación de artículo publicado: {doc[0]}")
    return None

# --- API 2: ENDPOINT DE COMPILACIÓN ESTÁTICA / WEBHOOK SSG ---
def disparar_build_ssg(motivo: str):
    build_id = str(uuid.uuid4())[:8]
    ahora = datetime.now(timezone.utc).isoformat()
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(f"INSERT INTO ssg_builds VALUES ({PH}, {PH}, {PH}, {PH})", (build_id, motivo, "COMPILADO_OK", ahora))
    conn.commit()
    conn.close()
    return {"build_id": build_id, "status": "COMPILADO_OK", "triggered_by": motivo, "timestamp": ahora}

@app.post("/api/v1/ssg/build")
def webhook_ssg_build(motivo: str = "Disparo manual desde Consola"):
    return disparar_build_ssg(motivo)

@app.get("/api/v1/ssg/status")
def estado_builds_ssg():
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM ssg_builds ORDER BY created_at DESC LIMIT 5")
    rows = cursor.fetchall()
    conn.close()
    return [{"build_id": r[0], "triggered_by": r[1], "status": r[2], "created_at": r[3]} for r in rows]