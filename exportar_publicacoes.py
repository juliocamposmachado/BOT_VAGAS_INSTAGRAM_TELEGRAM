
import csv
import json
import argparse
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

CAMPOS = [
    "id",
    "perfil",
    "data",
    "legenda",
    "post_url",
    "image_url",
    "tipo"
]


def carregar_dados(arquivo):
    caminho = Path(arquivo)

    if not caminho.exists():
        raise FileNotFoundError(
            f"Arquivo de entrada não encontrado: {arquivo}"
        )

    if caminho.suffix.lower() == ".json":
        with caminho.open("r", encoding="utf-8") as f:
            dados = json.load(f)

        if isinstance(dados, dict):
            dados = dados.get("data", [])

    elif caminho.suffix.lower() == ".csv":
        with caminho.open(
            "r", encoding="utf-8-sig", newline=""
        ) as f:
            dados = list(csv.DictReader(f))

    else:
        raise ValueError("Utilize um arquivo JSON ou CSV.")

    if not isinstance(dados, list):
        raise ValueError("A entrada precisa conter uma lista de publicações.")

    return dados


def normalizar_dados(dados):
    resultado = []
    identificadores = set()

    for item in dados:
        if not isinstance(item, dict):
            continue

        registro = {
            campo: item.get(campo, "")
            for campo in CAMPOS
        }

        registro = {
            campo: "" if valor is None else str(valor)
            for campo, valor in registro.items()
        }

        chave = (
            registro["post_url"].strip()
            or registro["id"].strip()
        )

        if not chave or chave in identificadores:
            continue

        identificadores.add(chave)
        resultado.append(registro)

    return resultado


def gerar_csv(dados, arquivo):
    with open(
        arquivo,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        escritor = csv.DictWriter(
            f,
            fieldnames=CAMPOS,
            delimiter=";"
        )

        escritor.writeheader()
        escritor.writerows(dados)

    print(f"CSV criado: {arquivo}")


def gerar_excel(dados, arquivo):
    wb = Workbook()
    ws = wb.active
    ws.title = "Publicacoes"

    ws.append(CAMPOS)

    for celula in ws[1]:
        celula.font = Font(
            bold=True,
            color="FFFFFF"
        )
        celula.fill = PatternFill(
            fill_type="solid",
            fgColor="263B5A"
        )
        celula.alignment = Alignment(
            vertical="center"
        )

    for registro in dados:
        ws.append([
            registro[campo]
            for campo in CAMPOS
        ])

    # Links clicáveis
    for linha in range(2, ws.max_row + 1):
        for coluna in (5, 6):
            celula = ws.cell(linha, coluna)

            if celula.value.startswith(("https://", "http://")):
                celula.hyperlink = celula.value
                celula.font = Font(
                    color="0563C1",
                    underline="single"
                )

    larguras = {
        "A": 22,
        "B": 30,
        "C": 16,
        "D": 65,
        "E": 48,
        "F": 55,
        "G": 18
    }

    for coluna, largura in larguras.items():
        ws.column_dimensions[coluna].width = largura

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    wb.save(arquivo)
    print(f"Excel criado: {arquivo}")


def main():
    parser = argparse.ArgumentParser(
        description="Exportador de publicações para CSV e Excel"
    )

    parser.add_argument(
        "--entrada",
        default="publicacoes.json",
        help="Arquivo JSON ou CSV de entrada"
    )

    args = parser.parse_args()

    try:
        dados = carregar_dados(args.entrada)
        dados = normalizar_dados(dados)

        gerar_csv(
            dados,
            "relatorio_publicacoes.csv"
        )

        gerar_excel(
            dados,
            "relatorio_publicacoes.xlsx"
        )

        print("\nPROCESSAMENTO CONCLUIDO")
        print(f"Publicações exportadas: {len(dados)}")
        print("Duplicidades removidas pelo ID ou link.")

    except Exception as erro:
        print(f"\nERRO: {erro}")


if __name__ == "__main__":
    main()
