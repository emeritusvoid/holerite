"""Servidor local de preview do holerite."""

from __future__ import annotations

import argparse
import os
import sys
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote


def _as_project_path(path: str | Path) -> Path:
    p = Path(path)
    if p.is_absolute():
        return p
    return Path.cwd() / p


def _url_path(path: Path, root: Path) -> str:
    rel = path.resolve().relative_to(root.resolve())
    return quote(str(rel).replace(os.sep, "/"))


def _gerar_pdf(arquivo: str, output: str | None) -> Path:
    from .calculos import processar_mes
    from .cli import _carregar_dados, _parse_dados
    from .layout import gerar_pdf

    raw = _carregar_dados(arquivo)
    config = _parse_dados(raw)

    resultados = [
        processar_mes(
            config.funcionario,
            config_mes,
            config.dependentes_irrf,
            config.regime_irrf,
        )
        for config_mes in config.meses
    ]

    output_path = _as_project_path(output or config.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    gerar_pdf(resultados, str(output_path))
    return output_path


def _criar_preview_html(pdf_path: Path, root: Path) -> Path:
    preview_path = root / "output" / "preview.html"
    preview_path.parent.mkdir(parents=True, exist_ok=True)

    pdf_url = _url_path(pdf_path, root)
    example_path = root / "layout_example" / "example.html"
    example_url = _url_path(example_path, root) if example_path.exists() else ""

    example_link = ""
    if example_url:
        example_link = (
            f'<a class="button secondary" href="/{example_url}" target="_blank">'
            "Abrir layout_example"
            "</a>"
        )

    preview_path.write_text(
        f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Preview do Holerite</title>
  <style>
    body {{
      margin: 0;
      font-family: Arial, Helvetica, sans-serif;
      background: #f3f4f6;
      color: #111827;
    }}
    header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 14px 18px;
      background: #ffffff;
      border-bottom: 1px solid #d1d5db;
      position: sticky;
      top: 0;
      z-index: 1;
    }}
    h1 {{
      margin: 0;
      font-size: 16px;
      font-weight: 700;
    }}
    .actions {{
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .button {{
      display: inline-block;
      padding: 8px 12px;
      border-radius: 6px;
      background: #111827;
      color: #ffffff;
      text-decoration: none;
      font-size: 13px;
      line-height: 1;
    }}
    .button.secondary {{ background: #4b5563; }}
    main {{
      height: calc(100vh - 57px);
      padding: 16px;
      box-sizing: border-box;
    }}
    iframe {{
      width: 100%;
      height: 100%;
      border: 1px solid #d1d5db;
      border-radius: 8px;
      background: #ffffff;
    }}
  </style>
</head>
<body>
  <header>
    <h1>Preview do Holerite</h1>
    <div class="actions">
      <a class="button" href="/{pdf_url}" target="_blank">Abrir PDF</a>
      {example_link}
    </div>
  </header>
  <main>
    <iframe src="/{pdf_url}" title="PDF do holerite"></iframe>
  </main>
</body>
</html>
""",
        encoding="utf-8",
    )
    return preview_path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Abre uma página local de preview do holerite")
    parser.add_argument(
        "arquivo",
        nargs="?",
        default="input/dados.yaml",
        help="Arquivo YAML/JSON com dados (padrão: input/dados.yaml)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Caminho de saída do PDF (padrão: valor do YAML)",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host local (padrão: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Porta local (padrão: 8000)")
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Não abre o navegador automaticamente",
    )
    parser.add_argument(
        "--no-generate",
        action="store_true",
        help="Não regenera o PDF antes de abrir o preview",
    )
    args = parser.parse_args(argv)

    root = Path.cwd()
    try:
        if args.no_generate:
            from .cli import _carregar_dados, _parse_dados

            raw = _carregar_dados(args.arquivo)
            config = _parse_dados(raw)
            pdf_path = _as_project_path(args.output or config.output)
        else:
            pdf_path = _gerar_pdf(args.arquivo, args.output)

        preview_path = _criar_preview_html(pdf_path, root)
    except Exception as exc:
        print(f"Erro ao preparar preview: {exc}", file=sys.stderr)
        sys.exit(1)

    preview_url = f"http://{args.host}:{args.port}/{_url_path(preview_path, root)}"

    handler = lambda *h_args, **h_kwargs: SimpleHTTPRequestHandler(  # noqa: E731
        *h_args, directory=str(root), **h_kwargs
    )
    server = ThreadingHTTPServer((args.host, args.port), handler)

    print(f"PDF gerado: {pdf_path}")
    print(f"Preview local: {preview_url}")
    print("Pressione Ctrl+C para encerrar o servidor.")

    if not args.no_open:
        webbrowser.open(preview_url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
