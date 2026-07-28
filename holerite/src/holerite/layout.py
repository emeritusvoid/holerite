"""Geração de PDF com layout Domínio Folha — duas vias por página, baseado no Figma."""

from __future__ import annotations

import os
import re
import xml.etree.ElementTree as ET
from decimal import Decimal

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from .modelos import ResultadoMensal

# Dimensões A4
PAGE_W, PAGE_H = A4  # ~595.27 x 841.89 pts

# Fontes
FONT_DATA = "Courier"
FONT_LABEL = "Helvetica"


def _fmt(valor: Decimal) -> str:
    """Formata valor monetário: 1.234,56."""
    if valor == 0:
        return ""
    s = f"{valor:,.2f}"
    # Troca formato US -> BR
    s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return s


def _fmt_num(valor: Decimal) -> str:
    """Formata número sem moeda: 30,00."""
    if valor == 0:
        return ""
    s = f"{valor:,.2f}"
    s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return s


def _desenhar_seta(c: canvas.Canvas, x: float, y: float, svg_path_file: str = "assets/arrow-right.svg") -> None:
    """Lê o path do SVG e desenha no canvas."""
    if not os.path.exists(svg_path_file):
        return
        
    try:
        tree = ET.parse(svg_path_file)
        root = tree.getroot()
        path_str = ""
        for elem in root.iter():
            if elem.tag.endswith('path'):
                path_str = elem.attrib.get('d', '')
                if path_str:
                    break
                    
        if not path_str:
            return
            
        tokens = re.findall(r'[A-Za-z]|-?\d*\.?\d+', path_str)
        
        p = c.beginPath()
        i = 0
        curr_x, curr_y = 0.0, 0.0
        
        while i < len(tokens):
            cmd = tokens[i]
            if cmd.isalpha():
                i += 1
                if cmd == 'M':
                    curr_x = float(tokens[i])
                    curr_y = float(tokens[i+1])
                    p.moveTo(x + curr_x, y - curr_y)
                    i += 2
                elif cmd == 'L':
                    curr_x = float(tokens[i])
                    curr_y = float(tokens[i+1])
                    p.lineTo(x + curr_x, y - curr_y)
                    i += 2
                elif cmd == 'H':
                    curr_x = float(tokens[i])
                    p.lineTo(x + curr_x, y - curr_y)
                    i += 1
                elif cmd == 'V':
                    curr_y = float(tokens[i])
                    p.lineTo(x + curr_x, y - curr_y)
                    i += 1
                elif cmd == 'Z':
                    p.close()
            else:
                pass
                
        c.drawPath(p, fill=1, stroke=0)
    except Exception:
        pass


def _desenhar_via(c: canvas.Canvas, resultado: ResultadoMensal, y_top: float) -> None:
    """Desenha uma via completa do holerite baseada no frame Figma."""
    c.setLineWidth(0.72)
    c.setStrokeColorRGB(0, 0, 0)
    
    # Coordenadas X das colunas (Figma)
    x0 = 14.6
    x1 = 47.36
    x2 = 283.64
    x3 = 366.68
    x4 = 449.24
    x5 = 529.76
    
    # 1. Header + Employee Outer Box
    y_header_bottom = y_top - 72.84
    c.rect(x0, y_header_bottom, x5 - x0, 72.84)
    c.line(x0, y_top - 36.78, x5, y_top - 36.78)
    
    # Header texts
    c.setFont(FONT_LABEL, 9)
    c.drawString(x0 + 5.5, y_top - 14, "BUON LAVORO LTDA")
    
    c.setFont(FONT_LABEL, 7.5)
    c.drawString(x0 + 5.5, y_top - 26, "CNPJ:   63.698.200/0001-80")
    
    c.drawString(x0 + 251.2, y_top - 14, "CC: RESIDÊNCIA")
    c.drawRightString(x0 + 342.4, y_top - 26, "Mensalista")
    
    c.setFont(FONT_LABEL, 9)
    c.drawRightString(x5 - 5.5, y_top - 14, "Folha Mensal")
    c.drawRightString(x5 - 5.5, y_top - 26, resultado.nome_mes)
    
    # Employee texts
    y_emp = y_top - 36.78
    c.setFont(FONT_LABEL, 4.56)
    c.drawString(x0 + 17.6, y_emp - 8, "Código")
    c.setFont(FONT_DATA, 9)
    c.drawCentredString(x0 + 25, y_emp - 20, "1")
    
    c.setFont(FONT_LABEL, 4.56)
    c.drawString(x0 + 50.6, y_emp - 8, "Nome do Funcionário")
    c.drawCentredString(x0 + 232.0, y_emp - 8, "CBO")
    
    c.setFont(FONT_DATA, 9)
    c.drawString(x0 + 50.6, y_emp - 20, "DENIVALDA MANGUEIRA DA SILVA")
    c.drawString(x0 + 50.6, y_emp - 30, "GOVERNANTA DE RESIDENCIA")
    c.drawCentredString(x0 + 232.0, y_emp - 20, "513105")
    
    c.setFont(FONT_LABEL, 4.56)
    c.drawRightString(x5 - 85, y_emp - 8, "Admissão:")
    c.setFont(FONT_DATA, 9)
    c.drawRightString(x5 - 45, y_emp - 20, "10/04/2025")
    
    c.setFont(FONT_LABEL, 4.56)
    c.drawCentredString(x5 - 66.7, y_emp - 8, "Departamento")
    c.drawCentredString(x5 - 16.6, y_emp - 8, "Filial")
    c.setFont(FONT_DATA, 9)
    c.drawCentredString(x5 - 66.7, y_emp - 20, "1")
    c.drawCentredString(x5 - 16.6, y_emp - 20, "1")
    
    # 2. Table Block
    y_table_top = y_header_bottom - 2.88
    y_table_bottom = y_table_top - 282.46
    c.rect(x0, y_table_bottom, x5 - x0, 282.46)
    
    # Table header line
    y_th_bottom = y_table_top - 10.22
    c.line(x0, y_th_bottom, x5, y_th_bottom)
    
    # Table column lines: only through rubric rows, not through bases.
    y_totals_top = y_table_top - 203.82
    c.line(x0, y_totals_top, x5, y_totals_top)
    
    c.line(x1, y_totals_top, x1, y_table_top)
    c.line(x2, y_totals_top, x2, y_table_top)
    c.line(x3, y_totals_top, x3, y_table_top)
    c.line(x4, y_totals_top, x4, y_table_top)
    
    # Table Headers
    c.setFont(FONT_LABEL, 7.2)
    c.drawCentredString((x0+x1)/2, y_table_top - 7.5, "Código")
    c.drawCentredString((x1+x2)/2, y_table_top - 7.5, "Descrição")
    c.drawCentredString((x2+x3)/2, y_table_top - 7.5, "Referência")
    c.drawCentredString((x3+x4)/2, y_table_top - 7.5, "Vencimentos")
    c.drawCentredString((x4+x5)/2, y_table_top - 7.5, "Descontos")
    
    # Table Rows
    y_row = y_th_bottom - 10
    c.setFont(FONT_DATA, 9)
    for rub in resultado.rubricas:
        venc = _fmt(rub.vencimento)
        desc = _fmt(rub.desconto)
        ref = rub.referencia
        
        c.drawRightString(x1 - 2, y_row, rub.codigo)
        c.drawString(x1 + 4.8, y_row, rub.descricao)
        c.drawRightString(x3 - 2, y_row, ref)
        c.drawRightString(x4 - 2.4, y_row, venc)
        c.drawRightString(x5 - 3, y_row, desc)
        
        y_row -= 10
        
    # Totals Area
    y_totals_mid = y_totals_top - 31.99
    y_totals_bottom = y_totals_top - 53.87
    # Totals are exactly two columns: Vencimentos and Descontos.
    # The liquid-value separator only spans those two columns.
    c.line(x3, y_totals_mid, x5, y_totals_mid)
    c.line(x3, y_totals_bottom, x3, y_totals_top)
    c.line(x4, y_totals_bottom, x4, y_totals_top)
    
    c.setFont(FONT_LABEL, 4.56)
    c.drawCentredString((x3+x4)/2, y_totals_top - 10, "Total de Vencimentos")
    c.drawCentredString((x4+x5)/2, y_totals_top - 10, "Total de Descontos")
    
    c.setFont(FONT_DATA, 9)
    c.drawRightString(x4 - 3.2, y_totals_top - 24, _fmt(resultado.total_vencimentos))
    c.drawRightString(x5 - 3.2, y_totals_top - 24, _fmt(resultado.total_descontos))
    
    c.setFont(FONT_LABEL, 4.56)
    c.drawString(x3 + 4, y_totals_mid - 12, "Valor Líquido")
    
    # Seta SVG
    _desenhar_seta(c, 407.96, y_totals_top - 34.35)
    
    c.setFont(FONT_DATA, 9)
    c.drawRightString(x5 - 3.2, y_totals_mid - 16, _fmt(resultado.valor_liquido))
    
    # Bases Area
    y_bases_top = y_totals_bottom
    c.line(x0, y_bases_top, x5, y_bases_top)
    
    labels = [
        "Salário Base",
        "Sal. Contr. INSS",
        "Base Cálc. FGTS",
        "F.G.T.S do Mês",
        "Base Cálc. IRRF",
        "Faixa IRRF",
    ]
    valores = [
        _fmt(resultado.salario_base),
        _fmt(resultado.sal_contr_inss),
        _fmt(resultado.base_calc_fgts),
        _fmt(resultado.fgts_mes),
        _fmt(resultado.base_calc_irrf),
        _fmt_num(resultado.faixa_irrf).replace(",", "."),
    ]
    
    x_centers = [67.0, 157.8, 248.6, 339.4, 429.4, 504.2]
    
    for i, (label, valor) in enumerate(zip(labels, valores)):
        c.setFont(FONT_LABEL, 4.56)
        c.drawCentredString(x_centers[i], y_bases_top - 8, label)
        c.setFont(FONT_DATA, 9)
        c.drawCentredString(x_centers[i], y_bases_top - 18, valor)
        
    # 3. Right Vertical Strip
    x_strip = 533.61
    w_strip = 45.43
    h_strip = 357.6
    y_strip_bottom = y_top - h_strip
    c.rect(x_strip, y_strip_bottom, w_strip, h_strip)
    
    c.saveState()
    c.translate(x_strip, y_strip_bottom)
    c.rotate(90)
    
    c.setFont(FONT_LABEL, 6.5)
    c.drawString(10, -12, "Declaro ter recebido a importância líquida discriminada neste recibo.")
    
    c.drawString(90, -35, "Assinatura do Funcionário")
    c.line(50, -25, 230, -25)
    
    c.drawString(270, -35, "Data")
    c.drawString(260, -25, "____/____/_______")
    
    c.restoreState()


def gerar_pdf(resultados: list[ResultadoMensal], output_path: str) -> str:
    """Gera o PDF completo com 2 vias por página para cada mês."""
    c = canvas.Canvas(output_path, pagesize=A4)

    for resultado in resultados:
        # Via superior (Figma Y=36.78)
        _desenhar_via(c, resultado, 841.89 - 36.78)

        # Via inferior (Figma Y=427.68)
        _desenhar_via(c, resultado, 841.89 - 427.68)

        c.showPage()

    c.save()
    return output_path
