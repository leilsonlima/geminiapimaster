# ==============================================================================
# Gemini API Master - Tarefas Assíncronas do Gemini (Health Checks)
# ==============================================================================

import logging
from celery import shared_task

from app.extensions import db
from app.models.gemini_models import GeminiProfile
from app.services.gemini_service import GeminiService

logger = logging.getLogger(__name__)

@shared_task(name='app.tasks.gemini_tasks.check_keys_health_task')
def check_keys_health_task():
    """
    Verifica a saúde (Health Check) de todos os perfis ativos do Gemini.
    Garante que as API Keys Oficiais não foram revogadas/esgotadas e que os 
    Cookies da Web (gemini.google.com) ainda são válidos e não expiraram.
    """
    logger.info("[HEALTH CHECK] Iniciando verificação de saúde dos perfis Gemini...")
    
    try:
        active_profiles = GeminiProfile.query.filter_by(is_active=True).all()
        
        if not active_profiles:
            logger.info("[HEALTH CHECK] Nenhum perfil ativo encontrado para verificar.")
            return {"success": True, "checked": 0, "failed": 0}

        checked_count = 0
        failed_profiles = []

        for profile in active_profiles:
            checked_count += 1
            logger.debug(f"[HEALTH CHECK] Testando perfil: {profile.name} ({profile.connection_type.value})")
            
            # Envia um prompt minúsculo que gasta quase 0 tokens apenas para validar a conexão
            prompt_teste = "Ping. Responda apenas com a palavra 'Pong' e nada mais."
            
            # Usa o serviço principal, que já sabe rotear e gerenciar a conexão
            resultado = GeminiService.generate_content(
                profile_name=profile.name,
                prompt=prompt_teste
            )

            # Se falhar, registra o erro para o administrador intervir
            if not resultado.get("success"):
                erro = resultado.get("error", "Erro Desconhecido")
                logger.error(f"[HEALTH CHECK ALERTA] O perfil '{profile.name}' FALHOU. Motivo: {erro}")
                
                failed_profiles.append({
                    "profile": profile.name,
                    "type": profile.connection_type.value,
                    "error": erro
                })
                
                # NOTA: Em um Gateway extremamente restrito, você poderia fazer:
                # profile.is_active = False 
                # db.session.commit()
                # Porém, é mais seguro apenas alertar para evitar falsos positivos (ex: instabilidade temporária do Google).
            else:
                logger.debug(f"[HEALTH CHECK] Perfil '{profile.name}' OK.")

        if failed_profiles:
            logger.warning(f"[HEALTH CHECK] Verificação concluída com falhas. {len(failed_profiles)} perfis estão offline.")
            # TODO Futuro: Integrar com Slack/Telegram/Email para notificar o admin em tempo real
        else:
            logger.info(f"[HEALTH CHECK] Verificação concluída com sucesso. Todos os {checked_count} perfis estão online.")

        return {
            "success": True, 
            "checked": checked_count, 
            "failed": len(failed_profiles),
            "failed_details": failed_profiles
        }

    except Exception as e:
        logger.error(f"[HEALTH CHECK] Erro crítico na execução da tarefa de verificação: {e}", exc_info=True)
        return {"success": False, "error": str(e)}