# Testes das disposições do salão. Rodar na pasta do projeto: python -m unittest discover testes
import os, sys, unittest;
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))));
from datetime import date, datetime;

from dadosIniciais import novoSistema, usuario, espaco;
from erros import ErroDeNegocio, PermissaoNegada;
from modelos import SolicitacaoReserva, TipoMapa, TipoResultado;
from servicos import fuso;

QUA_11 = datetime(2026, 11, 11, 10, 0, tzinfo=fuso);
QUI_19 = date(2026, 11, 19);


def pedido(**kw):
    base = dict(nome = "Ana Paula", telefone = "(61) 98765-4321", email = "ana@email.com", data = QUI_19,
                quantidadePessoas = 4, tipoSolicitacao = "Aniversário");
    base.update(kw);
    return SolicitacaoReserva(**base);


class TestDisposicoes(unittest.TestCase):
    def setUp(self):
        self.s = novoSistema(relogio = lambda: QUA_11);
        self.tec = usuario(self.s, "Marina");
        self.adm = usuario(self.s, "Rebeca");
        self.esq = espaco(self.s, "Lateral Esquerda").id;
        self.mez = espaco(self.s, "Mezanino Superior").id;
        self.d = {m.nome: m for m in self.s.disposicoes()};

    def test_cinco_disposicoes_e_uma_principal(self):
        self.assertEqual(len(self.s.disposicoes()), 5);
        self.assertEqual(self.s.disposicaoPrincipal().nome, "Disposição 1");
        self.assertEqual(sum(1 for m in self.s.disposicoes() if m.principal), 1);

    def test_data_sem_escolha_usa_principal(self):
        de = self.s.programarData(self.tec, QUI_19);
        self.assertEqual(de.mapaId, self.d["Disposição 1"].id);
        self.assertTrue(de.reservas_abertas);
        self.assertEqual(sum(o.capacidade for o in self.s.locaisDaData(QUI_19)), 378);

    def test_data_com_outra_disposicao(self):
        self.s.ajustarCapacidade(self.tec, self.d["Disposição 2"].id, self.mez, 0);  # mezanino fechado
        self.s.programarData(self.tec, QUI_19, mapaId = self.d["Disposição 2"].id);
        self.assertNotIn(self.mez, [o.espacoId for o in self.s.locaisDaData(QUI_19)]);
        r = self.s.solicitarReserva(pedido(espacoId = self.mez));
        self.assertEqual(r.tipo, TipoResultado.localIndisponivel);  # área fechada: sugere outras áreas
        self.assertTrue(r.alternativas);
        dia = next(d for d in self.s.calendario(2026, 11) if d.data == QUI_19);
        self.assertEqual((dia.tipo, dia.disposicao), ("comum", "Disposição 2"));

    def test_trocar_disposicao_recusa_se_reserva_nao_cabe(self):
        self.s.programarData(self.tec, QUI_19);
        self.s.solicitarReserva(pedido(espacoId = self.esq, quantidadePessoas = 30));
        self.s.ajustarCapacidade(self.tec, self.d["Disposição 3"].id, self.esq, 20);
        with self.assertRaises(ErroDeNegocio) as erro:
            self.s.definirMapa(self.tec, QUI_19, self.d["Disposição 3"].id);
        self.assertIn("Lateral Esquerda cabe 20 e tem 30", erro.exception.mensagem);
        self.assertEqual(self.s.armazem.dataPorDia(QUI_19).mapaId, self.d["Disposição 1"].id);  # nada mudou

    def test_trocar_disposicao_quando_cabe(self):
        self.s.programarData(self.tec, QUI_19);
        self.s.solicitarReserva(pedido(espacoId = self.esq, quantidadePessoas = 10));
        self.s.definirMapa(self.tec, QUI_19, self.d["Disposição 4"].id);
        self.assertEqual(self.s.resumoDoDia(self.adm, QUI_19)["disposicao"], "Disposição 4");

    def test_reduzir_capacidade_com_reservas_futuras(self):
        self.s.programarData(self.tec, QUI_19);
        self.s.solicitarReserva(pedido(espacoId = self.esq, quantidadePessoas = 30));
        with self.assertRaises(ErroDeNegocio):
            self.s.ajustarCapacidade(self.tec, self.d["Disposição 1"].id, self.esq, 25);
        self.s.ajustarCapacidade(self.tec, self.d["Disposição 1"].id, self.esq, 35);
        self.assertEqual(self.s.vagas(QUI_19, self.esq), 5);

    def test_trocar_principal(self):
        self.s.definirDisposicaoPrincipal(self.tec, self.d["Disposição 5"].id);
        self.assertEqual(self.s.disposicaoPrincipal().nome, "Disposição 5");
        self.assertFalse(self.d["Disposição 1"].principal);
        de = self.s.programarData(self.tec, QUI_19);
        self.assertEqual(de.mapaId, self.d["Disposição 5"].id);

    def test_mapa_especial_continua_fechado_ate_abrir(self):
        m = self.s.criarMapaEspecial(self.tec, "Show acústico", {self.esq: 40});
        self.assertEqual(m.tipo, TipoMapa.especial);
        with self.assertRaises(ErroDeNegocio):
            self.s.definirDisposicaoPrincipal(self.tec, m.id);
        self.s.programarData(self.tec, QUI_19, mapaId = m.id);
        self.assertEqual(self.s.solicitarReserva(pedido(espacoId = self.esq)).tipo, TipoResultado.dataIndisponivel);
        self.s.abrirReservas(self.tec, QUI_19);
        self.assertEqual(self.s.solicitarReserva(pedido(espacoId = self.esq)).tipo, TipoResultado.confirmada);

    def test_nome_repetido_e_permissao(self):
        with self.assertRaises(ErroDeNegocio):
            self.s.criarDisposicao(self.tec, "disposição 1", {self.esq: 10});
        with self.assertRaises(PermissaoNegada):
            self.s.criarDisposicao(self.adm, "Disposição 6", {self.esq: 10});

    def test_desmarcar_grande_evento_volta_para_disposicao(self):
        self.s.programarData(self.tec, QUI_19, grandeEvento = True);
        de = self.s.marcarGrandeEvento(self.tec, QUI_19, False, mapaId = self.d["Disposição 3"].id);
        self.assertEqual(de.mapaId, self.d["Disposição 3"].id);


if __name__ == "__main__":
    unittest.main();
