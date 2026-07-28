"""CLI do gerador de holerite."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml


def _carregar_dados(path: str) -> dict[str, Any]:
    """Carrega dados de YAML ou JSON."""
    texto = Path(path).read_text(encoding="utf-8")
    if path.endswith(".json"):
        return json.loads(texto)
    return yaml.safe_load(texto)


def _parse_dados(raw: dict[str, Any]):
    """Converte dicionário bruto para modelos Pydantic."""
    from datetime import date

    from .modelos import (
        AdicionalViagem,
        Configuracao,
        Empresa,
        Funcionario,
        MesHolerite,
        RubricaHoraExtra,
        TipoHoraExtra,
    )

    empresa = Empresa(**raw["empresa"])

    func_raw = raw["funcionario"]
    func_raw["admissao"] = date.fromisoformat(func_raw["admissao"])
    funcionario = Funcionario(**func_raw)

    meses: list[MesHolerite] = []
    for m in raw["meses"]:
        hes = []
        for he in m.get("horas_extras", []):
            hes.append(RubricaHoraExtra(**he))

        av = None
        if "adicional_viagem" in m and m["adicional_viagem"]:
            av = AdicionalViagem(**m["adicional_viagem"])

        # Parse Decimal fields
        from decimal import Decimal

        desconto_adiantamento = Decimal(str(m.get("desconto_adiantamento", 0)))
        contrib = (
            Decimal(str(m["contribuicao_assistencial"]))
            if "contribuicao_assistencial" in m and m["contribuicao_assistencial"] is not None
            else None
        )
        irrf_ovr = (
            Decimal(str(m["irrf_override"]))
            if "irrf_override" in m and m["irrf_override"] is not None
            else None
        )

        outros_v = [
            (str(o["codigo"]), str(o["descricao"]), Decimal(str(o["valor"])))
            for o in m.get("outros_vencimentos", [])
        ]
        outros_d = [
            (str(o["codigo"]), str(o["descricao"]), Decimal(str(o["valor"])))
            for o in m.get("outros_descontos", [])
        ]

        # Target adjustment fields
        alvo = (
            Decimal(str(m["total_vencimentos_alvo"]))
            if "total_vencimentos_alvo" in m and m["total_vencimentos_alvo"] is not None
            else None
        )
        tolerancia = (
            Decimal(str(m["tolerancia_vencimentos"]))
            if "tolerancia_vencimentos" in m
            else Decimal("100.00")
        )
        rubrica_ajuste = str(m.get("rubrica_ajuste", "auto"))

        meses.append(
            MesHolerite(
                mes=m["mes"],
                ano=m["ano"],
                dias_normais=m.get("dias_normais", 30),
                horas_extras=hes,
                adicional_viagem=av,
                desconto_adiantamento=desconto_adiantamento,
                contribuicao_assistencial=contrib,
                irrf_override=irrf_ovr,
                outros_vencimentos=outros_v,
                outros_descontos=outros_d,
                total_vencimentos_alvo=alvo,
                tolerancia_vencimentos=tolerancia,
                rubrica_ajuste=rubrica_ajuste,
            )
        )

    output = raw.get("output", "output/holerites.pdf")
    dependentes = raw.get("dependentes_irrf", 0)
    regime = raw.get("regime_irrf", "2026")

    return Configuracao(
        empresa=empresa,
        funcionario=funcionario,
        dependentes_irrf=dependentes,
        regime_irrf=regime,
        meses=meses,
        output=output,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Gerador de holerite com layout Domínio Folha"
    )
    parser.add_argument(
        "arquivo",
        nargs="?",
        default="input/dados.yaml",
        help="Arquivo YAML/JSON com dados (padrão: input/dados.yaml)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Caminho de saída do PDF (sobrescreve o configurado no YAML)",
    )
    parser.add_argument(
        "--stdout",
        action="store_true",
        help="Exibe os cálculos no terminal (sem gerar PDF)",
    )

    args = parser.parse_args(argv)

    try:
        raw = _carregar_dados(args.arquivo)
    except FileNotFoundError:
        print(f"Erro: arquivo não encontrado: {args.arquivo}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Erro ao ler arquivo: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        config = _parse_dados(raw)
    except Exception as e:
        print(f"Erro ao processar dados: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)

    from .calculos import processar_mes

    resultados = []
    for mes_data in config.meses:
        resultado = processar_mes(
            config.funcionario, mes_data, config.dependentes_irrf, config.regime_irrf
        )
        resultados.append(resultado)

        if args.stdout:
            _exibir_resultado(resultado)
            print()

    if args.stdout:
        return

    output = args.output or config.output
    from .layout import gerar_pdf

    gerar_pdf(resultados, output)
    print(f"PDF gerado: {output}")


def _exibir_resultado(r) -> None:
    """Exibe resultado no terminal."""
    print(f"\n{'='*70}")
    print(f"  {r.nome_mes}")
    print(f"{'='*70}")
    print(f"  {'Cód.':<6} {'Descrição':<35} {'Ref.':>8} {'Venc.':>12} {'Desc.':>12}")
    print(f"  {'-'*6} {'-'*35} {'-'*8} {'-'*12} {'-'*12}")
    for rub in r.rubricas:
        v = f"{rub.vencimento:,.2f}" if rub.vencimento > 0 else ""
        d = f"{rub.desconto:,.2f}" if rub.desconto > 0 else ""
        print(
            f"  {rub.codigo:<6} {rub.descricao:<35} "
            f"{rub.referencia:>8} {v:>12} {d:>12}"
        )
    print(f"  {'-'*6} {'-'*35} {'-'*8} {'-'*12} {'-'*12}")
    print(
        f"  {'TOTAIS':<41} {'':>8} "
        f"{r.total_vencimentos:>12,.2f} {r.total_descontos:>12,.2f}"
    )
    print(f"\n  Valor Líquido: {r.valor_liquido:,.2f}")
    print(f"  Salário Base: {r.salario_base:,.2f}  |  INSS: {r.sal_contr_inss:,.2f}")
    print(f"  Base FGTS: {r.base_calc_fgts:,.2f}  |  FGTS: {r.fgts_mes:,.2f}")
    print(f"  Base IRRF: {r.base_calc_irrf:,.2f}  |  Faixa: {r.faixa_irrf}%")


if __name__ == "__main__":
    main()
