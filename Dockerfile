# ==============================================================================
# Gemini API Master - Production Dockerfile
# ==============================================================================

# Imagem base oficial do Python (Slim para reduzir o tamanho)
FROM python:3.10-slim

# Evita a criação de arquivos .pyc e força o log direto no terminal (sem buffer)
# CORREÇÃO: FLASK_APP atualizado para o módulo correto
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_APP=app.run \
    FLASK_ENV=production

# Define o diretório de trabalho
WORKDIR /app

# Instala dependências do sistema necessárias para compilar pacotes Python (ex: cryptography, gevent)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Cria um usuário não-root por questões de segurança em produção
RUN adduser --disabled-password --gecos '' geminiuser

# Copia apenas o arquivo de requisitos primeiro (aproveita o cache do Docker)
COPY requirements.txt .

# Atualiza o pip e instala as dependências
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copia todo o código da aplicação para o container
COPY . .

# Ajusta as permissões para o usuário não-root
RUN chown -R geminiuser:geminiuser /app

# Altera para o usuário seguro
USER geminiuser

# Expõe a porta que o Gunicorn vai utilizar
EXPOSE 5000

# CORREÇÃO: Apontando o Gunicorn para app.run:app ao invés de run:app
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "--worker-class", "gevent", "--timeout", "120", "app.run:app"]