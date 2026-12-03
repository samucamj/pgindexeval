# -*- coding: utf-8 -*-
"""Recall da busca aproximada do IVFFlat.

Mede a fidelidade da busca vetorial aproximada tomando a busca exata (varredura
completa por distancia de cosseno) como referencia. Para um conjunto de vetores
de consulta amostrados da propria tabela, compara o conjunto dos k vizinhos
devolvidos pelo IVFFlat com o da busca exata: recall@k = |interseccao| / k.
Nao exige julgamento humano de relevancia. Reproduz, no app, a metrica
apresentada no Capitulo 5 da dissertacao (Tabela 6).
"""
from __future__ import annotations

import random
import statistics
from typing import Any

from .db import Database


def medir_recall(db: Database, tabela: str, coluna: str, probes: int,
                 n_consultas: int = 50, ks: tuple[int, ...] = (10, 20),
                 seed: int = 42) -> dict[str, Any] | None:
    """Devolve o recall@k medio e desvio para o IVFFlat, ou None se nao der.

    `tabela` e `coluna` ja devem vir citados (entre aspas). Usa o ctid como
    identidade das linhas, para dispensar uma chave primaria declarada.
    """
    assert db.conn is not None
    with db.conn.cursor() as cur:
        cur.execute(f"SELECT ctid::text FROM {tabela} WHERE {coluna} IS NOT NULL")
        ids = [r[0] for r in cur.fetchall()]
        if len(ids) <= max(ks):
            return None
        random.Random(seed).shuffle(ids)
        ids = ids[:n_consultas]

        sql = (f"SELECT ctid::text FROM {tabela} "
               f"WHERE {coluna} IS NOT NULL AND ctid <> %(q)s::tid "
               f"ORDER BY {coluna} <=> "
               f"(SELECT {coluna} FROM {tabela} WHERE ctid = %(q)s::tid) "
               f"LIMIT %(k)s")

        def topk(q: str, k: int) -> set[str]:
            cur.execute(sql, {"q": q, "k": k})
            return {r[0] for r in cur.fetchall()}

        # Gabarito: busca exata (varredura completa, sem o indice IVFFlat).
        cur.execute("SET enable_indexscan = off")
        cur.execute("SET enable_seqscan = on")
        exato = {(q, k): topk(q, k) for q in ids for k in ks}

        # Busca aproximada do IVFFlat, no numero de sondagens configurado.
        cur.execute("SET enable_seqscan = off")
        cur.execute("RESET enable_indexscan")
        cur.execute(f"SET ivfflat.probes = {int(probes)}")
        out: dict[str, Any] = {"n": len(ids), "probes": int(probes)}
        for k in ks:
            rec = [len(topk(q, k) & exato[(q, k)]) / k for q in ids]
            media = statistics.mean(rec)
            desvio = statistics.stdev(rec) if len(rec) > 1 else 0.0
            out[f"k{k}"] = {"media": round(media, 4), "desvio": round(desvio, 4)}
        cur.execute("RESET ALL")
    return out
