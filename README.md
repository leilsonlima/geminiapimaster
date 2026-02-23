# 🤖 Gemini API Master (Gateway & WAF)

![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)
![Python](https://img.shields.io/badge/Python-3.10-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?logo=flask&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)

O **Gemini API Master** é um Gateway Avançado e WAF (Web Application Firewall) de código aberto projetado para gerenciar, rotear, proteger e auditar o consumo da API do Google Gemini. 

Ele atua como um escudo centralizador entre as suas aplicações (clientes) e os servidores do Google, permitindo que você distribua chaves de acesso com limites de uso, armazene logs detalhados, teste modelos em um playground integrado e até utilize o modo "Web Client" gratuito como *fallback*.

---

## ✨ Principais Funcionalidades

- 🛡️ **WAF & Rate Limiting:** Proteção ativa contra abusos e ataques DDoS. Defina limites de requisições por minuto e consumo máximo de tokens por cliente integrado.
- 🔑 **Gestão Autônoma de Chaves:** Crie chaves de API próprias para distribuir a diferentes setores, aplicativos ou clientes externos, sem jamais expor sua API Key original do Google.
- 🔀 **Multi-Roteamento de IA:** Suporte nativo à **API Oficial** do Google AI Studio e ao inovador modo **Web Client** (consumo gratuito simulando a interface web via cookies).
- 🧠 **Playground Integrado:** Teste seus perfis de IA diretamente do painel administrativo, com suporte a anexo de arquivos, imagens e histórico de conversas.
- 📊 **Auditoria e Logs Restritos:** Acompanhe em tempo real o consumo de todos os seus clientes, com retenção automática configurável e contagem de tokens.
- ⚙️ **Configuração Granular:** Controle total sobre parâmetros avançados por perfil (`Temperature`, `Max Tokens`, `Top-P`, `Top-K`, `Safety Settings`, `Mime Type` e `Context Caching`).
- 🐳 **Pronto para Produção:** Arquitetura robusta conteinerizada com **Gunicorn (Gevent)**, **Celery** (processamento assíncrono), **Redis** (cache e broker) e **MariaDB** (banco relacional).

---

## 🚀 Como Instalar e Executar (Deploy)

O projeto foi construído com foco em alta disponibilidade e conteinerização. A maneira oficial e recomendada de realizar o deploy é utilizando o **Docker Compose**.

### Pré-requisitos
- [Git](https://git-scm.com/) instalado.
- [Docker](https://docs.docker.com/get-docker/) instalado.
- [Docker Compose](https://docs.docker.com/compose/install/) instalado.

### Passo 1: Clonar o Repositório
```bash
git clone [https://github.com/leilsonlima/geminiapimaster]
cd geminiapimaster
```

### Passo 2: Configurar Variáveis de Ambiente
Crie um arquivo `.env` na raiz do projeto contendo as credenciais de segurança do seu ambiente. Utilize o modelo abaixo:

```ini
# ==========================================
# Configurações Essenciais
# ==========================================
PROJECT_NAME="Gemini API Master"
SECRET_KEY="SUA_CHAVE_SECRETA_MUITO_SEGURA_E_ALEATORIA_AQUI"
TIMEZONE="America/Sao_Paulo"
PORT=5001

# ==========================================
# Banco de Dados (MariaDB)
# ==========================================
DB_ROOT_PASSWORD="senha_super_segura_do_root"
SQLALCHEMY_DATABASE_URI="mysql+pymysql://gemini_user:gemini_pass@db:3306/gemini_master_db"

# ==========================================
# Segurança WAF & Criptografia
# ==========================================
# Chave de 32 caracteres usada para encriptar as API Keys no banco
MASTER_ENCRYPTION_KEY="CHAVE_DE_CRIPTOGRAFIA_32_CARACTERES!"
ENCRYPTION_SALT="UM_SALT_ALEATORIO_QUALQUER_AQUI"

# ==========================================
# Políticas de Retenção
# ==========================================
MAX_REQUESTS_PER_MINUTE=60
LOG_RETENTION_DAYS=30
```

### Passo 3: Build e Start dos Contêineres
Com o terminal na raiz do projeto (onde está o `docker-compose.yml`), execute o comando para iniciar a infraestrutura:

```bash
docker compose up -d --build
```
> **Nota:** O Docker fará o download das imagens do MariaDB, Redis e Python, construirá a aplicação, inicializará as tabelas do banco de dados automaticamente e subirá os workers (Celery e Beat).

### Passo 4: Setup Inicial do Administrador Master
Assim que os contêineres estiverem rodando (`Healthy`), você precisa criar a conta de acesso ao painel:

1. Abra seu navegador e acesse a rota de setup: 
   👉 `http://SEU_IP_OU_LOCALHOST:5001/auth/setup`
2. Crie sua conta de administrador (este link se autodestrói após o primeiro uso por segurança).
3. Após o cadastro, faça login no painel em: 
   👉 `http://SEU_IP_OU_LOCALHOST:5001/auth/login`

---

## 💻 Guia Rápido de Uso

### 1. Criando Perfis de IA
O Gateway pode gerenciar múltiplos modelos e rotas simultaneamente.
- Vá em **Configuração IA > Perfis de IA** e clique em **Novo Perfil**.
- Dê um nome ao perfil (ex: `gemini-1.5-pro-oficial`).
- **Modo Oficial:** Insira sua API Key do Google AI Studio. Você pode usar o botão de busca (Lupa) para importar a lista atualizada de modelos direto da sua conta.
- **Modo Web Client (Gratuito):** Permite usar o modelo base sem chave de API. Exige a inserção de um JSON com seus cookies de sessão exportados da página web do Google Gemini.

### 2. Cadastrando Clientes e Gerando Chaves
Para que suas aplicações externas consumam a IA, elas precisam de uma permissão.
- Vá em **Clientes/Chaves > Novo Cliente**.
- Defina os limites de segurança (Taxa de requisições por minuto e limite mensal de tokens).
- Salve para gerar o `Token de Acesso` exclusivo deste cliente.

---

## 🔌 Documentação da API (Para Integração)

Suas aplicações não devem mais enviar requisições para o Google. Elas devem apontar para o seu servidor Master.

### Endpoint Principal (Geração de Texto)
**POST** `/api/v1/generate`

**Headers Obrigatórios:**
- `Authorization: Bearer SEU_TOKEN_DE_CLIENTE_GERADO`
- `Content-Type: application/json`

**Body (JSON):**
```json
{
  "profile": "nome-do-perfil-cadastrado-no-painel",
  "prompt": "Resuma a importância de um API Gateway em 3 tópicos."
}
```

**Exemplo de Requisição (cURL):**
```bash
curl -X POST http://SEU_IP_OU_LOCALHOST:5001/api/v1/generate \
  -H "Authorization: Bearer 1234567890abcdef..." \
  -H "Content-Type: application/json" \
  -d '{
    "profile": "gemini-1.5-pro-oficial",
    "prompt": "Qual é a velocidade da luz?"
  }'
```

**Exemplo de Resposta (JSON):**
```json
{
  "success": true,
  "text": "A velocidade da luz no vácuo é de aproximadamente 299.792 quilômetros por segundo.",
  "usage": {
    "prompt_tokens": 12,
    "completion_tokens": 15,
    "total_tokens": 27
  },
  "context_ids": {}
}
```


---

## 🤝 Contribuição

Contribuições são sempre bem-vindas! Sinta-se à vontade para abrir uma *Issue* relatando bugs ou sugerindo melhorias, ou enviar um *Pull Request* com suas correções.

1. Faça um Fork do projeto.
2. Crie uma branch para sua feature (`git checkout -b feature/MinhaNovaFeature`).
3. Faça o commit de suas alterações (`git commit -m 'feat: Adicionando uma nova feature'`).
4. Faça o push para a branch (`git push origin feature/MinhaNovaFeature`).
5. Abra um Pull Request.

---

## 📄 Licença

Este projeto está licenciado sob a licença **MIT**. Veja o arquivo `LICENSE` para obter mais detalhes.