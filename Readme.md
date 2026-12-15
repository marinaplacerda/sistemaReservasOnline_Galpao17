# Sistema de Reservas Online — Galpão 17

Este é o sistema de reservas online do Galpão 17, criado durante o meu estágio de TI.

Funciona assim: o cliente escolhe a data, escolhe o local de preferência e envia o 
pedido. Se tiver lugar e o pedido for feito dentro do horário, a reserva é confirmada 
na hora. Grupos grandes ou pedidos com atendimento PCD vão para a nossa equipe, que 
entra em contato com o cliente. 

A equipe acompanha e organiza todas as reservas por um painel.

## Status
| Fase | Situação |
|---|---|
| 01 — Levantamento de requisitos              | ✅ Concluída |
| 02 — Design (UX/UI) e modelagem de dados     | ✅ Concluída |
| 03 — Setup do ambiente e arquitetura         | ✅ Concluída |
| 04 — Backend (regras de negócio + API HTTP)  | ✅ Concluída |
| 05 — Frontend                                | ⏳ Próxima   |
| 06 — Integração, notificações e autenticação | 🔜 Pendente  |
| 07 — Testes e homologação                    | 🔜 Pendente  |
| 08 — Ajustes finais e documentação           | 🔜 Pendente  | 
| 09 — Deploy e lançamento                     | 🔜 Pendente  |

## Tecnologias

- **Python**
- **FastAPI** + **Uvicorn**: API HTTP
- Dados **em memória** por enquanto, sem banco de dados. 

## Estrutura

```
├── api.py              rotas HTTP (FastAPI); só repassa as chamadas para os serviços
├── servicos.py         lógica de reservas (SistemaReservas)
├── regras.py           validações, horário limite, permissões por perfil
├── modelos.py          entidades: Reserva, Cliente, Espaco, Mapa, DataEvento…
├── repositorio.py      armazenamento em memória (Armazem)
├── notificacoes.py     e-mails de confirmação/alteração/cancelamento (simulados)
├── dadosIniciais.py    áreas do salão, 5 disposições e equipe
├── erros.py            erros do sistema e seus códigos HTTP
├── requirements.txt
└── tests/
    ├── teste_api.py
    └── teste_disposicoes.py
```

## Como rodar

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac: source .venv/bin/activate)
python -m pip install -r requirements.txt
python -m uvicorn api:app --reload
```

Depois abra **http://127.0.0.1:8000/docs** para ver e testar todas as rotas.

> No Windows, se aparecer o erro *"Uma política de Controle de Aplicativo bloqueou este arquivo"*, coloque `python -m` antes do comando (`python -m pip`, `python -m uvicorn`).

### Testes

```bash
python -m unittest discover tests
```

## Principais regras de negócio

- **Horário limite** para reservar para o próprio dia: terça a quinta até 15h, sexta e sábado até 12h (horário de Brasília).
- A reserva é **confirmada automaticamente** quando o local escolhido tem lugar para o grupo.
- Vão para a **fila de atendimento**, sem confirmação automática:
  - grupo maior que a capacidade do local;
  - pedido com atendimento **PCD**.
- **Grande evento**: não aceita reserva online de lugares, só pedido PCD.
- **Disposições do salão**: há 5 disposições fixas, e uma delas é a principal, usada quando a data é programada sem escolher outra. Uma data também pode usar um **mapa especial**.
- **Perfis do painel**:
  - **Técnico/Gerência**: confirma, altera e cancela reservas e configura datas, mapas e espaços.
  - **Administração**: só visualiza.

## Rotas da API

**Públicas** (site de reservas)

| Método | Rota | Para quê |
|---|---|---|
| GET | `/calendario?ano=&mes=` | Dias do mês e situação de cada um |
| GET | `/datas/{dia}/locais` | Áreas da data com capacidade e vagas |
| POST | `/reservas` | Envia o pedido de reserva |
| GET | `/disposicoes` | Lista as disposições do salão |

`POST /reservas` responde **201** (confirmada ou encaminhada), **422** (campos inválidos, com a mensagem de cada campo em `erros`) ou **409** (data indisponível, fora do prazo, local lotado ou grande evento).

**Painel** (`/painel/...`): consultas (reservas do dia, fila, resumo, histórico, notificações), ações do atendimento (confirmar, não atender, alterar, cancelar) e configuração (datas, disposições, mapas especiais, capacidades, espaços). A lista completa está em `/docs`.

> **Identificação provisória:** enquanto a autenticação (Fase 06) não existe, o painel identifica o usuário pelo cabeçalho `X-Usuario-Id` (1 = Marina, Técnico; 2 = Rebeca, Administração). Erros voltam como `{"erro": "mensagem"}`.

## Pendências

- Nomes e capacidades reais das disposições 2 a 5 (hoje são cópias da 1).
- Contato do atendimento exibido nos e-mails (`notificacoes.py`).
- Banco de dados, envio real de e-mails e autenticação (Fase 06).
