"""Builds the scenario workbook. Inputs, calculation and data stay in separate sheets, and every result is a formula."""

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

from analysis.data import ROOT

OUT = ROOT / "excel" / "cenarios-seguros.xlsx"
RAMOS = {"Auto": "Automóvel", "Group life and credit life": "Vida em grupo e prestamista", "Property": "Patrimonial", "Credit and surety": "Crédito e garantia", "Rural": "Rural",
         "Individual life": "Vida individual", "Housing": "Habitacional", "Cargo": "Transportes", "Liability": "Responsabilidade civil", "Other": "Outros"}
INPUT = PatternFill("solid", fgColor="FFF2CC")
HEAD = PatternFill("solid", fgColor="1F3864")
BOLD, WHITE = Font(bold=True), Font(bold=True, color="FFFFFF")
MI, PCT = '#,##0.0', '0.0%'


def base() -> pd.DataFrame:
    d = pd.read_csv(ROOT / "results/insurers.csv")
    out = pd.DataFrame({"Ramo": d.line.map(RAMOS), "Seguradora": d.insurer, "Prêmio emitido": d.premium / 1e6, "Prêmio ganho": d.earned / 1e6, "Sinistros": d.claims / 1e6, "Comissão": d.commission / 1e6})
    out = out.round(3)
    out.insert(0, "Chave", out.Ramo + "|" + out.Seguradora)
    return out


def header(ws, row: int, values: list[str], col: int = 1) -> None:
    for i, v in enumerate(values):
        c = ws.cell(row, col + i, v)
        c.fill, c.font, c.alignment = HEAD, WHITE, Alignment(wrap_text=True, vertical="center")


def build() -> Workbook:
    data = base()
    n = len(data) + 1
    wb = Workbook()

    ws = wb.active
    ws.title = "Premissas"
    ws["A1"], ws["A1"].font = "Cenários de resultado por seguradora", Font(bold=True, size=16)
    ws["A2"] = "Mude só as células amarelas. Valores em R$ milhões, 12 meses até outubro de 2026. Fonte: SUSEP, base completa do SES."
    header(ws, 4, ["Premissa", "Valor", "O que significa"])
    rows = [("Ramo", "Automóvel", "Escolha na lista"), ("Seguradora", "Mapfre", "Escolha na lista; precisa atuar no ramo escolhido"),
            ("Aumento da sinistralidade (p.p.)", 3, "Pontos somados à sinistralidade atual, antes de mexer no preço"), ("Mudança na comissão (p.p.)", 0, "Negativo reduz a comissão paga"),
            ("Reajuste de preço", 0, "Aumento médio do prêmio na renovação"), ("Perda de clientes", 0, "Parte da carteira que sai por causa do reajuste")]
    for i, (a, b, c) in enumerate(rows, 5):
        ws.cell(i, 1, a), ws.cell(i, 2, b), ws.cell(i, 3, c)
        ws.cell(i, 2).fill = INPUT
    ws["B9"].number_format = ws["B10"].number_format = PCT
    ws["A13"], ws["A13"].font = "Resultado = prêmio ganho − sinistros − comissão. Fica de fora: resseguro, despesa administrativa, resultado financeiro e impostos.", Font(italic=True)

    lists = wb.create_sheet("Listas")
    for i, r in enumerate(sorted(data.Ramo.unique()), 1):
        lists.cell(i, 1, r)
    names = sorted(data.Seguradora.unique())
    for i, r in enumerate(names, 1):
        lists.cell(i, 2, r)
    lists.sheet_state = "hidden"
    for cell, ref in (("B5", f"=Listas!$A$1:$A${data.Ramo.nunique()}"), ("B6", f"=Listas!$B$1:$B${len(names)}")):
        dv = DataValidation(type="list", formula1=ref, showErrorMessage=True)
        ws.add_data_validation(dv)
        dv.add(cell)
    limits = DataValidation(type="decimal", operator="between", formula1="-0.9", formula2="0.9", showErrorMessage=True, error="Use um percentual entre -90% e 90%")
    ws.add_data_validation(limits)
    limits.add("B9:B10")

    sc = wb.create_sheet("Cenário")
    sc["A1"], sc["A1"].font = '="Resultado de "&Premissas!B6&" em "&Premissas!B5', Font(bold=True, size=14)
    header(sc, 3, ["R$ milhões", "Hoje", "Cenário", "Diferença", "Diferença %"])

    def look(column: str) -> str:
        return f'_xlfn.XLOOKUP(Premissas!$B$5&"|"&Premissas!$B$6,Base!$A$2:$A${n},Base!${column}$2:${column}${n},"não atua no ramo")'

    sc["A4"], sc["B4"], sc["C4"] = "Prêmio ganho", f"={look('E')}", "=B4*(1+Premissas!B9)*(1-Premissas!B10)"
    sc["A5"], sc["B5"], sc["C5"] = "Sinistros", f"={look('F')}", "=(B5/B4+Premissas!B7/100)*B4*(1-Premissas!B10)"
    sc["A6"], sc["B6"], sc["C6"] = "Comissão", f"={look('G')}", "=(B6/B4+Premissas!B8/100)*C4"
    sc["A7"], sc["B7"], sc["C7"] = "Resultado", "=B4-B5-B6", "=C4-C5-C6"
    sc["A8"], sc["B8"], sc["C8"] = "Sinistralidade", "=B5/B4", "=C5/C4"
    sc["A9"], sc["B9"], sc["C9"] = "Comissão sobre o prêmio", "=B6/B4", "=C6/C4"
    for r in range(4, 8):
        sc[f"D{r}"], sc[f"E{r}"] = f"=C{r}-B{r}", f"=IFERROR(D{r}/ABS(B{r}),0)"
        for c in "BCD":
            sc[f"{c}{r}"].number_format = MI
        sc[f"E{r}"].number_format = PCT
    for r in (8, 9):
        sc[f"B{r}"].number_format = sc[f"C{r}"].number_format = PCT
    for c in "ABCDE":
        sc[f"{c}7"].font = BOLD
    sc["A11"], sc["B11"] = "Reajuste que anula o aumento da sinistralidade", "=(Premissas!B7/100)/(1-B9)"
    sc["B11"].number_format = PCT
    sc["C11"] = "Sem perder clientes e com a comissão atual"
    sc["A13"], sc["A13"].font = "Resultado por sinistralidade (linhas, p.p. a mais) e reajuste (colunas), com a perda de clientes e a comissão das premissas", BOLD
    header(sc, 14, ["p.p. / reajuste"])
    for j, price in enumerate((0, 0.02, 0.04, 0.06, 0.08), 2):
        c = sc.cell(14, j, price)
        c.number_format, c.fill, c.font = "0%", HEAD, WHITE
    for i, pp in enumerate((0, 1, 2, 3, 4, 5, 6), 15):
        sc.cell(i, 1, pp)
        for j in range(2, 7):
            col = get_column_letter(j)
            earned = f"$B$4*(1+{col}$14)*(1-Premissas!$B$10)"
            sc.cell(i, j, f"={earned}*(1-$B$9-Premissas!$B$8/100)-($B$8+$A{i}/100)*$B$4*(1-Premissas!$B$10)").number_format = MI
    sc.conditional_formatting.add("B15:F21", CellIsRule(operator="lessThan", formula=["$B$7"], fill=PatternFill("solid", bgColor="F8CBAD")))
    sc["A22"] = "Laranja: abaixo do resultado de hoje."

    cp = wb.create_sheet("Comparação auto")
    cp["A1"], cp["A1"].font = '="Automóvel: efeito de "&Premissas!B7&" p.p. a mais de sinistralidade em cada seguradora"', Font(bold=True, size=14)
    header(cp, 3, ["Seguradora", "Prêmio ganho", "Sinistralidade", "Comissão", "Resultado hoje", "Perda no cenário", "Perda %"])
    auto = data[data.Ramo == "Automóvel"].head(8)
    for i, name in enumerate(auto.Seguradora, 4):
        def at(column: str, row: int = i) -> str:
            return f'_xlfn.XLOOKUP("Automóvel|"&$A{row},Base!$A$2:$A${n},Base!${column}$2:${column}${n})'
        cp.cell(i, 1, name)
        for j, (formula, form) in enumerate([(f"={at('E')}", MI), (f"={at('F')}/B{i}", PCT), (f"={at('G')}/B{i}", PCT), (f"=B{i}*(1-C{i}-D{i})", MI), (f"=-B{i}*Premissas!$B$7/100", MI), (f"=F{i}/ABS(E{i})", PCT)], 2):
            cp.cell(i, j, formula).number_format = form

    bs = wb.create_sheet("Base")
    bs.append(list(data.columns))
    for r in data.itertuples(index=False):
        bs.append(list(r))
    table = Table(displayName="Base", ref=f"A1:{get_column_letter(len(data.columns))}{n}")
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    bs.add_table(table)
    for row in bs.iter_rows(min_row=2, min_col=4, max_col=7):
        for c in row:
            c.number_format = MI
    for sheet, widths in ((ws, (36, 24, 70)), (sc, (46, 16, 16, 16, 14, 14)), (cp, (28, 16, 16, 14, 16, 18, 12)), (bs, (48, 30, 42, 16, 16, 16, 16))):
        for i, w in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(i)].width = w
    bs.freeze_panes = "A2"
    return wb


def main() -> None:
    build().save(OUT)
    print(f"{OUT.name} written; run excel/finish.ps1 on Windows to calculate it and add the pivot table")


if __name__ == "__main__":
    main()
