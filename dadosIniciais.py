from __future__ import annotations;

from datetime import datetime;
from typing import Callable, Optional;

from modelos import Espaco, Perfil, UsuarioAdmin;
from servicos import SistemaReservas;

# Áreas reserváveis (seção 6 dos requisitos v5) - capacidade de referência
areas = [
    ("Lateral Esquerda", 40),
    ("Lateral Direita (Próximo à Chopeira Grande)", 30),
    ("Ponta Esquerda (Perto da Sinuca)", 40),
    ("Frente Fileira C", 15),
    ("Lateral Externa", 40),
    ("Frente ao Caixa da Área Externa", 8),
    ("Mesão", 25),
    ("Mezanino Superior", 180),
];

# As 5 disposições do salão: (nome, descrição, {área: capacidade}). Área que não aparece fica fechada.
# Pendente: nomes e capacidades reais das disposições 2 a 5 - por enquanto são cópias da 1
disposicoes = [
    ("Disposição 1", "Disposição atual do salão (378 lugares)", dict(areas)),
    ("Disposição 2", "A definir com a equipe", dict(areas)),
    ("Disposição 3", "A definir com a equipe", dict(areas)),
    ("Disposição 4", "A definir com a equipe", dict(areas)),
    ("Disposição 5", "A definir com a equipe", dict(areas)),
];
disposicaoPrincipal = "Disposição 1";

equipe = [
    ("Marina", "marina@galpao17.com.br", Perfil.tecnico),
    ("Rebeca", "rebeca@galpao17.com.br", Perfil.administracao),
];


def novoSistema(relogio: Optional[Callable[[], datetime]] = None) -> SistemaReservas:
    s = SistemaReservas(relogio = relogio) if relogio else SistemaReservas();
    a = s.armazem;
    for nome, email, perfil in equipe:
        u = UsuarioAdmin(id = a.proximoId("usuario"), nome = nome, email = email, perfil = perfil);
        a.usuarios[u.id] = u;
    for nome, capacidade in areas:
        e = Espaco(id = a.proximoId("espaco"), nome = nome, capacidadePadrao = capacidade);
        a.espacos[e.id] = e;
    gestor = usuario(s, "Marina");
    for nome, descricao, capacidades in disposicoes:
        s.criarDisposicao(gestor, nome, {espaco(s, area).id: cap for area, cap in capacidades.items()},
                          descricao = descricao, principal = nome == disposicaoPrincipal);
    return s;


def usuario(s: SistemaReservas, nome: str) -> UsuarioAdmin:
    return next(u for u in s.armazem.usuarios.values() if u.nome == nome);


def espaco(s: SistemaReservas, nome: str) -> Espaco:
    return next(e for e in s.armazem.espacos.values() if e.nome == nome);
