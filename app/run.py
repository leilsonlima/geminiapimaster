import os
from app import create_app
from app.extensions import celery, db

# ==============================================================================
# Instância Global da Aplicação (Entrypoint para Gunicorn)
# Comando Docker: gunicorn --bind 0.0.0.0:5000 run:app
# ==============================================================================
app = create_app()

# Garante que o banco de dados seja inicializado antes de receber requisições
with app.app_context():
    try:
        db.create_all()
        print("--- SETUP --- Tabelas do banco de dados verificadas/criadas com sucesso.")
    except Exception as e:
        print(f"--- ERRO --- Falha ao criar tabelas no banco de dados: {e}")

# O objeto 'celery' é importado do app.extensions e já foi injetado com 
# o Application Context dentro de create_app(). 
# Ele é exposto aqui para o worker e o beat iniciarem corretamente.
# Comando Docker Worker: celery -A run.celery worker
# Comando Docker Beat: celery -A run.celery beat

if __name__ == '__main__':
    # ==========================================================================
    # Fallback para Desenvolvimento Local (Sem Docker/Gunicorn)
    # ==========================================================================
    port = int(os.environ.get('PORT', 5000))
    debug_mode = os.environ.get('FLASK_DEBUG', '0') == '1'
    
    # Previne que o Flask inicie duas instâncias em modo debug junto com o Celery
    app.run(host='0.0.0.0', port=port, debug=debug_mode, use_reloader=debug_mode)