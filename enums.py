from enum import Enum

class TargetType(str, Enum):
    DEV_BLOG = "DEV_BLOG"
    LANDING_CV = "LANDING_CV"

class DocumentStatus(str, Enum):
    BORRADOR = "BORRADOR"
    EN_REVISION = "EN_REVISION"
    PUBLICADO = "PUBLICADO"
    ARCHIVADO = "ARCHIVADO"

class BlockType(str, Enum):
    HEADING = "HEADING"
    PARAGRAPH = "PARAGRAPH"
    CODE = "CODE"