from __future__ import annotations

from src.domain.nps import classify, nps_index

CHAT_MARIA = "1c70aecd-20d1-45a0-8476-b4d351e40565"
CHAT_MOISES = "ae7a40fd-b807-4cc0-b3ad-87122bb95411"


def test_nps_rules():
    assert classify(9) == "promotor" and classify(7) == "pasivo" and classify(3) == "detractor"
    assert nps_index([9, 7]) == 50.0
    assert nps_index([]) is None


def test_overview(make_container):
    o = make_container().queries.overview()
    assert o["total_chats"] == 2
    assert o["promesas_de_pago"] == 1
    assert o["monto_total_prometido"] == 212.89
    assert o["citas_agendadas"] == 1
    assert o["nps_promedio"] == 8.0
    assert o["clientes_unicos_en_gestion"] == 2
    assert o["dias_cargados"] == ["2026-12-17"]


def test_dates_are_converted_to_local_time(make_container):
    chat = make_container().queries.get_chat_transcript(CHAT_MOISES)
    # created_at viene en UTC (17:28) y se muestra en hora de Lima
    assert chat["inicio"] == "2026-12-17 12:28"


def test_chat_outcomes(make_container):
    q = make_container().queries
    assert [c["chat_id"] for c in q.list_chats(outcome="promesa_de_pago")["chats"]] == [CHAT_MOISES]
    assert [c["chat_id"] for c in q.list_chats(outcome="cita_con_asesor")["chats"]] == [CHAT_MARIA]


def test_search_messages_ignores_accents(make_container):
    hits = make_container().queries.search_messages("pausa laboral", sender="user")
    assert hits["total"] >= 1
    assert all(h["chat_id"] == CHAT_MOISES for h in hits["coincidencias"])


def test_customer_profile_masks_pii(make_container):
    profile = make_container().queries.get_customer("17068457")
    assert profile["cliente"]["nombre"] == "Moises"
    assert profile["historial_por_dia"][0]["dia"] == "2026-12-17"
    assert profile["cliente"]["dni"].startswith("*****")
    assert profile["promesas_de_pago"][0]["monto"] == 212.89
    assert profile["nps"][0]["puntaje"] == 9


def test_customer_by_dni(make_container):
    profile = make_container().queries.get_customer("43191246")
    assert profile["cliente"]["cic"] == "07429432"
    assert len(profile["citas"]) == 1


def test_non_payment_reasons(make_container):
    r = make_container().queries.non_payment_reasons()
    assert r["total_chats_con_motivo"] == 2


def test_search_customers(make_container):
    r = make_container().queries.search_customers(classification="alto riesgo")
    assert [c["cic"] for c in r["clientes"]] == ["17068457"]
