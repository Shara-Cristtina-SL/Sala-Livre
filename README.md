# Sala Livre

API REST para gerenciamento de salas de reunião e reservas, desenvolvida como desafio técnico para uma vaga de Desenvolvedora Web na Greenwave.

O serviço permite consultar salas e disponibilidade, reservar horários, acompanhar reservas e administrar salas e reservas.

## Objetivo

O Sala Livre organiza a ocupação de salas de reunião. A API valida horários e permissões, limita reservas por usuário e protege a agenda contra sobreposição de reservas ativas, inclusive quando duas requisições concorrentes tentam reservar o mesmo intervalo.

## Tecnologias

- Python 3.11 e FastAPI
- SQLAlchemy 2.x e PostgreSQL 17
- Alembic para migrations
- Pydantic v2 e pydantic-settings
- PyJWT para tokens JWT
- pwdlib com o esquema recomendado Argon2id para hashes de senha
- Pytest para testes; HTTPX para testes de rotas
- Docker Compose para execução da API e do banco

As dependências Python estão listadas em `requirements.txt`. O repositório não possui arquivo de lock de dependências.

## Funcionalidades

- Cadastro de usuários e autenticação com token bearer JWT.
- Consulta do perfil autenticado.
- Criação, edição, ativação e desativação de salas por administradores.
- Consulta paginada de salas; usuários comuns veem somente salas ativas e administradores podem ver todas.
- Criação de reservas, consulta das próprias reservas e consulta administrativa com filtros e paginação.
- Cancelamento de reservas pelo proprietário ou por administrador, sujeito à antecedência mínima.
- Consulta dos intervalos disponíveis de uma sala em uma data.

## Regras de negócio de reservas

1. Reservas ativas de uma mesma sala não podem se sobrepor. Reservas canceladas não ocupam o horário.
2. O início da reserva não pode estar no passado.
3. A duração deve ser de, no mínimo, 30 minutos e, no máximo, 4 horas.
4. O horário deve ficar entre 07:00 e 20:00, no fuso `America/Sao_Paulo`, e início e término devem pertencer ao mesmo dia nesse fuso. Os horários de abertura e fechamento são aceitos.
5. Cada usuário pode ter no máximo três reservas futuras ativas.
6. O proprietário ou um administrador pode cancelar uma reserva ativa com pelo menos uma hora de antecedência. O cancelamento altera o status para `cancelled`; o registro não é apagado.
7. Salas inativas não aceitam novas reservas.

## Arquitetura e pastas

O código separa responsabilidades em módulos:

| Diretório | Responsabilidade |
|---|---|
| `app/api/routes/` | Rotas HTTP e conversão de erros de domínio em respostas HTTP. |
| `app/api/dependencies.py` | Leitura e validação do bearer token e autorização administrativa. |
| `app/schemas/` | Validação de entrada e definição dos dados serializados nas respostas. |
| `app/services/` | Regras de negócio e coordenação das operações. |
| `app/repositories/` | Consultas e operações SQLAlchemy utilizadas pelos serviços. |
| `app/models/` | Modelos ORM correspondentes às entidades persistidas. |
| `app/core/` | Configurações e funções de segurança. |
| `app/database/` | Base declarativa, engine, sessões e dependência de banco. |
| `alembic/versions/` | Histórico versionado do esquema do banco. |
| `app/api/tests/` | Testes de rotas. |
| `tests/unit/` | Testes unitários de schemas, dependências, repositórios e serviços. |
| `tests/integration/` | Testes com PostgreSQL real para conexão, salas e reservas. |

As rotas delegam regras aos serviços, que utilizam repositórios para acessar o banco. Schemas definem os formatos e validam dados na fronteira da API. A autorização é aplicada nas dependências e também verificada no serviço de consulta administrativa de reservas.

Essa separação permite manter as responsabilidades organizadas sem introduzir camadas ou abstrações desnecessárias.

## Modelagem e persistência

O banco contém três entidades principais:

| Tabela | Campos principais | Relações e restrições |
|---|---|---|
| `users` | `id`, `name`, `email`, `password_hash`, `role`, `is_active` | E-mail único. |
| `rooms` | `id`, `name`, `location`, `capacity`, `is_active` | Capacidade maior que zero. |
| `reservations` | `id`, `user_id`, `room_id`, `start_time`, `end_time`, `status` | Chaves estrangeiras para usuário e sala; constraint de exclusão para reservas ativas sobrepostas. |

As datas das reservas são armazenadas em colunas com informação de fuso horário. As alterações de esquema são aplicadas por Alembic, não por criação automática de tabelas na inicialização da aplicação.

## Prevenção de conflitos e concorrência

O serviço faz uma consulta prévia para detectar uma reserva ativa que já ocupe o intervalo solicitado. Essa verificação melhora a resposta em condições normais, mas não garante exclusividade: duas transações simultâneas podem consultar antes de qualquer uma gravar e ambas concluir que o horário está livre.

A garantia final é uma exclusion constraint no PostgreSQL, criada pela migration inicial, chamada `no_overlapping_active_reservations`.

Ela utiliza GiST para exigir que, entre linhas com `status = 'active'`, não exista outra reserva com o mesmo `room_id` e intervalo temporal sobreposto.

O operador `&&` de ranges detecta a interseção. A extensão `btree_gist` fornece suporte GiST ao operador de igualdade para a coluna inteira `room_id`, combinando essa igualdade com a verificação do intervalo.

O range é construído como `tstzrange(start_time, end_time, '[)')`: inclui o início e exclui o fim. Assim, uma reserva das 09:00 às 10:00 e outra das 10:00 às 11:00 são consecutivas, sem compartilhar um instante ocupado, e podem coexistir.

Se a constraint rejeitar uma gravação, o serviço desfaz a transação e inspeciona `exc.orig.diag.constraint_name`. Somente quando o nome corresponde a `no_overlapping_active_reservations` a violação é convertida em `ReservationConflictError` e em HTTP 409.

Outras violações de integridade são propagadas, em vez de serem reportadas incorretamente como conflito de horário.

Essa abordagem mantém a verificação de negócio na aplicação e a garantia de integridade no banco, que é compartilhado por todas as requisições concorrentes.

## Autenticação e autorização

O cadastro cria usuários com papel `user`; não há endpoint de cadastro administrativo.

A autenticação retorna `access_token` e `token_type: "bearer"`. O token é assinado com o algoritmo configurado (padrão `HS256`) e expira após 30 minutos por padrão.

As senhas são armazenadas como hash Argon2id, nunca como texto puro.

Envie o token nas rotas protegidas usando:

`Authorization: Bearer <token>`

Token ausente, inválido, expirado ou associado a usuário inexistente/inativo retorna 401. Rotas exclusivas de administrador retornam 403 para usuários comuns.

A criação e gestão de salas e a listagem administrativa de reservas requerem perfil `admin`.

O cadastro inicial não promove automaticamente uma conta a administrador. Por isso, a primeira conta administrativa deve ser provisionada por um processo administrativo externo à API. O projeto disponibiliza o script `scripts/create_admin.py` para essa finalidade.

Com os serviços iniciados, execute na raiz do projeto:

```powershell
docker compose exec api python -m scripts.create_admin
```

O script solicita nome, e-mail e senha, com a digitação da senha oculta. Ele valida os dados informados, verifica se o e-mail já está cadastrado e armazena a senha utilizando Argon2id. Por segurança, a operação é interrompida caso a conexão não esteja direcionada ao banco `sala_livre_db`.

A API não implementa revogação ou renovação de JWT. Um token emitido continua criptograficamente válido até sua expiração, mas isso não significa que o usuário continuará autorizado: a dependência `get_current_user` consulta o banco em cada autenticação e impede o acesso de usuários desativados ou inexistentes, mesmo quando possuem um token ainda não expirado.

## Endpoints

Todas as rotas funcionais usam o prefixo `/api/v1`.

Os parâmetros de paginação aceitam `skip` a partir de 0 e `limit` de 1 a 100, com padrão 50, salvo indicação diferente.

Dados inválidos normalmente recebem HTTP 422 pela validação do FastAPI/Pydantic.

| Método | Caminho | Acesso | Finalidade e parâmetros |
|---|---|---|---|
| `GET` | `/` | Público | Retorna mensagem de funcionamento da API. |
| `GET` | `/health` | Público | Retorna `{"status":"healthy"}`. Verifica o estado básico da aplicação, sem testar a conectividade com o banco de dados. |
| `POST` | `/api/v1/auth/register` | Público | Cadastra usuário. Entrada: `name`, `email`, `password` (8–128 caracteres). Retorna 201; e-mail duplicado retorna 409. |
| `POST` | `/api/v1/auth/login` | Público | Autentica com `email` e `password`; retorna token bearer. Credenciais inválidas retornam 401. |
| `GET` | `/api/v1/users/me` | Autenticado | Retorna os dados do usuário do token. |
| `POST` | `/api/v1/rooms` | Admin | Cria sala com `name`, `location` e `capacity`. Retorna 201. |
| `GET` | `/api/v1/rooms` | Autenticado | Lista salas com `skip` e `limit`. Usuário vê somente salas ativas; admin vê ativas e inativas. |
| `PUT` | `/api/v1/rooms/{room_id}` | Admin | Atualiza `name`, `location` e `capacity`. Retorna 404 se não existir. |
| `PATCH` | `/api/v1/rooms/{room_id}/status` | Admin | Define `is_active` (booleano estrito) para ativar ou desativar. Retorna 404 se não existir. |
| `POST` | `/api/v1/reservations` | Autenticado | Cria reserva com `room_id`, `start_time` e `end_time` em ISO 8601 com fuso. Retorna 201; conflito, sala inativa e limite atingido retornam 409; sala inexistente, 404; regra de horário, 422. |
| `GET` | `/api/v1/reservations/me` | Autenticado | Lista reservas do próprio usuário, com `skip` e `limit`. |
| `GET` | `/api/v1/reservations` | Admin | Lista reservas com filtros opcionais `room_id`, `user_id`, `start_date`, `end_date`, além de `skip` e `limit`. O intervalo filtra reservas que cruzam a janela: término posterior a `start_date` e início anterior a `end_date`. |
| `GET` | `/api/v1/reservations/availability` | Autenticado | Requer `room_id` e `date` (formato `AAAA-MM-DD`). Retorna intervalos disponíveis entre 07:00 e 20:00 no horário de São Paulo. Salas inativas também podem ser consultadas, mas não aceitam novas reservas. Sala inexistente retorna 404. |
| `PATCH` | `/api/v1/reservations/{reservation_id}/cancel` | Proprietário ou admin autenticado | Cancela reserva ativa com antecedência mínima de uma hora. Retorna 404 se não existir, 403 sem permissão e 409 se não puder cancelar. |

As rotas retornam HTTP 200 para leituras e alterações e HTTP 201 para criações, conforme indicado na tabela. Os erros de validação de entrada retornam 422.

O contrato completo também pode ser consultado na documentação OpenAPI gerada pelo FastAPI em `/docs`, quando a aplicação estiver em execução.

## Exemplos de uso

### Cadastro

```http
POST /api/v1/auth/register
Content-Type: application/json

{
  "name": "Ana Silva",
  "email": "ana@example.com",
  "password": "senha-segura-123"
}
```

Resposta 201 (o objeto de usuário não inclui a senha nem seu hash):

```json
{
  "id": 1,
  "name": "Ana Silva",
  "email": "ana@example.com",
  "role": "user",
  "is_active": true
}
```

### Login

```http
POST /api/v1/auth/login
Content-Type: application/json

{
  "email": "ana@example.com",
  "password": "senha-segura-123"
}
```

Resposta 200:

```json
{
  "access_token": "<token-jwt>",
  "token_type": "bearer"
}
```

### Criação de reserva

```http
POST /api/v1/reservations
Authorization: Bearer <token-jwt>
Content-Type: application/json

{
  "room_id": 1,
  "start_time": "2026-12-11T09:00:00-03:00",
  "end_time": "2026-12-11T10:00:00-03:00"
}
```

Resposta 201 (IDs e horários dependem dos registros e da requisição):

```json
{
  "id": 1,
  "user_id": 1,
  "room_id": 1,
  "start_time": "2026-12-11T12:00:00Z",
  "end_time": "2026-12-11T13:00:00Z",
  "status": "active"
}
```

## Pré-requisitos

- Docker e Docker Compose; ou Python 3.11 e PostgreSQL 17 acessível.
- Para rodar os testes de integração, um banco PostgreSQL separado chamado `sala_livre_test_db`, com as migrations aplicadas.
- A extensão PostgreSQL `btree_gist` deve estar disponível para aplicar a migration inicial. O papel utilizado para migrations precisa ter permissão para criar extensões quando ela ainda não estiver instalada no banco.

## Variáveis de ambiente

Copie `.env.example` para `.env` e substitua os valores de exemplo por valores locais.

O arquivo `.env` está no `.gitignore`; não versione credenciais reais.

| Variável | Uso |
|---|---|
| `POSTGRES_USER` | Usuário criado pela imagem PostgreSQL no Compose. |
| `POSTGRES_PASSWORD` | Senha desse usuário no Compose. |
| `POSTGRES_DB` | Banco inicial criado pela imagem; o exemplo usa `sala_livre_db`. |
| `DATABASE_URL` | URL SQLAlchemy/psycopg usada pela API e pelo Alembic. No Compose, o host é `db`; para execução local fora do Compose, use o host e a porta publicados, por exemplo `localhost:5433`. |
| `APP_ENV` | Ambiente de execução: `development`, `test` ou `production`. Padrão: `production`. O seed exige `development`. |
| `SECRET_KEY` | Chave de assinatura dos JWTs; defina uma chave aleatória e privada. |
| `ALGORITHM` | Algoritmo JWT; padrão `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Validade do token em minutos; padrão `30`. |

`app/core/config.py` carrega configurações do ambiente e de `.env`.

O Compose publica o PostgreSQL na porta `5433` do host e a API na porta `8000`.

A URL do `.env.example` utiliza o hostname `db`, próprio da rede do Compose. Para executar a aplicação ou os testes diretamente no Windows, ajuste `DATABASE_URL` para o endpoint PostgreSQL acessível localmente.

## Executar com Docker Compose

Na raiz do repositório, crie o arquivo `.env`:

```powershell
Copy-Item .env.example .env
```

Edite o `.env` e configure uma `SECRET_KEY` e credenciais locais.

Em seguida, inicie os serviços:

```powershell
docker compose up --build -d
```

O Compose aguarda o healthcheck do PostgreSQL antes de iniciar a API. As migrations não são executadas automaticamente.

A API inicia em:

- API: `http://localhost:8000`
- OpenAPI/Swagger: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

O arquivo `.env.example` configura `DATABASE_URL` com o host `db`, que é o nome do serviço PostgreSQL na rede do Compose. Essa URL funciona dentro do container da API.

Para executar a aplicação ou os testes diretamente no Windows, utilize `localhost:5433` no lugar de `db`.

Para acompanhar os logs ou encerrar os serviços:

```powershell
docker compose logs -f api
docker compose down
```

O volume nomeado `postgres_data` mantém os dados do banco entre reinicializações. O Compose também monta a pasta do projeto em `/app` e inicia Uvicorn com `--reload`, configuração voltada ao desenvolvimento.

## Migrations

Com os serviços em execução, aplique as migrations no banco configurado em `DATABASE_URL`:

```powershell
docker compose exec api alembic upgrade head
```

Para conferir a revisão aplicada:

```powershell
docker compose exec api alembic current
```

Também é possível executar `alembic upgrade head` e `alembic current` no ambiente Python local, desde que `DATABASE_URL` aponte para o banco correto.

A revisão mais recente presente no repositório é `1f8a85bcc81a` (`add room capacity constraint`). A revisão inicial cria as tabelas e a exclusion constraint, além de habilitar `btree_gist`.

## Testes

A suíte está distribuída entre:

- `app/api/tests/`: testes de rotas.
- `tests/unit/`: testes unitários.
- `tests/integration/`: testes de integração com PostgreSQL real.

Os testes de integração utilizam exclusivamente o banco `sala_livre_test_db`.

O `conftest.py` verifica se o nome do banco configurado é exatamente `sala_livre_test_db` antes de permitir a conexão. Isso impede que a execução dos testes utilize acidentalmente o banco de desenvolvimento.

A fixture de banco abre uma transação externa e utiliza savepoints, realizando rollback ao final de cada teste.

### Executar os testes com Docker Compose

O Compose cria inicialmente apenas o banco `sala_livre_db`. Portanto, o banco de testes precisa ser criado uma única vez no mesmo servidor PostgreSQL.

Com os serviços em execução, crie o banco de testes:

```powershell
docker compose exec db sh -c 'createdb -U "$POSTGRES_USER" sala_livre_test_db'
```

Esse comando deve ser executado somente na primeira configuração. Se o banco já existir, não é necessário criá-lo novamente.

Para aplicar as migrations no banco de testes e executar toda a suíte, utilize:

```powershell
docker compose exec api sh -c 'export DATABASE_URL="${DATABASE_URL%/*}/sala_livre_test_db"; alembic upgrade head && python -m pytest -v'
```

**Importante:** a variável `DATABASE_URL` é alterada somente dentro do processo iniciado por esse comando. A mesma URL é utilizada pelo Alembic e pelo Pytest, garantindo que ambos acessem `sala_livre_test_db`, sem alterar a configuração do banco de desenvolvimento no `.env`.

O operador `&&` garante que os testes só sejam executados se as migrations forem aplicadas com sucesso.

Para executar novamente toda a suíte pelo Docker, basta repetir o último comando.

### Executar os testes diretamente no Windows

Também é possível executar os testes utilizando o ambiente virtual Python local.

Primeiro, inicie o banco PostgreSQL:

```powershell
docker compose up -d db
```

Ative o ambiente virtual:

```powershell
.\.venv\Scripts\Activate.ps1
```

Configure `DATABASE_URL` no terminal para apontar ao banco de testes pela porta publicada:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://<usuario>:<senha>@localhost:5433/sala_livre_test_db"
```

Substitua `<usuario>` e `<senha>` pelos valores locais configurados no `.env`.

Confira se a URL aponta para o banco correto:

```powershell
python -c "import os; from sqlalchemy.engine import make_url; u = make_url(os.environ['DATABASE_URL']); print(f'Banco: {u.database} | Host: {u.host} | Porta: {u.port}')"
```

O banco exibido deve ser `sala_livre_test_db`.

Na primeira configuração ou após uma migration nova, aplique as migrations:

```powershell
python -m alembic upgrade head
```

Depois, execute a suíte completa:

```powershell
python -m pytest
```

A variável definida com `$env:DATABASE_URL` permanece ativa somente na sessão atual do PowerShell. Em um novo terminal, é necessário configurá-la novamente.

### Resultado da suíte de testes

Na última execução completa:

```text
267 passed in 20.42s
```

Todos os 266 testes passaram, sem falhas e sem warnings.

O aviso de depreciação relacionado à constante `HTTP_422_UNPROCESSABLE_ENTITY` foi corrigido pela utilização da constante equivalente `HTTP_422_UNPROCESSABLE_CONTENT`, mantendo o status HTTP 422.

A correção foi validada pela execução completa da suíte.

## Decisões arquiteturais

- Separar rotas, schemas, serviços, repositórios e modelos mantém validação HTTP, regras de negócio e persistência em módulos com responsabilidades distintas, sem introduzir camadas ou padrões além dos necessários.
- PostgreSQL aplica a exclusividade de intervalos no próprio banco, que é o ponto compartilhado por todas as requisições concorrentes.
- Cancelamentos preservam o histórico e liberam o horário ao mudar o status, em vez de excluir a linha.
- `America/Sao_Paulo` é usado explicitamente nas regras de expediente; os instantes enviados precisam conter fuso horário e são normalizados para UTC ao gravar.
- As migrations versionam a estrutura e a constraint especial, permitindo reproduzir o esquema em outro banco PostgreSQL.
- A proteção do banco de testes no `conftest.py` evita que testes de integração sejam executados acidentalmente no banco de desenvolvimento.

## Trade-offs e limitações conhecidas

- Não há endpoint para criar ou promover administradores. O primeiro administrador é provisionado por meio do script administrativo `scripts/create_admin.py`, executado fora da API.
- A autenticação utiliza JWT bearer e não há endpoint de renovação ou revogação de tokens. Embora o token emitido permaneça válido até expirar, a dependência de autenticação consulta o banco e bloqueia o acesso de usuários desativados.
- O limite de três reservas futuras é verificado na aplicação por contagem e não possui constraint transacional no banco. Requisições concorrentes do mesmo usuário podem exigir proteção adicional para garantir esse limite estritamente.
- A listagem paginada não retorna total de registros ou metadados de paginação, apenas uma lista.
- O repositório não fixa versões de dependências em arquivo de lock.
- O Compose utiliza `--reload`, adequado ao desenvolvimento, e não configura um processo de produção separado.
- A migration inicial executa `CREATE EXTENSION IF NOT EXISTS btree_gist`; a aplicação requer privilégios de banco apropriados ou instalação prévia da extensão.

## Dados demonstrativos (Seed)

O projeto possui um script opcional para criar usuários, salas e reservas demonstrativas no banco de desenvolvimento.

O seed não é executado automaticamente na inicialização da API ou do Docker Compose. Sua execução é manual e deve ocorrer após a aplicação das migrations.

### Executar o seed

Com os serviços iniciados e as migrations aplicadas, execute na raiz do projeto:

```powershell
docker compose exec api python -m scripts.seed
```

Antes de acessar o banco, o script verifica se `APP_ENV` está configurado como `development`. Em seguida, verifica se o banco conectado é exatamente `sala_livre_db`. Se qualquer uma dessas condições não for atendida, a execução é interrompida.

Se houver usuários demonstrativos que ainda não existem, será solicitada uma senha e sua confirmação. A senha é digitada de forma oculta e armazenada somente como hash Argon2id.

São utilizados os seguintes dados demonstrativos:

**Usuários:**
- Ana Demo — `ana.demo@example.com`
- Bruno Demo — `bruno.demo@example.com`
- Carla Demo — `carla.demo@example.com`

**Salas:**
- Sala Demo - Pequenas Reuniões — capacidade 4.
- Sala Demo - Reuniões Médias — capacidade 8.
- Sala Demo - Treinamentos — capacidade 15.

O script cria uma reserva de uma hora para cada usuário, em salas distintas, no próximo dia local, considerando o fuso `America/Sao_Paulo`.

### Segurança e idempotência

- Usuários, salas e reservas já existentes são preservados.
- O script não altera contas existentes nem modifica o administrador.
- Usuários demonstrativos são criados com perfil `user`.
- Salas inativas não recebem novas reservas.
- São verificadas duplicidades, conflitos de horário e o limite de reservas futuras por usuário.
- As alterações são realizadas em uma única transação, com rollback em caso de erro.
- Execuções repetidas no mesmo dia não criam duplicatas.

**Atenção:** a data das reservas é calculada dinamicamente. Uma nova execução em outro dia poderá criar reservas para o novo próximo dia, caso não existam registros correspondentes.

O seed é destinado exclusivamente ao ambiente de desenvolvimento. Não execute em produção.

## Fora do escopo e melhorias possíveis

Não foram implementados:

- Endpoints de redefinição de senha.
- Gerenciamento de usuários.
- Exclusão de salas.
- Edição de reservas.
- Atualização de perfil.
- Criação de administradores pela API.
- Exportação de dados.
- Notificações.
- Interface frontend.

Também não há configuração de CI, deploy, rate limiting ou cache confirmada no repositório.

Com mais tempo, melhorias possíveis incluem:

- Renovação e revogação de tokens.
- Respostas de paginação com total de registros.
- Proteção transacional do limite de reservas por usuário.
- Lock de dependências.
- Configuração específica de execução em produção.
- Pipeline de integração contínua para lint e testes.

## Uso de inteligência artificial

Assistentes de inteligência artificial foram utilizados como apoio ao desenvolvimento, à compreensão de decisões técnicas, à implementação, à revisão e à elaboração de testes.

A assistência foi complementar. As decisões técnicas foram avaliadas durante o desenvolvimento, e o código e as regras de negócio foram revisados e testados.

A utilização de IA não substitui a compreensão das implementações: as decisões arquiteturais, regras de negócio, consultas, tratamento de erros e testes devem ser explicáveis e justificáveis durante a apresentação técnica do projeto.