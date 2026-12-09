# ADR-002: Persistência de Dados

| Campo | Valor |
|---|---|
| **Status** | ✅ Aprovado |
| **Data** | 2026-12-08 |
| **Decisores** | Arquiteto de Software · PM |
| **Relacionados** | ADR-005, ADR-006 |

## Contexto

O Warden Desk precisa persistir dados relacionais e de sessão localmente para um único usuário: Campanha, Presets de Cena, Tripulantes, Criaturas (Bestiário), Notas de Sessão (autosave ≤ 2 s) e Estado da Sessão (recuperação após F5 em < 3 s — NF6). O banco precisa ser confiável contra corrupção em fechamentos abruptos, fácil de fazer backup (1 arquivo) e de baixa manutenção.

## Opções Consideradas

1. **SQLite + SQLModel (baseado em SQLAlchemy 2 + Pydantic v2)**
   - Um único arquivo local (`data/warden_desk.db`) com modo WAL (*Write-Ahead Logging*) ativado.
   - SQLModel unifica definição de tabela e validação Pydantic, reduzindo boilerplate no FastAPI.
   - Backup trivial: copiar um único arquivo `.db`.
2. **Arquivos JSON em disco (`data/*.json`)**
   - Zero dependências extras, legível por humanos.
   - Risco de corrupção em escritas frequentes (autosave de notas + estado de sessão), falta de integridade referencial entre campanha/presets/tripulantes e buscas mais verbosas no Bestiário.
3. **SQLite + SQLAlchemy puro + Alembic completo desde a M0**
   - Máximo controle de migrações, mas Alembic adiciona atrito desnecessário enquanto o schema do MVP ainda está amadurecendo entre M1 e M3.

## Decisão

Adotar **SQLite (modo WAL) + SQLModel** (Opção 1), com **versionamento leve de schema** no MVP e migração para **Alembic** apenas quando o modelo estabilizar (pós-M3 / Fase 2).

- **Arquivo único:** `data/warden_desk.db` (caminho configurável via `WARDEN_DB_PATH`).
- **Configuração SQLite:** habilitar `PRAGMA journal_mode=WAL;`, `PRAGMA foreign_keys=ON;` e `PRAGMA synchronous=NORMAL;` na inicialização da engine, garantindo escritas rápidas (autosave sem travar) e resistência a quedas.
- **Migrações no MVP:** usar `SQLModel.metadata.create_all(engine)` combinado com uma tabela `schema_meta (version INTEGER)` e scripts SQL idempotentes de upgrade incremental se houver alteração destrutiva após a M2.
- **Backup simples:** disponibilizar um utilitário/endpoint ou cópia direta de `data/warden_desk.db` (usando `sqlite3.Connection.backup` para cópia segura a quente mesmo em modo WAL).
- **Separação de responsabilidades:** o catálogo de mídia (`library.yaml`) permanece como fonte declarativa (ADR-005), enquanto o SQLite armazena todo o estado mutável da campanha, presets, apoio do Warden e estado da sessão.

## Consequências

- **Positivas:** Integridade referencial nativa; queries de filtro/busca instantâneas no Bestiário e Notas; autosave seguro e atômico; backup em 1 arquivo; integração nativa com FastAPI.
- **Negativas / Trade-offs:** Alterações de colunas em tabelas existentes durante a M1–M3 exigem cuidado (script incremental ou recriação em ambiente de desenvolvimento) até a adoção formal do Alembic.
