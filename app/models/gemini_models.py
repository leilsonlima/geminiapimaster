# ==============================================================================
# Gemini API Master - Modelos de Perfis e Conexões Gemini
# ==============================================================================

import enum
import json
import logging
from datetime import datetime
from sqlalchemy.orm import relationship

# Importação da instância do SQLAlchemy limpa do nosso Gateway
from app.extensions import db

logger = logging.getLogger(__name__)

# ==============================================================================
# Enums de Configuração
# ==============================================================================
class GeminiModelEnum(str, enum.Enum):
    GEMINI_1_5_PRO = "gemini-1.5-pro"
    GEMINI_1_5_FLASH = "gemini-1.5-flash"
    GEMINI_1_5_FLASH_8B = "gemini-1.5-flash-8b"
    GEMINI_2_0_FLASH_EXP = "gemini-2.0-flash-exp"

class GeminiSafetyLevel(str, enum.Enum):
    BLOCK_NONE = "BLOCK_NONE"
    BLOCK_ONLY_HIGH = "BLOCK_ONLY_HIGH"
    BLOCK_MEDIUM_AND_ABOVE = "BLOCK_MEDIUM_AND_ABOVE"
    BLOCK_LOW_AND_ABOVE = "BLOCK_LOW_AND_ABOVE"

class GeminiConnectionType(str, enum.Enum):
    OFFICIAL_API = "official_api"
    WEB_CLIENT = "web_client" 

# ==============================================================================
# Modelos de Banco de Dados
# ==============================================================================
class GeminiWebCookie(db.Model):
    """
    Armazena os cookies extraídos do navegador para uso com a API Não-Oficial.
    Pode ser compartilhado entre múltiplos perfis se necessário.
    """
    __tablename__ = 'gemini_web_cookies'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    cookies_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {"id": self.id, "name": self.name}

class GeminiProfile(db.Model):
    """
    Representa uma configuração/persona do Gemini.
    O Gateway usará estes perfis para saber qual chave, modelo e regras de 
    segurança aplicar antes de fazer o proxy da requisição.
    """
    __tablename__ = 'gemini_profiles'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    
    # Credenciais
    connection_type = db.Column(db.Enum(GeminiConnectionType), default=GeminiConnectionType.OFFICIAL_API, nullable=False)
    api_key = db.Column(db.String(255), nullable=True) 
    web_cookies = db.Column(db.Text, nullable=True) # Legado/Fallback direto no perfil
    
    # Configurações do Modelo
    model_name = db.Column(db.String(100), default="gemini-1.5-flash", nullable=False)
    temperature = db.Column(db.Float, default=1.0)
    top_p = db.Column(db.Float, default=0.95)
    top_k = db.Column(db.Integer, default=40)
    max_output_tokens = db.Column(db.Integer, default=8192)
    stop_sequences = db.Column(db.String(255), nullable=True)
    response_mime_type = db.Column(db.String(50), default="text/plain")
    
    # Instruções e Cache
    system_instruction = db.Column(db.Text, nullable=True)
    enable_context_caching = db.Column(db.Boolean, default=False)
    cached_content_name = db.Column(db.String(255), nullable=True)
    
    # Níveis de Segurança (Safety Rails)
    safety_harassment = db.Column(db.Enum(GeminiSafetyLevel), default=GeminiSafetyLevel.BLOCK_NONE)
    safety_hate_speech = db.Column(db.Enum(GeminiSafetyLevel), default=GeminiSafetyLevel.BLOCK_NONE)
    safety_sexually_explicit = db.Column(db.Enum(GeminiSafetyLevel), default=GeminiSafetyLevel.BLOCK_NONE)
    safety_dangerous_content = db.Column(db.Enum(GeminiSafetyLevel), default=GeminiSafetyLevel.BLOCK_NONE)
    safety_civic_integrity = db.Column(db.Enum(GeminiSafetyLevel), default=GeminiSafetyLevel.BLOCK_NONE)

    # Auditoria
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relacionamentos
    cookie_id = db.Column(db.Integer, db.ForeignKey('gemini_web_cookies.id'), nullable=True)
    cookie_profile = relationship("GeminiWebCookie", backref="used_by_profiles")

    # ==========================================================================
    # Lógica de Negócios Acoplada (Validada)
    # ==========================================================================
    def get_stop_sequences_list(self):
        if not self.stop_sequences:
            return None
        return [s.strip() for s in self.stop_sequences.split(',') if s.strip()]

    def to_config_dict(self):
        config = {
            "temperature": self.temperature,
            "top_p": self.top_p,
            "top_k": self.top_k,
            "max_output_tokens": self.max_output_tokens,
            "response_mime_type": self.response_mime_type,
            "stop_sequences": self.get_stop_sequences_list(),
            "safety_settings": self._get_safety_settings_list()
        }
        return {k: v for k, v in config.items() if v is not None}
    
    def get_cookies_dict(self):
        """Parseia o JSON de cookies do banco para o formato dict exigido pelas libs HTTP."""
        if self.cookie_profile and self.cookie_profile.cookies_json:
            source_json = self.cookie_profile.cookies_json
        elif self.web_cookies:
            source_json = self.web_cookies
        else:
            return {}

        try:
            raw_data = json.loads(source_json)
            if isinstance(raw_data, list):
                cookie_dict = {}
                for item in raw_data:
                    if 'name' in item and 'value' in item:
                        cookie_dict[item['name']] = item['value']
                return cookie_dict
            if isinstance(raw_data, dict):
                return raw_data
            return {}
        except Exception as e:
            logger.error(f"Erro ao parsear cookies do perfil {self.name}: {e}")
            return {}

    def _get_safety_settings_list(self):
        return [
            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": self.safety_harassment.value},
            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": self.safety_hate_speech.value},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": self.safety_sexually_explicit.value},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": self.safety_dangerous_content.value},
            {"category": "HARM_CATEGORY_CIVIC_INTEGRITY", "threshold": self.safety_civic_integrity.value if self.safety_civic_integrity else "BLOCK_NONE"},
        ]