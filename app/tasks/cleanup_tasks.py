# ==============================================================================
# Gemini API Master - Tarefas de Limpeza e Retenção (Celery / Background)
# ==============================================================================

import logging
from datetime import datetime, timedelta
from celery import shared_task
from flask import current_app

from app.extensions import db
from app.models.gateway_models import AccessLog
from app.models.ai_chat_models import AIChatSession, AIChatMessage

logger = logging.getLogger(__name__)

# ==============================================================================
# 1. Limpeza de Logs de Acesso (Billing & Auditoria)
# Agendamento: Diário (Madrugada)
# ==============================================================================
@shared_task(name='app.tasks.cleanup_tasks.enforce_log_retention_policies')
def enforce_log_retention_policies():
    """
    Remove registros de AccessLog mais antigos que o limite configurado.
    Em produção, é vital para evitar que o banco de dados encha (Table Bloat).
    """
    try:
        # Busca a configuração de retenção (Padrão: 30 dias se não estiver no .env)
        retention_days = current_app.config.get('LOG_RETENTION_DAYS', 30)
        cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
        
        logger.info(f"[CLEANUP] Iniciando limpeza de AccessLogs anteriores a {cutoff_date}...")

        # A exclusão em lote (bulk delete) é muito mais rápida do que deletar um a um
        deleted_count = db.session.query(AccessLog).filter(
            AccessLog.created_at < cutoff_date
        ).delete(synchronize_session=False)
        
        db.session.commit()
        
        logger.info(f"[CLEANUP] Sucesso. {deleted_count} logs de acesso antigos removidos.")
        return {"success": True, "deleted_logs": deleted_count}

    except Exception as e:
        db.session.rollback()
        logger.error(f"[CLEANUP] Erro crítico ao limpar AccessLogs: {e}", exc_info=True)
        return {"success": False, "error": str(e)}


# ==============================================================================
# 2. Manutenção de Histórico de Conversas (Contexto de IA)
# Agendamento: Por hora
# ==============================================================================
@shared_task(name='app.tasks.cleanup_tasks.run_access_log_retention')
def run_access_log_retention():
    """
    Realiza manutenções secundárias, como limpar sessões de chat vazias ou 
    muito antigas geradas por clientes da API que esqueceram de encerrá-las.
    Isso otimiza as consultas na rota de /v1/chat/completions.
    """
    try:
        logger.info("[CLEANUP] Iniciando verificação de sessões de chat órfãs/antigas...")
        
        # Define limite para chats: Apaga sessões intocadas há mais de 60 dias
        chat_cutoff_date = datetime.utcnow() - timedelta(days=60)
        
        # 1. Busca sessões expiradas
        stale_sessions = AIChatSession.query.filter(
            AIChatSession.updated_at < chat_cutoff_date
        ).all()
        
        deleted_sessions = 0
        for session in stale_sessions:
            db.session.delete(session) # O cascade do model apaga as AIChatMessage atreladas
            deleted_sessions += 1
            
        # 2. Opcional: Apagar sessões totalmente vazias (sem mensagens) criadas há mais de 1 dia
        empty_cutoff = datetime.utcnow() - timedelta(days=1)
        empty_sessions = db.session.query(AIChatSession).outerjoin(AIChatMessage).filter(
            AIChatSession.created_at < empty_cutoff,
            AIChatMessage.id == None
        ).all()
        
        for es in empty_sessions:
            db.session.delete(es)
            deleted_sessions += 1

        db.session.commit()
        
        logger.info(f"[CLEANUP] Concluído. {deleted_sessions} sessões de chat removidas.")
        return {"success": True, "deleted_sessions": deleted_sessions}

    except Exception as e:
        db.session.rollback()
        logger.error(f"[CLEANUP] Erro ao limpar Chat Sessions: {e}")
        return {"success": False, "error": str(e)}