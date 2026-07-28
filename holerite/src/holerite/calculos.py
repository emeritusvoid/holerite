"""Motor de cálculos trabalhistas: INSS, IRRF, FGTS, horas extras, DSR."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from .calendario import dias_dsr_no_mes, dias_uteis_no_mes, razao_dsr
from .modelos import (
    AdicionalViagem,
    Funcionario,
    MesHolerite,
    ResultadoMensal,
    RubricaCalculada,
    RubricaHoraExtra,
    TipoHoraExtra,
)

# Constantes
HORAS_MES = Decimal("220")  # horas mensais padrão CLT
FGTS_ALIQUOTA = Decimal("0.08")  # 8%

# Tabela INSS 2026 (Portaria Interministerial MPS/MF Nº 13/2026)
INSS_FAIXAS_2026: list[tuple[Decimal, Decimal, Decimal]] = [
    # (teto_faixa, aliquota, acumulado_faixas_anteriores)
    (Decimal("1621.00"), Decimal("0.075"), Decimal("0")),
    (Decimal("2902.84"), Decimal("0.09"), Decimal("121.58")),  # 1621.00 * 0.075
    (Decimal("4354.27"), Decimal("0.12"), Decimal("236.95")),  # anterior + (2902.84-1621.00)*0.09
    (Decimal("8475.55"), Decimal("0.14"), Decimal("411.12")),  # anterior + (4354.27-2902.84)*0.12
]
TETO_INSS = Decimal("8475.55")

# Tabela IRRF 2026 (tabela progressiva tradicional)
IRRF_FAIXAS_2026: list[tuple[Decimal, Decimal, Decimal]] = [
    # (teto_faixa, aliquota, parcela_a_deduzir)
    (Decimal("2428.80"), Decimal("0"), Decimal("0")),
    (Decimal("3271.38"), Decimal("0.075"), Decimal("182.16")),
    (Decimal("4087.65"), Decimal("0.15"), Decimal("394.16")),
    (Decimal("4903.63"), Decimal("0.225"), Decimal("675.49")),
    (Decimal("999999999"), Decimal("0.275"), Decimal("908.73")),
]

# Tabela IRRF 2025 (tabela antiga, compatibilidade)
IRRF_FAIXAS_2025: list[tuple[Decimal, Decimal, Decimal]] = [
    (Decimal("2259.20"), Decimal("0"), Decimal("0")),
    (Decimal("2826.65"), Decimal("0.075"), Decimal("169.44")),
    (Decimal("3751.05"), Decimal("0.15"), Decimal("381.44")),
    (Decimal("4664.68"), Decimal("0.225"), Decimal("662.77")),
    (Decimal("999999999"), Decimal("0.275"), Decimal("896.00")),
]

# Dedução por dependente IRRF (2026)
DEDUCAO_DEPENDENTE = Decimal("189.59")

# Redutor IRRF 2026 (Lei da isenção até R$ 5.000)
# Para renda <= 5000: redução máxima de 312.89
# Para renda entre 5000.01 e 7350.00: fórmula gradual
REDUTOR_IRRF_MAX = Decimal("312.89")
REDUTOR_IRRF_LIMITE = Decimal("5000.00")
REDUTOR_IRRF_TETO = Decimal("7350.00")
REDUTOR_IRRF_COEF_A = Decimal("978.62")
REDUTOR_IRRF_COEF_B = Decimal("0.133145")

# Desconto simplificado mensal (substitui deduções legais)
DESCONTO_SIMPLIFICADO = Decimal("607.20")

# Fatores de hora extra
FATOR_HE: dict[TipoHoraExtra, Decimal] = {
    TipoHoraExtra.HE_100: Decimal("2.0"),
    TipoHoraExtra.HE_80: Decimal("1.8"),
    TipoHoraExtra.HE_NOTURNA_60: Decimal("1.6"),
    TipoHoraExtra.HE_NOTURNA_80: Decimal("1.8"),
    TipoHoraExtra.ADICIONAL_NOTURNO_30: Decimal("0.3"),
}

# Fator noturno (adicional de 30% sobre hora noturna)
FATOR_NOTURNO = Decimal("1.3")

# Fator adicional de viagem (25% da hora base no exemplo)
FATOR_ADICIONAL_VIAGEM = Decimal("0.25")

D2 = Decimal("0.01")


def arred(valor: Decimal, casas: int = 2) -> Decimal:
    """Arredonda para N casas decimais usando HALF_UP."""
    exp = Decimal(f"1.{'0' * casas}")
    return valor.quantize(exp, rounding=ROUND_HALF_UP)


def hora_base(salario: Decimal) -> Decimal:
    """Valor da hora normal de trabalho."""
    return salario / HORAS_MES


def _horas_decimais(horas: Decimal) -> Decimal:
    """Converte horas no formato decimal (onde .30 = 30 min) para decimal puro."""
    parte_inteira = int(horas)
    fracao = horas - Decimal(str(parte_inteira))
    # A fração está em centésimos de hora (0.25 = 15 min = 0.25h)
    # Mas no nosso modelo, horas é Decimal representando horas com minutos como decimal:
    # 23:25 -> 23.4167 (23 + 25/60)
    return horas


def calc_hora_extra(
    salario: Decimal, rubrica: RubricaHoraExtra
) -> Decimal:
    """Calcula o valor de uma rubrica de hora extra."""
    hb = hora_base(salario)
    horas = _horas_decimais(rubrica.horas)

    if rubrica.tipo == TipoHoraExtra.ADICIONAL_NOTURNO_30:
        # Apenas o adicional de 30% sobre horas noturnas
        return arred(horas * hb * FATOR_HE[rubrica.tipo])
    elif rubrica.tipo in (TipoHoraExtra.HE_NOTURNA_60, TipoHoraExtra.HE_NOTURNA_80):
        # Hora extra noturna: aplica fator HE + fator noturno
        return arred(horas * hb * FATOR_HE[rubrica.tipo] * FATOR_NOTURNO)
    else:
        # Hora extra normal (100% ou 80%)
        return arred(horas * hb * FATOR_HE[rubrica.tipo])


def calc_adicional_viagem(salario: Decimal, viagem: AdicionalViagem) -> Decimal:
    """Calcula adicional de viagem."""
    hb = hora_base(salario)
    horas = _horas_decimais(viagem.horas)
    return arred(horas * hb * FATOR_ADICIONAL_VIAGEM)


def calc_dsr_reflexo(
    mes: int, ano: int, valor_base: Decimal
) -> Decimal:
    """Calcula reflexo DSR sobre um valor base."""
    return arred(Decimal(str(razao_dsr(mes, ano))) * valor_base)


def calc_inss(salario_contribuicao: Decimal) -> Decimal:
    """Calcula INSS pela tabela progressiva 2026."""
    if salario_contribuicao <= Decimal("0"):
        return Decimal("0")

    sc = min(salario_contribuicao, TETO_INSS)
    last = Decimal("0")
    total = Decimal("0")
    for teto, aliquota, _ in INSS_FAIXAS_2026:
        valor_na_faixa = min(sc, teto) - last
        if valor_na_faixa > 0:
            total += valor_na_faixa * aliquota
        last = teto
        if sc <= teto:
            break
    return arred(total)


def _irrf_faixas(regime: str) -> list[tuple[Decimal, Decimal, Decimal]]:
    """Retorna a tabela IRRF conforme o regime."""
    if regime == "2025":
        return IRRF_FAIXAS_2025
    return IRRF_FAIXAS_2026


def calc_irrf_tradicional(base: Decimal, regime: str = "2026") -> Decimal:
    """Calcula IRRF usando a tabela progressiva tradicional (sem redutor 2026)."""
    faixas = _irrf_faixas(regime)
    if base <= faixas[0][0]:
        return Decimal("0")
    for teto, aliquota, deducao in faixas[1:]:
        if base <= teto:
            imposto = base * aliquota - deducao
            return max(Decimal("0"), arred(imposto))
    return Decimal("0")


def calc_irrf(base: Decimal, regime: str = "2026") -> Decimal:
    """Calcula IRRF conforme o regime.

    Regime "2026": tabela 2026 + redutor de isenção até R$ 5.000.
    Regime "2025": tabela antiga (sem redutor).
    """
    if base <= Decimal("0"):
        return Decimal("0")

    imposto_trad = calc_irrf_tradicional(base, regime)

    if regime == "2025":
        return imposto_trad

    # Regime 2026: aplica redutor
    if base <= REDUTOR_IRRF_LIMITE:
        reducao = min(REDUTOR_IRRF_MAX, imposto_trad)
        return max(Decimal("0"), imposto_trad - reducao)
    elif base <= REDUTOR_IRRF_TETO:
        reducao = REDUTOR_IRRF_COEF_A - REDUTOR_IRRF_COEF_B * base
        reducao = max(Decimal("0"), reducao)
        return max(Decimal("0"), arred(imposto_trad - reducao))

    return imposto_trad


def determinar_faixa_irrf(base: Decimal, regime: str = "2026") -> Decimal:
    """Retorna a alíquota da faixa de IRRF aplicável."""
    faixas = _irrf_faixas(regime)
    if base <= faixas[0][0]:
        return Decimal("0")
    for teto, aliquota, _ in faixas[1:]:
        if base <= teto:
            return aliquota * Decimal("100")
    return Decimal("27.5")


def processar_mes(
    funcionario: Funcionario,
    mes_data: MesHolerite,
    dependentes: int = 0,
    regime_irrf: str = "2026",
) -> ResultadoMensal:
    """Processa todos os cálculos de um mês e retorna o resultado."""

    from .calendario import MESES_NOME

    mes = mes_data.mes
    ano = mes_data.ano
    rubricas: list[RubricaCalculada] = []

    # 1. Dias normais (salário base)
    rubricas.append(
        RubricaCalculada(
            codigo="8781",
            descricao="DIAS NORMAIS",
            referencia=str(mes_data.dias_normais),
            vencimento=funcionario.salario_base,
        )
    )

    # 2. Horas extras
    extras_para_dsr: Decimal = Decimal("0")
    adicional_noturno_para_dsr: Decimal = Decimal("0")

    for he in mes_data.horas_extras:
        valor = calc_hora_extra(funcionario.salario_base, he)
        if he.tipo == TipoHoraExtra.ADICIONAL_NOTURNO_30:
            adicional_noturno_para_dsr += valor
        else:
            extras_para_dsr += valor

        codigo, descricao = _codigo_descricao_he(he.tipo)
        rubricas.append(
            RubricaCalculada(
                codigo=codigo,
                descricao=descricao,
                referencia=he.horas_str,
                vencimento=valor,
            )
        )

    # 3. Adicional de viagem
    if mes_data.adicional_viagem:
        valor_viagem = calc_adicional_viagem(
            funcionario.salario_base, mes_data.adicional_viagem
        )
        rubricas.append(
            RubricaCalculada(
                codigo="201",
                descricao="ADICIONAL DE VIAGEM",
                referencia=mes_data.adicional_viagem.horas_str,
                vencimento=valor_viagem,
            )
        )

        # Reflexo DSR do adicional de viagem
        dsr_viagem = calc_dsr_reflexo(mes, ano, valor_viagem)
        rubricas.append(
            RubricaCalculada(
                codigo="202",
                descricao="REFLEXO ADICIONAL DE VIAGEM",
                referencia="0,00",
                vencimento=dsr_viagem,
            )
        )

    # 4. Reflexo DSR das horas extras
    if extras_para_dsr > 0:
        dsr_extras = calc_dsr_reflexo(mes, ano, extras_para_dsr)
        rubricas.append(
            RubricaCalculada(
                codigo="250",
                descricao="REFLEXO EXTRAS DSR",
                referencia="0,00",
                vencimento=dsr_extras,
            )
        )

    # 5. Reflexo DSR adicional noturno (código 8924)
    if adicional_noturno_para_dsr > 0:
        dsr_noturno = calc_dsr_reflexo(mes, ano, adicional_noturno_para_dsr)
        rubricas.append(
            RubricaCalculada(
                codigo="8924",
                descricao="REFLEXO HORAS ADIC. NOTURNO DSR",
                referencia="0:00",
                vencimento=dsr_noturno,
            )
        )

    # 6. Outros vencimentos
    for codigo, descricao, valor in mes_data.outros_vencimentos:
        rubricas.append(
            RubricaCalculada(
                codigo=codigo,
                descricao=descricao,
                vencimento=valor,
            )
        )

    # 7. Total de vencimentos (antes do ajuste ao alvo)
    total_vencimentos = arred(
        sum((r.vencimento for r in rubricas), Decimal("0"))
    )

    # ─── Ajuste de vencimentos ao valor-alvo (antes dos impostos) ───
    total_vencimentos, rubricas = _ajustar_vencimentos(
        funcionario, mes_data, rubricas, total_vencimentos, mes, ano
    )

    # 8. INSS
    base_inss = total_vencimentos  # salário de contribuição = total vencimentos
    inss = calc_inss(base_inss)
    aliq_inss_efetiva = arred(inss / base_inss * Decimal("100"), 2) if base_inss > 0 else Decimal("0")

    rubricas.append(
        RubricaCalculada(
            codigo="998",
            descricao="I.N.S.S.",
            referencia=str(aliq_inss_efetiva).replace(".", ","),
            desconto=inss,
        )
    )

    # 9. Adiantamento salarial
    if mes_data.desconto_adiantamento > 0:
        rubricas.append(
            RubricaCalculada(
                codigo="981",
                descricao="DESC.ADIANT.SALARIAL",
                desconto=mes_data.desconto_adiantamento,
            )
        )

    # 10. Contribuição assistencial
    if mes_data.contribuicao_assistencial is not None:
        rubricas.append(
            RubricaCalculada(
                codigo="209",
                descricao="CONTRIBUICAO ASSISTENCIAL",
                referencia="50,00",
                desconto=mes_data.contribuicao_assistencial,
            )
        )

    # 11. Outros descontos
    for codigo, descricao, valor in mes_data.outros_descontos:
        rubricas.append(
            RubricaCalculada(
                codigo=codigo,
                descricao=descricao,
                desconto=valor,
            )
        )

    # 12. IRRF
    # Base IRRF = total vencimentos - INSS - adiantamento - dependentes
    # (contribuição assistencial NÃO deduz IRRF no padrão Domínio Folha)
    base_irrf = (
        total_vencimentos
        - inss
        - mes_data.desconto_adiantamento
        - (Decimal(str(dependentes)) * DEDUCAO_DEPENDENTE)
    )
    base_irrf = max(Decimal("0"), base_irrf)

    if mes_data.irrf_override is not None:
        irrf = mes_data.irrf_override
    else:
        irrf = calc_irrf(base_irrf, regime_irrf)
    faixa = determinar_faixa_irrf(base_irrf, regime_irrf)

    rubricas.append(
        RubricaCalculada(
            codigo="999",
            descricao="IMPOSTO DE RENDA",
            referencia=str(faixa).replace(".", ","),
            desconto=irrf,
        )
    )

    # 13. Totais
    total_descontos = arred(
        sum((r.desconto for r in rubricas), Decimal("0"))
    )
    valor_liquido = total_vencimentos - total_descontos

    # 14. FGTS (8% sobre base FGTS = total vencimentos)
    base_fgts = total_vencimentos
    fgts_mes = arred(base_fgts * FGTS_ALIQUOTA)

    return ResultadoMensal(
        mes=mes,
        ano=ano,
        nome_mes=f"{MESES_NOME.get(mes, str(mes))} de {ano}",
        rubricas=rubricas,
        total_vencimentos=total_vencimentos,
        total_descontos=total_descontos,
        valor_liquido=valor_liquido,
        salario_base=funcionario.salario_base,
        sal_contr_inss=base_inss,
        base_calc_fgts=base_fgts,
        fgts_mes=fgts_mes,
        base_calc_irrf=base_irrf,
        faixa_irrf=faixa,
        dependentes_irrf=dependentes,
    )


def _codigo_descricao_he(tipo: TipoHoraExtra) -> tuple[str, str]:
    """Mapeia tipo de hora extra para código e descrição."""
    mapa = {
        TipoHoraExtra.HE_100: ("200", "HORAS EXTRAS 100%"),
        TipoHoraExtra.HE_80: ("204", "HORAS EXTRAS 80%"),
        TipoHoraExtra.HE_NOTURNA_60: ("205", "HORAS EXTRAS NOTURNA 60%"),
        TipoHoraExtra.HE_NOTURNA_80: ("206", "HORAS EXTRAS NOTURNA 80%"),
        TipoHoraExtra.ADICIONAL_NOTURNO_30: ("207", "ADICIONAL NOTURNO 30%"),
    }
    return mapa[tipo]


# ---------------------------------------------------------------------------
# Ajuste de vencimentos para valor-alvo
# ---------------------------------------------------------------------------

_DSR_EXTRAS_CODE = "250"
_DSR_VIAGEM_CODE = "202"
_DSR_NOTURNO_CODE = "8924"
_VIAGEM_CODE = "201"
_EXTRAS_CODES = frozenset({"200", "204", "205", "206"})
_NOTURNO_CODES = frozenset({"207"})


def _horas_para_str(horas: Decimal) -> str:
    """Converte horas decimais para string HH:MM."""
    if horas <= 0:
        return "0:00"
    abs_h = abs(horas)
    h = int(abs_h)
    m = round(float(abs_h - h) * 60)
    if m == 60:
        h += 1
        m = 0
    sign = "-" if horas < 0 else ""
    return f"{sign}{h}:{m:02d}"


def _factor_he_by_code(code: str) -> Decimal:
    """Return the hourly multiplication factor for a given HE code."""
    if code == "200":
        return FATOR_HE[TipoHoraExtra.HE_100]
    elif code == "204":
        return FATOR_HE[TipoHoraExtra.HE_80]
    elif code == "205":
        return FATOR_HE[TipoHoraExtra.HE_NOTURNA_60] * FATOR_NOTURNO
    elif code == "206":
        return FATOR_HE[TipoHoraExtra.HE_NOTURNA_80] * FATOR_NOTURNO
    elif code == "207":
        return FATOR_HE[TipoHoraExtra.ADICIONAL_NOTURNO_30]
    elif code == "201":
        return FATOR_ADICIONAL_VIAGEM
    return Decimal("0")


def _dsr_and_codes_for(code: str) -> tuple[str, frozenset[str]]:
    """Return (dsr_code, set_of_category_codes) for a rubric code."""
    if code == _VIAGEM_CODE:
        return (_DSR_VIAGEM_CODE, frozenset({code}))
    elif code in _EXTRAS_CODES:
        return (_DSR_EXTRAS_CODE, _EXTRAS_CODES)
    elif code in _NOTURNO_CODES:
        return (_DSR_NOTURNO_CODE, _NOTURNO_CODES)
    return ("", frozenset())


def _escolher_sequencia_ajuste(
    ajuste: str, rub_map: dict[str, int], mes_data: MesHolerite
) -> list[str]:
    """Retorna lista ordenada de códigos de rubrica a tentar ajustar."""
    if ajuste == "outros_vencimentos":
        return []

    if ajuste != "auto":
        mapa_nome = {
            "adicional_viagem": _VIAGEM_CODE,
            "100": "200",
            "80": "204",
            "noturna_60": "205",
            "noturna_80": "206",
            "adicional_noturno_30": "207",
        }
        code = mapa_nome.get(ajuste, ajuste)
        if code in rub_map:
            return [code]
        return []

    # "auto": preferência — viagem > HE_80 > HE_100 > demais HE existentes
    result: list[str] = []
    if _VIAGEM_CODE in rub_map:
        result.append(_VIAGEM_CODE)
    for code in ["204", "200", "205", "206", "207"]:
        if code in rub_map and code not in result:
            result.append(code)
    return result


def _recalc_dsr_category(
    rubricas: list[RubricaCalculada],
    category_codes: frozenset[str],
    dsr_code: str,
    mes: int,
    ano: int,
) -> None:
    """Recalcula e atualiza (ou cria) a rubrica de DSR para uma categoria."""
    cat_sum = sum(
        r.vencimento for r in rubricas if r.codigo in category_codes
    )
    dsr_val = calc_dsr_reflexo(mes, ano, cat_sum)

    # Procura rubrica DSR existente
    for r in rubricas:
        if r.codigo == dsr_code:
            r.vencimento = dsr_val
            return

    # Cria nova rubrica DSR se valor > 0
    if dsr_val > 0:
        descr_map = {
            _DSR_EXTRAS_CODE: "REFLEXO EXTRAS DSR",
            _DSR_VIAGEM_CODE: "REFLEXO ADICIONAL DE VIAGEM",
            _DSR_NOTURNO_CODE: "REFLEXO HORAS ADIC. NOTURNO DSR",
        }
        rubricas.append(
            RubricaCalculada(
                codigo=dsr_code,
                descricao=descr_map.get(dsr_code, ""),
                referencia="0,00",
                vencimento=dsr_val,
            )
        )


def _ajustar_vencimentos(
    funcionario: Funcionario,
    mes_data: MesHolerite,
    rubricas: list[RubricaCalculada],
    total_atual: Decimal,
    mes: int,
    ano: int,
) -> tuple[Decimal, list[RubricaCalculada]]:
    """Ajusta total de vencimentos para atingir o valor-alvo, se definido."""
    target = mes_data.total_vencimentos_alvo
    if target is None:
        return total_atual, rubricas

    tolerancia = mes_data.tolerancia_vencimentos
    gap = target - total_atual
    if abs(gap) <= tolerancia:
        return total_atual, rubricas

    hb = hora_base(funcionario.salario_base)
    dsr_ratio = Decimal(str(razao_dsr(mes, ano)))

    rub_map = {r.codigo: i for i, r in enumerate(rubricas)}

    sequencia = _escolher_sequencia_ajuste(
        mes_data.rubrica_ajuste, rub_map, mes_data
    )

    for code in sequencia:
        # Reconstroi mapa (pode ter mudado com criação de DSR)
        rub_map = {r.codigo: i for i, r in enumerate(rubricas)}
        current = arred(sum(r.vencimento for r in rubricas))
        gap = target - current
        if abs(gap) <= tolerancia:
            return current, rubricas

        if code not in rub_map:
            continue

        idx = rub_map[code]
        old_val = rubricas[idx].vencimento
        factor = _factor_he_by_code(code)
        if factor == 0 or hb == 0:
            continue

        dsr_code, cat_codes = _dsr_and_codes_for(code)

        # delta_v * (1 + dsr_ratio) = gap  =>  delta_v = gap / (1 + dsr_ratio)
        delta_v = gap / (Decimal("1") + dsr_ratio)
        new_val_raw = old_val + delta_v

        # Não permitir valor negativo
        clamped = False
        if new_val_raw < 0:
            new_val_raw = Decimal("0")
            clamped = True

        new_hours = new_val_raw / (hb * factor)

        rubricas[idx].vencimento = arred(new_val_raw)
        rubricas[idx].referencia = _horas_para_str(new_hours)

        # Recalcular DSR da categoria
        _recalc_dsr_category(rubricas, cat_codes, dsr_code, mes, ano)

        if clamped:
            # Pode sobrar gap — próxima iteração trata
            continue

    # Pós-loop: verifica se precisa de residual
    current = arred(sum(r.vencimento for r in rubricas))
    gap = target - current
    if abs(gap) > tolerancia:
        residual = arred(gap)
        # Insere depois do último vencimento (antes do primeiro desconto)
        insert_at = 0
        for i, r in enumerate(rubricas):
            if r.desconto > 0:
                insert_at = i
                break
        else:
            insert_at = len(rubricas)

        rubricas.insert(
            insert_at,
            RubricaCalculada(
                codigo="9999",
                descricao="AJUSTE DE VENCIMENTOS",
                referencia="",
                vencimento=residual,
            ),
        )
        current = arred(current + residual)

    return current, rubricas
