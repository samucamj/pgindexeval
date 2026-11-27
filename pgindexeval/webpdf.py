"""Geração do relatório em PDF (reportlab).

Recebe o resultado já calculado (o mesmo dicionário que a interface exibe) e
monta um PDF com cabeçalho, metadados, a sugestão em destaque, a tabela das
três métricas por cenário (com o índice recomendado realçado em verde) e o
aviso de que se trata de uma sugestão de apoio à decisão.
"""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

_AZUL = colors.HexColor("#2a4b7c")
_VERDE = colors.HexColor("#1b7f3b")
_VERDE_BG = colors.HexColor("#e6f4ea")
_CINZA = colors.HexColor("#5b6472")
_BORDA = colors.HexColor("#d8dde5")
_CAB_BG = colors.HexColor("#eef2f7")
_CODE_BG = colors.HexColor("#1e2733")
_CODE_FG = colors.HexColor("#e6edf3")


def _fmt(v: Any, suf: str = "") -> str:
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".") + suf
    return f"{v}{suf}"


def _xml(s: str) -> str:
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _br(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def gerar_pdf(j: dict[str, Any]) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm,
        title="Relatório pgIndexEval",
    )
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=16, textColor=_AZUL,
                        spaceAfter=4)
    sub = ParagraphStyle("sub", parent=ss["Normal"], fontSize=9, textColor=_CINZA,
                         spaceAfter=10)
    corpo = ParagraphStyle("corpo", parent=ss["Normal"], fontSize=10, leading=14)
    sugest = ParagraphStyle("sugest", parent=corpo, backColor=_VERDE_BG,
                            borderColor=_VERDE, borderWidth=1, borderPadding=8,
                            leading=15, spaceAfter=12)
    nota = ParagraphStyle("nota", parent=ss["Normal"], fontSize=8,
                          textColor=_CINZA, spaceBefore=10)
    celula = ParagraphStyle("cel", parent=ss["Normal"], fontSize=9, leading=12)
    secao = ParagraphStyle("secao", parent=ss["Normal"], fontSize=12,
                           textColor=_AZUL, spaceBefore=14, spaceAfter=4)
    estrtit = ParagraphStyle("estrtit", parent=ss["Normal"], fontSize=11,
                             textColor=_AZUL, spaceBefore=10, spaceAfter=2)
    ettit = ParagraphStyle("ettit", parent=ss["Normal"], fontSize=9.5,
                           spaceBefore=6, spaceAfter=1, leading=12)
    etdesc = ParagraphStyle("etdesc", parent=ss["Normal"], fontSize=8.5,
                            textColor=_CINZA, spaceAfter=3, leading=11)
    code = ParagraphStyle("code", parent=ss["Normal"], fontName="Courier",
                          fontSize=8, leading=11, textColor=_CODE_FG,
                          backColor=_CODE_BG, borderPadding=6, spaceAfter=4)
    stat = ParagraphStyle("stat", parent=ss["Normal"], fontSize=9,
                          textColor=_VERDE, backColor=_VERDE_BG, borderPadding=5,
                          spaceAfter=4, leading=12)

    def _code(txt: str) -> Paragraph:
        return Paragraph(_xml(txt).replace("\n", "<br/>"), code)

    def _reps(cab: str, vals: list, suf: str) -> Table:
        linhas = [[cab, "Tempo"]]
        for i, v in enumerate(vals, start=1):
            linhas.append([f"#{i}", _fmt(float(v), suf)])
        t = Table(linhas, colWidths=[24 * mm, 30 * mm], hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), _CAB_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), _AZUL),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.4, _BORDA),
            ("ALIGN", (1, 1), (1, -1), "RIGHT"),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ]))
        return t

    def _cel_tempo(ms: Any, plano: Any) -> Any:
        """Celula da tabela com o tempo e, abaixo, o plano observado."""
        if ms is None:
            return "—"
        return Paragraph(
            f"{_fmt(ms, ' ms')}<br/>"
            f'<font size="7" color="#5b6472">{_xml(plano or "—")}</font>', celula)

    el: list[Any] = []
    tipo = "Simulação de carga" if j.get("simulacao") else "Avaliação de indexação"
    el.append(Paragraph(f"pgIndexEval - {tipo}", h1))

    linhas = j.get("linhas")
    alvo = f"{j.get('tabela','')}.{j.get('coluna','')}"
    extra = f" &middot; multiplicador x{j.get('multiplicador')}" if j.get("simulacao") else ""
    el.append(Paragraph(
        f"Banco: {j.get('banco','—')} &middot; Alvo: {alvo} &middot; "
        f"Linhas: {linhas:,} {extra}<br/>".replace(",", ".") +
        f"Servidor: {j.get('versao','')}<br/>"
        f"Termo de busca: \"{j.get('termo','')}\" &middot; "
        f"Gerado em {datetime.now():%d/%m/%Y %H:%M}", sub))

    rec = next((c for c in j.get("cenarios", []) if c.get("recomendado")), None)
    if rec:
        el.append(Paragraph(
            f"<b>Sugestão:</b> implementar <b>{rec['nome']}</b>, com o menor tempo "
            f"no top-20 ({_fmt(rec['consulta_media_ms'],' ms')}), construção "
            f"{_fmt(rec['build_medio_s'],' s')}, disco {rec['disco']}. "
            f"A decisão final deve ponderar, em conjunto, o tempo de consulta, o "
            f"custo de construção e o espaço em disco.", sugest))

    cab = ["Estratégia", "Busca", "Construção", "Disco",
           "Top-20 (LIMIT 20)", "Recuperação (count)"]
    dados = [cab]
    idx_recomendado = None
    for i, c in enumerate(j.get("cenarios", []), start=1):
        if c.get("situacao") != "viavel":
            dados.append([Paragraph(c["nome"], celula),
                          Paragraph(c.get("busca", ""), celula),
                          Paragraph("<i>inviável</i>", celula),
                          Paragraph(c.get("erro", "") or "—", celula), "—", "—"])
            continue
        if c.get("recomendado"):
            idx_recomendado = i
        _suf = (" (recomendado)" if c.get("recomendado")
                else " (semântica)" if c.get("semantica") else "")
        dados.append([
            Paragraph(c["nome"] + _suf, celula),
            Paragraph(c.get("busca", ""), celula),
            _fmt(c.get("build_medio_s"), " s"),
            c.get("disco") or "—",
            _cel_tempo(c.get("consulta_media_ms"), c.get("plano")),
            _cel_tempo(c.get("total_media_ms"), c.get("plano_total")),
        ])

    tabela = Table(dados, colWidths=[34*mm, 26*mm, 22*mm, 18*mm, 37*mm, 37*mm])
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), _CAB_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), _AZUL),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, _BORDA),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (2, 1), (3, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if idx_recomendado is not None:
        estilo.append(("BACKGROUND", (0, idx_recomendado), (-1, idx_recomendado), _VERDE_BG))
    tabela.setStyle(TableStyle(estilo))
    el.append(tabela)
    el.append(Paragraph(
        "Cada célula de tempo traz o <b>plano</b> observado. A <b>recuperação completa</b> "
        "(count de todos os correspondentes, sem LIMIT) costuma inverter a relação entre GIN "
        "e GiST: o GiST tende a vencer no top-20 pela parada antecipada no LIMIT, e o GIN na "
        "recuperação completa por montar o conjunto de candidatos com mais eficiência.", nota))

    # ----------------- Passo a passo das medições ----------------- #
    el.append(Paragraph("Passo a passo das medições", secao))
    el.append(Paragraph(
        "Para cada estratégia: construção do índice (cada repetição), leitura do "
        "catálogo (disco), medição da consulta (com descarte de aquecimento) e "
        "limpeza. Sobre as repetições aplicam-se a média e o desvio-padrão amostral "
        "(divisão por n&minus;1). As estratégias são comparadas entre si, sem cenário "
        "sem índice.", nota))

    for c in j.get("cenarios", []):
        p = c.get("passos", {}) or {}
        cr = p.get("criar", {}) or {}
        bloco: list[Any] = []
        titulo = c["nome"] + (" (recomendado)" if c.get("recomendado")
                              else " (semântica)" if c.get("semantica") else "")
        if c.get("situacao") != "viavel":
            bloco.append(Paragraph(f"{titulo}: inviável", estrtit))
            if cr.get("ddl"):
                bloco.append(Paragraph("1. Tentativa de construção", ettit))
                bloco.append(_code(cr["ddl"] + ";"))
            bloco.append(Paragraph(
                "<b>Inviável:</b> " + _xml(cr.get("erro") or c.get("erro") or
                "o PostgreSQL recusou a criação deste índice."), etdesc))
            el.append(KeepTogether(bloco))
            continue

        bloco.append(Paragraph(titulo, estrtit))
        # 1. construcao
        bloco.append(Paragraph(
            f"1. Construção do índice: {cr.get('n', 1)}x (drop + create)", ettit))
        bloco.append(Paragraph(
            "O índice é removido e recriado; cada criação é cronometrada.", etdesc))
        if cr.get("sessao"):
            bloco.append(_code(cr["sessao"] + ";"))
        bloco.append(_code((cr.get("ddl") or "") + ";"))
        bloco.append(_reps("Repetição", cr.get("repeticoes_s", []), " s"))
        bloco.append(Paragraph(
            f"Média = <b>{_fmt(cr.get('media_s'),' s')}</b> &middot; desvio amostral "
            f"(n&minus;1) = <b>{_fmt(cr.get('desvio_s'),' s')}</b>", stat))
        el.append(KeepTogether(bloco))

        # 2. disco
        cat = p.get("catalogo", {}) or {}
        b2: list[Any] = [Paragraph("2. Espaço em disco (catálogo do PostgreSQL)", ettit),
                         Paragraph("Tamanho lido direto do catálogo, sem estimativa.", etdesc),
                         _code(cat.get("sql", "")),
                         Paragraph(f"<b>{cat.get('legivel','—')}</b> "
                                   f"({_br(cat.get('bytes') or 0)} bytes)", etdesc)]
        el.append(KeepTogether(b2))

        # 3. consulta
        q = p.get("consulta", {}) or {}
        prep = ";\n".join(q.get("preparacao", []))
        if prep:
            prep += ";"
        b3: list[Any] = [
            Paragraph(f"3. Tempo de resposta top-20 (LIMIT 20): {q.get('n',0)}x "
                      "(medido pelo servidor)", ettit),
            Paragraph(f"Sessão reiniciada, varredura sequencial desabilitada; "
                      f"{q.get('aquecimento',0)} execução(ões) de aquecimento "
                      "descartada(s); demais medidas pelo Execution Time do "
                      "EXPLAIN (ANALYZE).", etdesc),
            _code(prep + "\n\n" + (q.get("explain", "") or "") + ";"),
            _reps("Execução", q.get("repeticoes_ms", []), " ms"),
            Paragraph(f"Média = <b>{_fmt(q.get('media_ms'),' ms')}</b> &middot; desvio "
                      f"amostral (n&minus;1) = <b>{_fmt(q.get('desvio_ms'),' ms')}</b> "
                      f"&middot; Plano: <b>{_xml(q.get('plano') or '—')}</b>", stat)]
        el.append(KeepTogether(b3))

        # 4. recuperacao completa (count), apenas nas estrategias de texto
        tt = p.get("total") or {}
        prox = 4
        if tt:
            prep_t = ";\n".join(tt.get("preparacao", []))
            if prep_t:
                prep_t += ";"
            b_tot: list[Any] = [
                Paragraph(f"4. Recuperação completa: count(*) de todos os "
                          f"correspondentes, {tt.get('n',0)}x", ettit),
                Paragraph("Mesma busca, sem LIMIT, contando todas as linhas "
                          "correspondentes; o plano não é forçado (o otimizador "
                          "escolhe). É a medição que inverte a relação entre GIN e "
                          "GiST em relação ao top-20.", etdesc),
                _code(prep_t + "\n\n" + (tt.get("explain", "") or "") + ";"),
                _reps("Execução", tt.get("repeticoes_ms", []), " ms"),
                Paragraph(f"Média = <b>{_fmt(tt.get('media_ms'),' ms')}</b> &middot; desvio "
                          f"amostral (n&minus;1) = <b>{_fmt(tt.get('desvio_ms'),' ms')}</b> "
                          f"&middot; Plano: <b>{_xml(tt.get('plano') or '—')}</b>", stat)]
            el.append(KeepTogether(b_tot))
            prox = 5

        # exclusao (numeração depende de haver recuperação completa)
        b4: list[Any] = [Paragraph(f"{prox}. Exclusão e limpeza", ettit),
                         Paragraph("O índice de teste é removido; nada permanece na base.", etdesc),
                         _code((cr.get("drop_ddl") or "") + ";")]
        el.append(KeepTogether(b4))

    el.append(Spacer(1, 6))
    el.append(Paragraph(
        "Verde = índice recomendado (menor tempo no top-20). Os valores dependem "
        "do ambiente de medição e constituem uma <b>sugestão</b> de apoio à decisão. "
        "pgIndexEval &middot; Produto Técnico-Tecnológico &middot; MGTI/UCB.", nota))

    doc.build(el)
    return buf.getvalue()
