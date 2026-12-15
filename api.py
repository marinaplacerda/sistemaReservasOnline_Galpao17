# Rodar na pasta do projeto:
#   pip install -r requirements.txt
#   uvicorn api:app --reload
# Testar no navegador: http://127.0.0.1:8000/docs

from __future__ import annotations;

from dataclasses import asdict;
from datetime import date;
from typing import Optional;

from fastapi import FastAPI, Header, Query;
from fastapi.encoders import jsonable_encoder;
from fastapi.middleware.cors import CORSMiddleware;
from fastapi.responses import JSONResponse;
from pydantic import BaseModel, Field;

import regras;
from dadosIniciais import novoSistema;
from erros import ErrosSistema;
from modelos import Reserva, SolicitacaoReserva, StatusReserva, TipoResultado, UsuarioAdmin;
from servicos import OcupacaoArea;

sistema = novoSistema();  # tudo em memória: reiniciar o servidor apaga os dados

app = FastAPI(
    title = "Galpão 17 — Sistema de Reservas Online",
    description = "Rotas públicas (reserva online) e rotas do painel (/painel, exigem o cabeçalho X-Usuario-Id).",
    version = "0.1.0",
);

# Libera o frontend rodando em outra porta durante o desenvolvimento
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex = r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods = ["*"],
    allow_headers = ["*"],
);


@app.exception_handler(ErrosSistema)
def tratarErroSistema(request, erro: ErrosSistema) -> JSONResponse:
    # ErroDeNegocio → 409, PermissaoNegada → 403, NaoEncontrado → 404 (definidos em erros.py)
    return JSONResponse(status_code = erro.codigo_http, content = {"erro": erro.mensagem});


# Corpos das requisições
class SolicitacaoEntrada(BaseModel):
    nome: str;
    telefone: str;
    email: str;
    data: date;
    quantidadePessoas: int;
    tipoSolicitacao: str;
    espacoId: Optional[int] = None;
    dataAniversario: Optional[str] = Field(None, description = "dd/mm");
    comoChegou: str = "";
    observacoes: str = "";
    precisaPCD: bool = False;

class ConfirmarEntrada(BaseModel):
    espacoId: Optional[int] = None;
    quantidadePessoas: Optional[int] = None;
    usarMesasExtras: bool = False;

class NaoAtenderEntrada(BaseModel):
    motivo: str = "";

class AlterarEntrada(BaseModel):
    novaData: Optional[date] = None;
    espacoId: Optional[int] = None;
    quantidadePessoas: Optional[int] = None;

class ProgramarDataEntrada(BaseModel):
    data: date;
    atracao: str = "";
    grandeEvento: bool = False;
    mapaId: Optional[int] = Field(None, description = "Sem mapaId, usa a disposição principal");

class GrandeEventoEntrada(BaseModel):
    grandeEvento: bool = True;
    mapaId: Optional[int] = None;

class MapaDaDataEntrada(BaseModel):
    mapaId: int;

class MapaEntrada(BaseModel):
    nome: str;
    capacidades: dict[int, int] = Field(description = "{espacoId: capacidade}; área fora da lista fica fechada");
    descricao: str = "";
    principal: bool = False;

class CapacidadeEntrada(BaseModel):
    capacidade: int = Field(description = "0 = área fechada nesse mapa");

class EspacoEntrada(BaseModel):
    capacidade: Optional[int] = None;
    ativo: Optional[bool] = None;


#Apoio
def usuarioDoCabecalho(usuarioId: Optional[int]) -> Optional[UsuarioAdmin]:
    # Provisório até a Fase 06 (autenticação): o painel diz quem é pelo cabeçalho X-Usuario-Id.
    if usuarioId is None:
        return None;
    return sistema.armazem.usuarios.get(usuarioId);

def ocupacaoJson(o: OcupacaoArea) -> dict:
    return {**asdict(o), "vagas": o.vagas};

def reservaPublica(r: Reserva) -> dict:
    return {
        "codigo": r.codigo,
        "status": r.status.value,
        "data": sistema.armazem.datas[r.dataEventoId].data,
        "local": sistema._nomeEspaco(r.espacoId),
        "quantidadePessoas": r.quantidadePessoas,
    };

def respostaSolicitacao(entrada: SolicitacaoEntrada, usuario: Optional[UsuarioAdmin]) -> JSONResponse:
    resultado = sistema.solicitarReserva(SolicitacaoReserva(**entrada.model_dump()), usuario = usuario);
    corpo = jsonable_encoder(resultado);
    corpo["reserva"] = jsonable_encoder(reservaPublica(resultado.reserva)) if resultado.reserva else None;
    if resultado.gerouRegistro:
        codigo = 201;  # confirmada ou encaminhada ao atendimento
    elif resultado.tipo is TipoResultado.dadosInvalidos:
        codigo = 422;
    else:
        codigo = 409;  # data indisponível, fora do prazo, local lotado ou grande evento
    return JSONResponse(status_code = codigo, content = corpo);


#Rotas públicas (reserva online)
@app.get("/calendario", tags = ["Público"])
def verCalendario(ano: int, mes: int = Query(ge = 1, le = 12)):
    return sistema.calendario(ano, mes);

@app.get("/datas/{dia}/locais", tags = ["Público"])
def verLocais(dia: date):
    return [ocupacaoJson(o) for o in sistema.locaisDaData(dia)];

@app.post("/reservas", tags = ["Público"])
def solicitarReserva(entrada: SolicitacaoEntrada):
    return respostaSolicitacao(entrada, usuario = None);

@app.get("/disposicoes", tags = ["Público"])
def verDisposicoes():
    return sistema.disposicoes();


#Painel: visualização (Técnico/Gerência e Administração)
@app.get("/painel/usuarios", tags = ["Painel"])
def verUsuarios():
    # Ajuda a escolher o X-Usuario-Id enquanto não há login (remover na Fase 06)
    return [{"id": u.id, "nome": u.nome, "perfil": u.perfil.value} for u in sistema.armazem.usuarios.values()];

@app.get("/painel/reservas", tags = ["Painel"])
def verReservasDoDia(dia: date, status: Optional[StatusReserva] = None, busca: str = "",
                     xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.reservasDoDia(usuarioDoCabecalho(xUsuarioId), dia, status = status, busca = busca);

@app.get("/painel/fila", tags = ["Painel"])
def verFilaAtendimento(xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.filaAtendimento(usuarioDoCabecalho(xUsuarioId));

@app.get("/painel/resumo", tags = ["Painel"])
def verResumoDoDia(dia: date, xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    resumo = sistema.resumoDoDia(usuarioDoCabecalho(xUsuarioId), dia);
    resumo["areas"] = [ocupacaoJson(o) for o in resumo["areas"]];
    return resumo;

@app.get("/painel/reservas/{reservaId}/historico", tags = ["Painel"])
def verHistorico(reservaId: int, xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.historico(usuarioDoCabecalho(xUsuarioId), reservaId);

@app.get("/painel/notificacoes", tags = ["Painel"])
def verNotificacoes(xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    regras.exigirAcessoPainel(usuarioDoCabecalho(xUsuarioId));
    return list(reversed(sistema.armazem.notificacoes));


#Painel: ações do atendimento (só Técnico/Gerência)
@app.post("/painel/reservas", tags = ["Atendimento"])
def registrarPeloAtendimento(entrada: SolicitacaoEntrada,
                             xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    usuario = usuarioDoCabecalho(xUsuarioId);
    regras.exigirGestao(usuario);
    return respostaSolicitacao(entrada, usuario = usuario);

@app.post("/painel/reservas/{reservaId}/confirmar", tags = ["Atendimento"])
def confirmarPedido(reservaId: int, entrada: ConfirmarEntrada,
                    xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.confirmarPedido(usuarioDoCabecalho(xUsuarioId), reservaId, **entrada.model_dump());

@app.post("/painel/reservas/{reservaId}/nao-atender", tags = ["Atendimento"])
def naoAtender(reservaId: int, entrada: NaoAtenderEntrada,
               xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.naoAtender(usuarioDoCabecalho(xUsuarioId), reservaId, motivo = entrada.motivo);

@app.patch("/painel/reservas/{reservaId}", tags = ["Atendimento"])
def alterarReserva(reservaId: int, entrada: AlterarEntrada,
                   xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.alterarReserva(usuarioDoCabecalho(xUsuarioId), reservaId, **entrada.model_dump());

@app.post("/painel/reservas/{reservaId}/cancelar", tags = ["Atendimento"])
def cancelarReserva(reservaId: int, xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.cancelarReserva(usuarioDoCabecalho(xUsuarioId), reservaId);


#Painel: datas, disposições, mapas e espaços (só Técnico/Gerência)
@app.post("/painel/datas", tags = ["Configuração"], status_code = 201)
def programarData(entrada: ProgramarDataEntrada, xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.programarData(usuarioDoCabecalho(xUsuarioId), entrada.data, atracao = entrada.atracao,
                                 grandeEvento = entrada.grandeEvento, mapaId = entrada.mapaId);

@app.put("/painel/datas/{dia}/grande-evento", tags = ["Configuração"])
def marcarGrandeEvento(dia: date, entrada: GrandeEventoEntrada,
                       xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.marcarGrandeEvento(usuarioDoCabecalho(xUsuarioId), dia, grandeEvento = entrada.grandeEvento,
                                      mapaId = entrada.mapaId);

@app.put("/painel/datas/{dia}/mapa", tags = ["Configuração"])
def definirMapa(dia: date, entrada: MapaDaDataEntrada,
                xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.definirMapa(usuarioDoCabecalho(xUsuarioId), dia, entrada.mapaId);

@app.post("/painel/datas/{dia}/abrir-reservas", tags = ["Configuração"])
def abrirReservas(dia: date, xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.abrirReservas(usuarioDoCabecalho(xUsuarioId), dia);

@app.post("/painel/disposicoes", tags = ["Configuração"], status_code = 201)
def criarDisposicao(entrada: MapaEntrada, xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.criarDisposicao(usuarioDoCabecalho(xUsuarioId), entrada.nome, entrada.capacidades,
                                   descricao = entrada.descricao, principal = entrada.principal);

@app.put("/painel/disposicoes/{mapaId}/principal", tags = ["Configuração"])
def definirDisposicaoPrincipal(mapaId: int, xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.definirDisposicaoPrincipal(usuarioDoCabecalho(xUsuarioId), mapaId);

@app.post("/painel/mapas-especiais", tags = ["Configuração"], status_code = 201)
def criarMapaEspecial(entrada: MapaEntrada, xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.criarMapaEspecial(usuarioDoCabecalho(xUsuarioId), entrada.nome, entrada.capacidades,
                                     descricao = entrada.descricao);

@app.put("/painel/mapas/{mapaId}/espacos/{espacoId}", tags = ["Configuração"])
def ajustarCapacidade(mapaId: int, espacoId: int, entrada: CapacidadeEntrada,
                      xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.ajustarCapacidade(usuarioDoCabecalho(xUsuarioId), mapaId, espacoId, entrada.capacidade);

@app.get("/painel/espacos", tags = ["Configuração"])
def verEspacos():
    return list(sistema.armazem.espacos.values());

@app.patch("/painel/espacos/{espacoId}", tags = ["Configuração"])
def atualizarEspaco(espacoId: int, entrada: EspacoEntrada,
                    xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    return sistema.atualizarEspaco(usuarioDoCabecalho(xUsuarioId), espacoId, **entrada.model_dump());

@app.post("/painel/marcar-realizadas", tags = ["Configuração"])
def marcarRealizadas(xUsuarioId: Optional[int] = Header(None, alias = "X-Usuario-Id")):
    regras.exigirGestao(usuarioDoCabecalho(xUsuarioId));
    return {"atualizadas": sistema.marcarRealizadas()};