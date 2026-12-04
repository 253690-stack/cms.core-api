from pydantic import BaseModel, Field
from typing import List, Optional, Any, Dict
from datetime import datetime
from enums import TargetType, DocumentStatus, BlockType

# --- BLOQUES DEL LIENZO ---
class CanvasBlockIn(BaseModel):
    block_type: BlockType
    order_index: int
    content_payload: Dict[str, Any]
    style_config: Optional[Dict[str, Any]] = None

class CanvasBlockOut(CanvasBlockIn):
    block_id: str

# --- CREACIÓN DE DOCUMENTO (Paso 5 - Endpoint 5) ---
class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=5)
    slug: str = Field(..., pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    content_type: TargetType
    template_id: str
    metadata_values: Optional[Dict[str, Any]] = None
    canvas_blocks: List[CanvasBlockIn]

# --- RESPUESTA DE DOCUMENTO (Paso 5 - Endpoint 6) ---
class DocumentOut(BaseModel):
    document_id: str
    title: str
    slug: str
    content_type: TargetType
    status: DocumentStatus
    template_id: str
    frozen_template: Optional[Dict[str, Any]] = None
    metadata_values: Optional[Dict[str, Any]] = None
    canvas_blocks: List[CanvasBlockOut]
    updated_at: datetime
    published_at: Optional[datetime] = None