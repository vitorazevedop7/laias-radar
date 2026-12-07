"""Serve as telas (o build do frontend) pela própria API, no servidor.

Em produção há um só endereço: /api/... é a API e o resto são as telas. Quando STATIC_DIR aponta para o
`frontend/dist` (a imagem Docker faz isso), arquivos que existem lá são servidos como estão e qualquer
outro caminho devolve o index.html (o React cuida da navegação). Em desenvolvimento, STATIC_DIR fica
vazio e o Vite serve as telas.
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def mount_frontend(app: FastAPI, static_dir: str) -> None:
    if not static_dir:
        return
    root = Path(static_dir).resolve()
    index = root / "index.html"
    if not index.is_file():
        raise RuntimeError(f"STATIC_DIR={static_dir!r} não tem index.html (rode o build do frontend).")

    # Arquivos com hash no nome: podem ficar no cache do navegador para sempre.
    app.mount("/assets", StaticFiles(directory=root / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Rota da API não encontrada.")
        file = (root / path).resolve()
        if path and file.is_file() and file.is_relative_to(root):
            return FileResponse(file)
        # index.html nunca fica em cache: uma versão nova aparece no próximo carregamento.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
