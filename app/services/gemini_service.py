# ==============================================================================
# Gemini API Master - Motor de Roteamento de IA (API vs WEB)
# ==============================================================================

from google import genai
from google.genai import types
from flask import current_app
import logging
import json

# Importações da nossa nova arquitetura limpa
from app.models.gemini_models import GeminiProfile, GeminiConnectionType
from app.services.gemini_web_backend import GeminiWebBackend 

logger = logging.getLogger(__name__)

class GeminiService:
    @staticmethod
    def get_client(api_key: str) -> genai.Client:
        if not api_key: 
            raise ValueError("API Key é obrigatória.")
        return genai.Client(api_key=api_key, http_options={'api_version': 'v1beta'})

    @staticmethod
    def list_available_models(api_key: str) -> list:
        try:
            client = GeminiService.get_client(api_key)
            models = []
            for m in client.models.list():
                try:
                    full = getattr(m, 'name', '')
                    if full.startswith('models/'):
                        full = full.replace('models/', '')
                    
                    # Filtra de forma simplificada e robusta apenas para modelos 'gemini' 
                    # Ignorando checagens de métodos de geração da SDK antiga
                    if 'gemini' in full.lower():
                        models.append({"id": full, "display_name": getattr(m, 'display_name', full)})
                except Exception as loop_e: 
                    continue
            
            return sorted(models, key=lambda x: x['id'], reverse=True)
        except Exception as e:
            logger.error(f"Erro listar modelos: {e}")
            return []

    @staticmethod
    def generate_content(profile_name: str, prompt: str, image_path: str = None, system_instruction_override: str = None, context_ids: dict = None, file_content=None, file_name=None, file_mime="text/plain") -> dict:
        try:
            profile = GeminiProfile.query.filter_by(name=profile_name, is_active=True).first()
            if not profile: 
                return {"success": False, "error": f"Perfil '{profile_name}' não encontrado."}

            sys_inst = system_instruction_override if system_instruction_override else profile.system_instruction

            if sys_inst:
                try:
                    project_name = current_app.config.get('PROJECT_NAME')
                    if project_name:
                        sys_inst = sys_inst.replace('$PROJECT_NAME', str(project_name)).replace('{PROJECT_NAME}', str(project_name))
                except RuntimeError:
                    pass 

            config_dict = {}
            if hasattr(profile, 'to_config_dict'):
                config_dict = profile.to_config_dict() or {}
            
            max_tokens = config_dict.get('max_output_tokens') or 8192

            # ==================================================================
            # ROTA 1: MODO WEB CLIENT (API NÃO-OFICIAL)
            # ==================================================================
            if profile.connection_type == GeminiConnectionType.WEB_CLIENT:
                logger.info(f"Modo Web: {profile.name}")
                cookies = profile.get_cookies_dict()
                if not cookies: 
                    return {"success": False, "error": "Cookies ausentes."}
                
                content_str = None
                if isinstance(file_content, str): 
                    content_str = file_content
                elif isinstance(file_content, bytes): 
                    try: 
                        content_str = file_content.decode('utf-8')
                    except: pass 
                
                final_p = prompt
                final_fc = file_content
                final_fn = file_name
                final_fm = file_mime

                if content_str and len(content_str) < 40000: 
                    logger.info("📉 Smart Downgrade: Texto.")
                    final_p = f"{prompt}\n\nDATA:\n```json\n{content_str}\n```"
                    final_fc = None; final_fn = None
                elif not file_content and len(final_p) > 40000:
                    logger.info("📈 Smart Upgrade: Arquivo.")
                    final_fc = final_p; final_fn = "context.txt"
                    final_p = "IMPORTANTE: O arquivo anexado contém o SYSTEM PROMPT e as REGRAS DE SAÍDA. Siga ESTRITAMENTE as instruções contidas no arquivo quanto ao formato e conteúdo."
                    final_fm = "text/plain"

                if final_fc and (str(final_fn).endswith('.json') or final_fm == 'application/json'):
                    final_fn = "dados.txt"; final_fm = "text/plain"

                if sys_inst:
                    final_p = f"--- SYSTEM ---\n{sys_inst}\n--- USER ---\n{final_p}"

                wb = GeminiWebBackend(cookies)
                return wb.generate_content(final_p, profile.model_name, image_path, context_ids, None, final_fc, final_fn, final_fm)
            
            # ==================================================================
            # ROTA 2: MODO API OFICIAL (SDK GOOGLE)
            # ==================================================================
            logger.info(f"Modo API: {profile.name}")
            client = GeminiService.get_client(profile.api_key)
            gen_cfg = types.GenerateContentConfig(
                temperature=config_dict.get('temperature'),
                max_output_tokens=max_tokens,
                response_mime_type=config_dict.get('response_mime_type', 'text/plain'),
                system_instruction=sys_inst
            )

            contents = []
            if image_path:
                with open(image_path, "rb") as f: 
                    contents.append(types.Part.from_bytes(data=f.read(), mime_type="image/jpeg"))
            
            if file_content:
                if isinstance(file_content, bytes): 
                    file_content = file_content.decode('utf-8', errors='ignore')
                contents.append(types.Part.from_text(text=f"ANEXO ({file_name}):\n{file_content}\n\n{prompt}"))
            else:
                contents.append(types.Part.from_text(text=prompt))

            response = client.models.generate_content(model=profile.model_name, contents=contents, config=gen_cfg)
            
            if response.text: 
                usage_data = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
                if hasattr(response, 'usage_metadata') and response.usage_metadata:
                    usage_data["prompt_tokens"] = getattr(response.usage_metadata, 'prompt_token_count', 0)
                    usage_data["completion_tokens"] = getattr(response.usage_metadata, 'candidates_token_count', 0)
                    usage_data["total_tokens"] = getattr(response.usage_metadata, 'total_token_count', 0)

                return {
                    "success": True, 
                    "text": response.text,
                    "usage": usage_data,
                    "context_ids": {}
                }
            
            return {"success": False, "error": "Vazio"}

        except Exception as e:
            logger.error(f"GeminiService Error: {e}", exc_info=True)
            return {"success": False, "error": str(e)}

    @staticmethod
    def generate_content_temp(api_key: str, model: str, prompt: str) -> dict:
        try:
            client = GeminiService.get_client(api_key)
            resp = client.models.generate_content(model=model, contents=prompt)
            return {"success": True, "text": resp.text}
        except Exception as e: 
            return {"success": False, "error": str(e)}