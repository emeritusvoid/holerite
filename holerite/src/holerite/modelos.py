"""Modelos de dados para o holerite."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class TipoHoraExtra(str, Enum):
    HE_100 = "100"
    HE_80 = "80"
    HE_NOTURNA_60 = "noturna_60"
    HE_NOTURNA_80 = "noturna_80"
    ADICIONAL_NOTURNO_30 = "adicional_noturno_30"


class Empresa(BaseModel):
    nome: str
    cnpj: str
    cc: str = ""  # centro de custo


class Funcionario(BaseModel):
    codigo: int
    nome: str
    cargo: str
    cbo: str
    departamento: int
    filial: int
    admissao: date
    salario_base: Decimal
    tipo: str = "Mensalista"  # Mensalista, Horista, etc.


class RubricaHoraExtra(BaseModel):
    tipo: TipoHoraExtra
    horas: Decimal  # formato decimal: 31.00 = 31:00, 23.4167 = 23:25
    horas_str: str = ""  # formato "HH:MM" para exibição, ex: "31:00"


class AdicionalViagem(BaseModel):
    horas: Decimal
    horas_str: str = ""


class MesHolerite(BaseModel):
    """Dados variáveis de um mês específico."""

    mes: int  # 1-12
    ano: int
    dias_normais: int = 30
    horas_extras: list[RubricaHoraExtra] = Field(default_factory=list)
    adicional_viagem: Optional[AdicionalViagem] = None
    desconto_adiantamento: Decimal = Decimal("0")
    contribuicao_assistencial: Optional[Decimal] = None
    irrf_override: Optional[Decimal] = None  # Força valor de IRRF
    outros_vencimentos: list[tuple[str, str, Decimal]] = Field(
        default_factory=list
    )  # (código, descrição, valor)
    outros_descontos: list[tuple[str, str, Decimal]] = Field(
        default_factory=list
    )  # (código, descrição, valor)

    # Ajuste de vencimentos para atingir valor-alvo
    total_vencimentos_alvo: Optional[Decimal] = None
    tolerancia_vencimentos: Decimal = Decimal("100.00")
    rubrica_ajuste: str = "auto"


class Configuracao(BaseModel):
    """Configuração global do gerador."""

    empresa: Empresa
    funcionario: Funcionario
    dependentes_irrf: int = 0
    regime_irrf: str = "2026"  # "2026" (padrão oficial) ou "2025" (tabela antiga)
    meses: list[MesHolerite]
    output: str = "output/holerites.pdf"


class RubricaCalculada(BaseModel):
    """Uma rubrica após cálculo."""

    codigo: str
    descricao: str
    referencia: str = ""
    vencimento: Decimal = Decimal("0")
    desconto: Decimal = Decimal("0")


class ResultadoMensal(BaseModel):
    """Resultado completo de um mês."""

    mes: int
    ano: int
    nome_mes: str
    rubricas: list[RubricaCalculada]
    total_vencimentos: Decimal
    total_descontos: Decimal
    valor_liquido: Decimal
    salario_base: Decimal
    sal_contr_inss: Decimal
    base_calc_fgts: Decimal
    fgts_mes: Decimal
    base_calc_irrf: Decimal
    faixa_irrf: Decimal
    dependentes_irrf: int = 0
