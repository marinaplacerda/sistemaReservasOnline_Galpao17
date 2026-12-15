# Testes da API HTTP. Rodar na pasta do projeto: python -m unittest discover tests
import os, sys, unittest;
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))));
from datetime import date, datetime;

from fastapi.testclient import TestClient;

import api;
from dadosIniciais import novoSistema, usuario, espaco;
from servicos import fuso;

QUA_11 = datetime(2026, 11, 11, 10, 0, tzinfo=fuso);
QUI_19 = "2026-11-19";


def pedido(**kw):
    base = dict(nome = "Ana Paula", telefone = "(61) 98765-4321", email = "ana@email.com", data = QUI_19,
                quantidadePessoas = 4, tipoSolicitacao = "Aniversário");
    base.update(kw);
    return base;


class TestApi(unittest.TestCase):
    def setUp(self):
        api.sistema = novoSistema(relogio = lambda: QUA_11);
        self.c = TestClient(api.app);
        self.tec = {"X-Usuario-Id": str(usuario(api.sistema, "Marina").id)};
        self.adm = {"X-Usuario-Id": str(usuario(api.sistema, "Rebeca").id)};
        self.esq = espaco(api.sistema, "Lateral Esquerda").id;
        self.c.post("/painel/datas", json = {"data": QUI_19, "atracao": "Samba"}, headers = self.tec);

    def test_calendario_mostra_data_programada(self):
        r = self.c.get("/calendario", params = {"ano": 2026, "mes": 11});
        self.assertEqual(r.status_code, 200);
        dia = next(d for d in r.json() if d["data"] == QUI_19);
        self.assertEqual(dia["tipo"], "comum");
        self.assertEqual(dia["atracao"], "Samba");

    def test_locais_com_vagas(self):
        r = self.c.get(f"/datas/{QUI_19}/locais");
        esq = next(l for l in r.json() if l["espacoId"] == self.esq);
        self.assertEqual((esq["capacidade"], esq["vagas"]), (40, 40));

    def test_reserva_confirmada_201_e_ocupa_lugar(self):
        r = self.c.post("/reservas", json = pedido(espacoId = self.esq));
        self.assertEqual(r.status_code, 201);
        corpo = r.json();
        self.assertEqual(corpo["tipo"], "confirmada");
        self.assertTrue(corpo["reserva"]["codigo"].startswith("G17-"));
        self.assertNotIn("clienteId", corpo["reserva"]);
        vagas = next(l["vagas"] for l in self.c.get(f"/datas/{QUI_19}/locais").json() if l["espacoId"] == self.esq);
        self.assertEqual(vagas, 36);

    def test_dados_invalidos_422_com_erros_por_campo(self):
        r = self.c.post("/reservas", json = pedido(espacoId = self.esq, telefone = "123", email = "x"));
        self.assertEqual(r.status_code, 422);
        self.assertEqual(set(r.json()["erros"]), {"telefone", "email"});

    def test_data_sem_programacao_409(self):
        r = self.c.post("/reservas", json = pedido(espacoId = self.esq, data = "2026-11-20"));
        self.assertEqual(r.status_code, 409);
        self.assertEqual(r.json()["tipo"], "dataIndisponivel");

    def test_grupo_grande_vai_para_fila(self):
        r = self.c.post("/reservas", json = pedido(espacoId = self.esq, quantidadePessoas = 50));
        self.assertEqual((r.status_code, r.json()["tipo"]), (201, "encaminhada"));
        fila = self.c.get("/painel/fila", headers = self.adm).json();
        self.assertEqual(len(fila), 1);

    def test_painel_sem_cabecalho_403(self):
        self.assertEqual(self.c.get("/painel/fila").status_code, 403);
        self.assertEqual(self.c.post("/painel/reservas", json = pedido(espacoId = self.esq)).status_code, 403);

    def test_administracao_so_visualiza(self):
        self.c.post("/reservas", json = pedido(espacoId = self.esq));
        reservas = self.c.get("/painel/reservas", params = {"dia": QUI_19}, headers = self.adm).json();
        r = self.c.post(f"/painel/reservas/{reservas[0]['id']}/cancelar", headers = self.adm);
        self.assertEqual(r.status_code, 403);
        self.assertIn("erro", r.json());

    def test_tecnico_cancela_e_notificacao_sai(self):
        self.c.post("/reservas", json = pedido(espacoId = self.esq));
        rid = self.c.get("/painel/reservas", params = {"dia": QUI_19}, headers = self.tec).json()[0]["id"];
        r = self.c.post(f"/painel/reservas/{rid}/cancelar", headers = self.tec);
        self.assertEqual((r.status_code, r.json()["status"]), (200, "cancelada"));
        again = self.c.post(f"/painel/reservas/{rid}/cancelar", headers = self.tec);
        self.assertEqual(again.status_code, 409);
        tipos = [n["tipo"] for n in self.c.get("/painel/notificacoes", headers = self.tec).json()];
        self.assertEqual(tipos, ["cancelamento", "confirmacao"]);

    def test_reserva_inexistente_404(self):
        self.assertEqual(self.c.post("/painel/reservas/999/cancelar", headers = self.tec).status_code, 404);

    def test_resumo_do_dia(self):
        self.c.post("/reservas", json = pedido(espacoId = self.esq));
        r = self.c.get("/painel/resumo", params = {"dia": QUI_19}, headers = self.adm).json();
        self.assertEqual((r["reservasConfirmadas"], r["pessoasConfirmadas"], r["capacidadeTotal"]), (1, 4, 378));
        self.assertIn("vagas", r["areas"][0]);

    def test_cinco_disposicoes(self):
        self.assertEqual(len(self.c.get("/disposicoes").json()), 5);


if __name__ == "__main__":
    unittest.main();