"""Medicao do tempo de consulta de um cenario.

Reproduz o protocolo da dissertacao: a sessao e reiniciada (RESET ALL), a
varredura sequencial e desabilitada (SET enable_seqscan = off) para forcar o
uso do indice pretendido, aplicam-se as preparacoes do cenario (ex.:
SET ivfflat.probes = 10), executa-se um aquecimento do cache e, em seguida, a
consulta e medida 'repeticoes_consulta' vezes com EXPLAIN (ANALYZE, BUFFERS).
O plano de execucao e capturado para validar qual metodo de acesso foi usado.
"""

from __future__ import annotations

from .config import Cenario, Config
from .db import Database, extrair_plano


def preparar_sessao(db: Database, cfg: Config, cenario: Cenario) -> None:
    db.executar("RESET ALL")
    if not cfg.enable_seqscan:
        db.executar("SET enable_seqscan = off")
    for comando in cenario.preparacao:
        db.executar(comando)


def _medir_sql(db: Database, cfg: Config, sql: str,
               preparacao: list[str]) -> tuple[list[float], str]:
    """Mede um SQL com o protocolo da dissertacao e devolve (tempos_ms, plano).

    Reinicia a sessao (RESET ALL), desabilita a varredura sequencial, aplica as
    preparacoes informadas, descarta o aquecimento do cache e mede
    'repeticoes_consulta' vezes com EXPLAIN (ANALYZE, BUFFERS).
    """
    db.executar("RESET ALL")
    if not cfg.enable_seqscan:
        db.executar("SET enable_seqscan = off")
    for comando in preparacao:
        db.executar(comando)

    # aquecimento do cache (descartado)
    for _ in range(cfg.descartar_aquecimento):
        db.medir(sql)

    tempos: list[float] = []
    plano = "?"
    for i in range(cfg.repeticoes_consulta):
        ms, raiz = db.medir(sql)
        tempos.append(ms)
        if i == 0:
            plano = extrair_plano(raiz)

    db.executar("RESET ALL")
    return tempos, plano


def medir_consulta(db: Database, cfg: Config, cenario: Cenario) -> tuple[list[float], str]:
    """Devolve (tempos_ms, plano) para a consulta top-20 do cenario."""
    return _medir_sql(db, cfg, cenario.consulta, cenario.preparacao)


def medir_total(db: Database, cfg: Config, cenario: Cenario) -> tuple[list[float], str]:
    """Devolve (tempos_ms, plano) para a recuperacao completa (count(*)).

    Usa a preparacao propria do cenario para a recuperacao completa (sem forcar
    index/bitmap), de modo que o otimizador escolha livremente o plano -- como
    na secao 5.2, em que GIN e GiST sao lidos por Bitmap Heap Scan.
    """
    if not cenario.consulta_total:
        return [], "?"
    return _medir_sql(db, cfg, cenario.consulta_total, cenario.preparacao_total)


def medir_rank(db: Database, cfg: Config, cenario: Cenario) -> tuple[list[float], str]:
    """Devolve (tempos_ms, plano) para a consulta ordenada por ts_rank (FTS)."""
    if not cenario.consulta_rank:
        return [], "?"
    return _medir_sql(db, cfg, cenario.consulta_rank, cenario.preparacao)
