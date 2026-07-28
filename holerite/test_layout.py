from src.holerite.layout import gerar_pdf
from src.holerite.modelos import ResultadoMensal, Rubrica
from decimal import Decimal

resultados = [
    ResultadoMensal(
        mes=3, ano=2026, nome_mes="Março de 2026",
        salario_base=Decimal("4591.80"),
        sal_contr_inss=Decimal("7741.22"),
        base_calc_fgts=Decimal("7741.22"),
        fgts_mes=Decimal("619.29"),
        base_calc_irrf=Decimal("4829.64"),
        faixa_irrf=Decimal("27.50"),
        rubricas=[
            Rubrica(codigo="8781", descricao="DIAS NORMAIS", referencia="30", vencimento=Decimal("4591.80"), desconto=Decimal("0")),
            Rubrica(codigo="200", descricao="HORAS EXTRAS 100%", referencia="31:00", vencimento=Decimal("1294.05"), desconto=Decimal("0")),
            Rubrica(codigo="998", descricao="I.N.S.S.", referencia="11,44", vencimento=Decimal("0"), desconto=Decimal("885.27")),
        ],
        total_vencimentos=Decimal("7741.22"),
        total_descontos=Decimal("2948.94"),
        valor_liquido=Decimal("4792.28")
    )
]

gerar_pdf(resultados, "test_output.pdf")
