"""Cálculo de calendário: feriados brasileiros, dias úteis e razão DSR."""

from __future__ import annotations

import calendar
from datetime import date


# Feriados nacionais fixos (mês, dia)
FERIADOS_FIXOS: dict[tuple[int, int], str] = {
    (1, 1): "Confraternização Universal",
    (4, 21): "Tiradentes",
    (5, 1): "Dia do Trabalho",
    (9, 7): "Independência do Brasil",
    (10, 12): "Nossa Senhora Aparecida",
    (11, 2): "Finados",
    (11, 15): "Proclamação da República",
    (12, 25): "Natal",
}


def _pascoa(ano: int) -> date:
    """Calcula a data da Páscoa pelo algoritmo de Meeus/Jones/Butcher."""
    a = ano % 19
    b = ano // 100
    c = ano % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = ((h + l_ - 7 * m + 114) % 31) + 1
    return date(ano, month, day)


def _feriados_moveis(ano: int) -> list[tuple[date, str]]:
    """Retorna feriados móveis (baseados na Páscoa) para um ano."""
    pascoa = _pascoa(ano)
    from datetime import timedelta

    return [
        (pascoa - timedelta(days=47), "Carnaval (terça-feira)"),
        (pascoa - timedelta(days=48), "Carnaval (segunda-feira)"),
        (pascoa - timedelta(days=2), "Sexta-feira Santa"),
        (pascoa + timedelta(days=60), "Corpus Christi"),
    ]


def feriados_no_mes(mes: int, ano: int) -> list[date]:
    """Retorna lista de datas de feriados nacionais em um mês."""
    resultado: list[date] = []
    for (m, d), _nome in FERIADOS_FIXOS.items():
        if m == mes:
            resultado.append(date(ano, m, d))
    for dt, _nome in _feriados_moveis(ano):
        if dt.month == mes:
            resultado.append(dt)
    return sorted(set(resultado))


def domingos_no_mes(mes: int, ano: int) -> list[date]:
    """Retorna lista de domingos em um mês."""
    resultado: list[date] = []
    cal = calendar.Calendar()
    for semana in cal.monthdays2calendar(ano, mes):
        for dia, dia_semana in semana:
            if dia != 0 and dia_semana == 6:  # 6 = domingo
                resultado.append(date(ano, mes, dia))
    return resultado


def dias_dsr_no_mes(mes: int, ano: int) -> int:
    """Número de dias de DSR (domingos + feriados) no mês."""
    domingos_set = set(domingos_no_mes(mes, ano))
    feriados_set = set(feriados_no_mes(mes, ano))
    return len(domingos_set | feriados_set)


def dias_uteis_no_mes(mes: int, ano: int) -> int:
    """Número de dias úteis (total - DSR) no mês."""
    total = calendar.monthrange(ano, mes)[1]
    return total - dias_dsr_no_mes(mes, ano)


def razao_dsr(mes: int, ano: int) -> float:
    """Razão DSR = dias_dsr / dias_uteis."""
    dsr = dias_dsr_no_mes(mes, ano)
    uteis = dias_uteis_no_mes(mes, ano)
    if uteis == 0:
        return 0.0
    # Usar alta precisão: Decimal seria ideal, mas float é suficiente
    # pois os cálculos de holerite usam arredondamento a 2 casas
    return dsr / uteis


MESES_NOME: dict[int, str] = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}
