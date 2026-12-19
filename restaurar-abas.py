#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ===========================================================================
# Restaurar Abas
# Autor: Ápio Carniello e Silva
# Empresa: Marion
# Descrição: Lista e reabre abas fechadas dos navegadores instalados.
# ===========================================================================
"""
Restaurar Abas — lista e reabre abas fechadas dos navegadores instalados.

Autor: Ápio Carniello e Silva — Marion

Somente biblioteca padrão do Python. Lê (sem modificar) os arquivos de
sessão salvos pelos navegadores Chrome, Edge, Brave, Opera e Firefox,
mostra as abas encontradas e permite reabrir as selecionadas.

Uso:
    python restaurar-abas.py            -> abre a janela (GUI)
    python restaurar-abas.py --listar   -> modo console (diagnóstico)

Privacidade: tudo é lido localmente; nada sai do computador.
"""

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

__version__ = "1.0.1"
__author__ = "Ápio Carniello e Silva"
__company__ = "Marion"

# ---------------------------------------------------------------------------
# Modelo de dados
# ---------------------------------------------------------------------------

TIPO_FECHADA = "Fechada"
TIPO_ABERTA = "Aberta"
TIPO_SESSAO = "Sessão salva"

URLS_INTERNAS = ("chrome://", "edge://", "brave://", "opera://",
                 "about:", "chrome-extension://", "devtools://",
                 "view-source:", "moz-extension://", "resource://")


@dataclass
class Aba:
    navegador: str
    titulo: str
    url: str
    tipo: str
    perfil: str = ""
    fechada_em: str = ""

    @property
    def interna(self) -> bool:
        return self.url.startswith(URLS_INTERNAS)


# ---------------------------------------------------------------------------
# LZ4 (bloco) em Python puro — descompressor
# ---------------------------------------------------------------------------

def lz4_descomprimir_bloco(dados: bytes, tamanho_esperado: int = 0) -> bytes:
    """Descomprime um bloco LZ4 (formato de bloco, sem frame)."""
    saida = bytearray()
    pos = 0
    total = len(dados)
    while pos < total:
        token = dados[pos]
        pos += 1
        # literais
        tam_lit = token >> 4
        if tam_lit == 15:
            while True:
                if pos >= total:
                    break
                extra = dados[pos]
                pos += 1
                tam_lit += extra
                if extra != 255:
                    break
        saida += dados[pos:pos + tam_lit]
        pos += tam_lit
        if pos >= total:
            break  # última sequência: só literais
        # cópia (match)
        if pos + 2 > total:
            break
        desloc = dados[pos] | (dados[pos + 1] << 8)
        pos += 2
        if desloc == 0:
            raise ValueError("deslocamento LZ4 inválido (0)")
        tam_match = token & 0x0F
        if tam_match == 15:
            while True:
                if pos >= total:
                    break
                extra = dados[pos]
                pos += 1
                tam_match += extra
                if extra != 255:
                    break
        tam_match += 4
        inicio = len(saida) - desloc
        if inicio < 0:
            raise ValueError("deslocamento LZ4 fora do buffer")
        for i in range(tam_match):
            saida.append(saida[inicio + i])
    if tamanho_esperado and len(saida) != tamanho_esperado:
        # Não é fatal: devolvemos o que foi descomprimido.
        pass
    return bytes(saida)


def ler_mozlz4(caminho: Path) -> bytes:
    """Lê um arquivo .jsonlz4 do Firefox e devolve o JSON descomprimido."""
    bruto = caminho.read_bytes()
    if len(bruto) < 12 or not bruto.startswith(b"mozLz40\x00"):
        raise ValueError("cabeçalho mozLz4 não reconhecido")
    tamanho = struct.unpack_from("<I", bruto, 8)[0]
    return lz4_descomprimir_bloco(bruto[12:], tamanho)


# ---------------------------------------------------------------------------
# Parser Firefox (sessionstore)
# ---------------------------------------------------------------------------

def _aba_firefox(entrada: dict, navegador: str, tipo: str,
                 perfil: str, fechada_em: str = "") -> Aba | None:
    entradas = entrada.get("entries") or []
    if not entradas:
        return None
    ultima = entradas[-1]
    url = (ultima.get("url") or "").strip()
    if not url:
        return None
    titulo = (entrada.get("title") or ultima.get("title") or url).strip()
    return Aba(navegador=navegador, titulo=titulo, url=url, tipo=tipo,
               perfil=perfil, fechada_em=fechada_em)


def _formatar_data_ms(valor) -> str:
    try:
        from datetime import datetime
        return datetime.fromtimestamp(int(valor) / 1000).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return ""


def parsear_firefox_json(dados: dict, perfil: str) -> list[Aba]:
    abas: list[Aba] = []
    for janela in dados.get("windows", []):
        for aba in janela.get("tabs", []):
            a = _aba_firefox(aba, "Firefox", TIPO_ABERTA, perfil)
            if a:
                abas.append(a)
        for aba in janela.get("_closedTabs", []):
            a = _aba_firefox(aba.get("state", aba), "Firefox", TIPO_FECHADA,
                             perfil, _formatar_data_ms(aba.get("closedAt")))
            if a:
                abas.append(a)
    for janela in dados.get("_closedWindows", []):
        fechada = _formatar_data_ms(janela.get("closedAt"))
        for aba in janela.get("tabs", []):
            a = _aba_firefox(aba, "Firefox", TIPO_FECHADA, perfil, fechada)
            if a:
                abas.append(a)
        for aba in janela.get("_closedTabs", []):
            a = _aba_firefox(aba.get("state", aba), "Firefox", TIPO_FECHADA,
                             perfil, _formatar_data_ms(aba.get("closedAt")))
            if a:
                abas.append(a)
    return abas


def ler_firefox(perfil_dir: Path) -> tuple[list[Aba], list[str]]:
    abas: list[Aba] = []
    avisos: list[str] = []
    perfil = perfil_dir.name
    alvos = [
        (perfil_dir / "sessionstore.jsonlz4", None),
        (perfil_dir / "sessionstore-backups" / "recovery.jsonlz4", TIPO_SESSAO),
        (perfil_dir / "sessionstore-backups" / "previous.jsonlz4", TIPO_SESSAO),
    ]
    for caminho, tipo_forcado in alvos:
        if not caminho.exists():
            continue
        try:
            copia = copiar_para_temp(caminho)
            dados = json.loads(ler_mozlz4(copia).decode("utf-8", "replace"))
            encontradas = parsear_firefox_json(dados, perfil)
            if tipo_forcado:
                for a in encontradas:
                    if a.tipo == TIPO_ABERTA:
                        a.tipo = tipo_forcado
            abas.extend(encontradas)
        except Exception as exc:  # arquivo ilegível/corrompido
            avisos.append(f"Firefox ({perfil}): não consegui ler "
                          f"{caminho.name} ({exc}).")
    return abas, avisos


# ---------------------------------------------------------------------------
# Parser Chromium (SNSS)
# ---------------------------------------------------------------------------

def _ler_int32(dados: bytes, pos: int) -> tuple[int, int]:
    return struct.unpack_from("<i", dados, pos)[0], pos + 4


def _parsear_update_tab_navigation(conteudo: bytes):
    """Extrai (tab_id, index, url, titulo) de um comando 3 do SNSS."""
    if len(conteudo) < 12:
        return None
    tab_id, pos = _ler_int32(conteudo, 0)
    index, pos = _ler_int32(conteudo, pos)
    tam_url, pos = _ler_int32(conteudo, pos)
    if tam_url < 0 or tam_url > 100000 or pos + tam_url > len(conteudo):
        return None
    url = conteudo[pos:pos + tam_url].decode("utf-8", "replace").strip()
    pos += tam_url
    titulo = ""
    # O título vem logo depois da URL; no formato real (Pickle) há
    # alinhamento de 4 bytes a partir do início do pickle (offset 8).
    candidatos = []
    alinhado = 8 + ((pos - 8 + 3) // 4) * 4
    if alinhado != pos:
        candidatos.append(alinhado)
    candidatos.append(pos)
    for inicio in candidatos:
        try:
            if inicio + 4 > len(conteudo):
                continue
            n_chars, p = _ler_int32(conteudo, inicio)
            if n_chars < 0 or n_chars > 10000 or p + n_chars * 2 > len(conteudo):
                continue
            texto = conteudo[p:p + n_chars * 2].decode("utf-16-le", "replace")
            if texto and all(c.isprintable() or c in " \t" for c in texto):
                titulo = texto.strip()
                break
            if n_chars == 0:
                titulo = ""
                break
        except Exception:
            continue
    return tab_id, index, url, titulo


def _comandos_snss(dados: bytes):
    """Itera comandos do SNSS aceitando os dois enquadramentos conhecidos.

    Enquadramento real do Chromium: tamanho uint16, id uint8, conteúdo.
    Enquadramento alternativo: id uint16, tamanho uint16, conteúdo.
    Detecta pelo primeiro comando plausível.
    """
    pos = 8  # assinatura (4) + versão (4)
    if len(dados) < pos + 3:
        return
    # tenta enquadramento real: size uint16, id uint8
    tam0 = struct.unpack_from("<H", dados, pos)[0]
    id0 = dados[pos + 2]
    real = 1 <= tam0 <= len(dados) - pos - 2 and id0 <= 30
    if real:
        while pos + 3 <= len(dados):
            tam = struct.unpack_from("<H", dados, pos)[0]
            cmd_id = dados[pos + 2]
            conteudo = dados[pos + 3:pos + 2 + tam]
            if tam < 1 or len(conteudo) < tam - 1:
                break
            yield cmd_id, conteudo
            pos += 2 + tam
    else:
        while pos + 4 <= len(dados):
            cmd_id, tam = struct.unpack_from("<HH", dados, pos)
            conteudo = dados[pos + 4:pos + 4 + tam]
            if len(conteudo) < tam:
                break
            yield cmd_id, conteudo
            pos += 4 + tam


def parsear_snss(caminho: Path, navegador: str, perfil: str,
                 tipo: str) -> list[Aba]:
    dados = caminho.read_bytes()
    if len(dados) < 8 or dados[:4] != b"SNSS":
        raise ValueError("assinatura SNSS não encontrada")
    por_aba: dict[int, tuple[int, str, str]] = {}
    for cmd_id, conteudo in _comandos_snss(dados):
        if cmd_id != 3:  # UpdateTabNavigation
            continue
        try:
            resultado = _parsear_update_tab_navigation(conteudo)
        except Exception:
            resultado = None
        if not resultado:
            continue
        tab_id, index, url, titulo = resultado
        if not url:
            continue
        atual = por_aba.get(tab_id)
        if atual is None or index >= atual[0]:
            por_aba[tab_id] = (index, url, titulo)
    abas = []
    for _tab_id, (_idx, url, titulo) in por_aba.items():
        abas.append(Aba(navegador=navegador, titulo=titulo or url, url=url,
                        tipo=tipo, perfil=perfil))
    return abas


# ---------------------------------------------------------------------------
# Detecção de navegadores e leitura segura
# ---------------------------------------------------------------------------

_tempdir: Path | None = None


def copiar_para_temp(origem: Path) -> Path:
    """Copia o arquivo para uma pasta temporária antes de ler.

    O navegador pode manter os arquivos originais travados; nunca
    modificamos os arquivos do navegador.
    """
    global _tempdir
    if _tempdir is None:
        _tempdir = Path(tempfile.mkdtemp(prefix="restaurar-abas-"))
    destino = _tempdir / (origem.parent.name + "_" + origem.name)
    try:
        shutil.copy2(origem, destino)
        return destino
    except Exception:
        return origem  # tenta ler direto


NAVEGADORES_CHROMIUM = [
    ("Chrome", Path("Google/Chrome/User Data"),
     [r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
      r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
      r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"]),
    ("Edge", Path("Microsoft/Edge/User Data"),
     [r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
      r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"]),
    ("Brave", Path("BraveSoftware/Brave-Browser/User Data"),
     [r"%ProgramFiles%\BraveSoftware\Brave-Browser\Application\brave.exe",
      r"%ProgramFiles(x86)%\BraveSoftware\Brave-Browser\Application\brave.exe",
      r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"]),
    ("Opera", Path("Opera Software/Opera Stable"),
     [r"%LOCALAPPDATA%\Programs\Opera\opera.exe",
      r"%ProgramFiles%\Opera\opera.exe"]),
]

EXE_FIREFOX = [r"%ProgramFiles%\Mozilla Firefox\firefox.exe",
               r"%ProgramFiles(x86)%\Mozilla Firefox\firefox.exe"]


def bases() -> tuple[Path, Path]:
    """(LOCALAPPDATA, APPDATA), com sobrescrita para testes."""
    local = os.environ.get("RESTAURAR_ABAS_LOCALAPPDATA") or \
        os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData/Local")
    roaming = os.environ.get("RESTAURAR_ABAS_APPDATA") or \
        os.environ.get("APPDATA") or str(Path.home() / "AppData/Roaming")
    return Path(local), Path(roaming)


def _perfis_chromium(user_data: Path) -> list[Path]:
    perfis = []
    if (user_data / "Sessions").exists():
        perfis.append(user_data)  # ex.: Opera Stable
    if user_data.exists():
        for item in sorted(user_data.iterdir()):
            if item.is_dir() and (item.name == "Default" or
                                  item.name.startswith("Profile ")):
                perfis.append(item)
    return perfis


def coletar_abas() -> tuple[list[Aba], list[str]]:
    """Lê todos os navegadores encontrados. Devolve (abas, avisos)."""
    local, roaming = bases()
    abas: list[Aba] = []
    avisos: list[str] = []

    for nome, rel, _exes in NAVEGADORES_CHROMIUM:
        user_data = local / rel
        if not user_data.exists():
            avisos.append(f"{nome}: não encontrado neste computador.")
            continue
        achou = 0
        for perfil in _perfis_chromium(user_data):
            sessoes = perfil / "Sessions"
            if not sessoes.exists():
                continue
            for arquivo in sorted(sessoes.iterdir()):
                if not arquivo.is_file():
                    continue
                if arquivo.name.startswith("Tabs_"):
                    tipo = TIPO_FECHADA
                elif arquivo.name.startswith("Session_"):
                    tipo = TIPO_ABERTA
                else:
                    continue
                try:
                    copia = copiar_para_temp(arquivo)
                    encontradas = parsear_snss(copia, nome, perfil.name, tipo)
                    abas.extend(encontradas)
                    achou += len(encontradas)
                except Exception as exc:
                    avisos.append(f"{nome} ({perfil.name}): não consegui ler "
                                  f"{arquivo.name} ({exc}).")
        if achou == 0:
            avisos.append(f"{nome}: nenhuma aba encontrada nas sessões salvas.")

    perfis_ff = roaming / "Mozilla/Firefox/Profiles"
    if not perfis_ff.exists():
        avisos.append("Firefox: não encontrado neste computador.")
    else:
        achou = 0
        for perfil in sorted(perfis_ff.glob("*.default*")):
            encontradas, av = ler_firefox(perfil)
            abas.extend(encontradas)
            avisos.extend(av)
            achou += len(encontradas)
        if achou == 0:
            avisos.append("Firefox: nenhuma aba encontrada nas sessões salvas.")

    # remove duplicatas exatas (mesmo navegador+url+tipo), mantendo a 1ª
    vistos = set()
    unicas = []
    for a in abas:
        chave = (a.navegador, a.url, a.tipo)
        if chave in vistos:
            continue
        vistos.add(chave)
        unicas.append(a)
    return unicas, avisos


# ---------------------------------------------------------------------------
# Localizar executável e reabrir
# ---------------------------------------------------------------------------

def _expandir(caminho: str) -> Path:
    return Path(os.path.expandvars(caminho))


def localizar_exe(navegador: str) -> str | None:
    candidatos: list[str] = []
    if navegador == "Firefox":
        candidatos = EXE_FIREFOX
    else:
        for nome, _rel, exes in NAVEGADORES_CHROMIUM:
            if nome == navegador:
                candidatos = exes
    for cand in candidatos:
        p = _expandir(cand)
        if p.exists():
            return str(p)
    # tenta o registro do Windows (App Paths)
    try:
        import winreg
        nomes_exe = {"Chrome": "chrome.exe", "Edge": "msedge.exe",
                     "Brave": "brave.exe", "Opera": "opera.exe",
                     "Firefox": "firefox.exe"}
        exe = nomes_exe.get(navegador)
        if exe:
            chave = (r"SOFTWARE\Microsoft\Windows\CurrentVersion"
                     r"\App Paths" + "\\" + exe)
            for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(raiz, chave) as k:
                        valor, _ = winreg.QueryValueEx(k, None)
                        if valor and Path(valor).exists():
                            return valor
                except OSError:
                    continue
    except ImportError:
        pass
    return None


def reabrir(abas: list[Aba]) -> tuple[int, list[str]]:
    """Abre as URLs no navegador correspondente. Devolve (n, erros)."""
    por_navegador: dict[str, list[str]] = {}
    for a in abas:
        por_navegador.setdefault(a.navegador, []).append(a.url)
    abertas = 0
    erros: list[str] = []
    for navegador, urls in por_navegador.items():
        exe = localizar_exe(navegador)
        if not exe:
            erros.append(f"Não encontrei o executável do {navegador}.")
            continue
        try:
            subprocess.Popen([exe] + urls)
            abertas += len(urls)
        except Exception as exc:
            erros.append(f"Falha ao abrir o {navegador}: {exc}")
    return abertas, erros


# ---------------------------------------------------------------------------
# Exportar HTML
# ---------------------------------------------------------------------------

def exportar_html(abas: list[Aba], destino: Path) -> None:
    import html as html_mod
    from datetime import datetime
    linhas = []
    for a in abas:
        linhas.append(
            f'<li>[{html_mod.escape(a.navegador)} · {html_mod.escape(a.tipo)}] '
            f'<a href="{html_mod.escape(a.url, quote=True)}">'
            f'{html_mod.escape(a.titulo)}</a></li>')
    conteudo = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head><meta charset="utf-8">
<title>Abas restauradas — Restaurar Abas</title></head>
<body>
<h1>Abas encontradas pelo Restaurar Abas</h1>
<p>Exportado em {datetime.now().strftime('%d/%m/%Y %H:%M')} — {len(abas)} aba(s).</p>
<ul>
{chr(10).join(linhas)}
</ul>
</body>
</html>
"""
    destino.write_text(conteudo, encoding="utf-8")


# ---------------------------------------------------------------------------
# Modo console
# ---------------------------------------------------------------------------

def modo_listar(mostrar_internas: bool) -> int:
    abas, avisos = coletar_abas()
    visiveis = [a for a in abas if mostrar_internas or not a.interna]
    print(f"Restaurar Abas — {len(visiveis)} aba(s) encontrada(s)"
          f" ({len(abas) - len(visiveis)} interna(s) ocultada(s))")
    print("-" * 70)
    for a in visiveis:
        extra = f" (fechada em {a.fechada_em})" if a.fechada_em else ""
        print(f"[{a.navegador} · {a.tipo}] {a.titulo}{extra}")
        print(f"    {a.url}")
    if avisos:
        print("-" * 70)
        for av in avisos:
            print("•", av)
    return 0


# ---------------------------------------------------------------------------
# GUI (Tkinter)
# ---------------------------------------------------------------------------

def modo_gui() -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    janela = tk.Tk()
    janela.title(f"Restaurar Abas — v{__version__}")
    janela.geometry("980x560")
    janela.minsize(720, 420)

    estado = {"abas": [], "avisos": []}

    topo = ttk.Frame(janela, padding=8)
    topo.pack(fill="x")
    ttk.Label(topo, text="Filtrar:").pack(side="left")
    filtro_var = tk.StringVar()
    filtro = ttk.Entry(topo, textvariable=filtro_var, width=40)
    filtro.pack(side="left", padx=6)
    mostrar_internas = tk.BooleanVar(value=False)
    ttk.Checkbutton(topo, text="Mostrar páginas internas",
                    variable=mostrar_internas).pack(side="left", padx=6)
    contagem = ttk.Label(topo, text="")
    contagem.pack(side="right")

    colunas = ("navegador", "titulo", "url", "tipo")
    arvore = ttk.Treeview(janela, columns=colunas, show="headings",
                          selectmode="extended")
    arvore.heading("navegador", text="Navegador")
    arvore.heading("titulo", text="Título")
    arvore.heading("url", text="URL")
    arvore.heading("tipo", text="Tipo")
    arvore.column("navegador", width=110, stretch=False)
    arvore.column("titulo", width=330)
    arvore.column("url", width=400)
    arvore.column("tipo", width=120, stretch=False)
    rolagem = ttk.Scrollbar(janela, orient="vertical", command=arvore.yview)
    arvore.configure(yscrollcommand=rolagem.set)
    arvore.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=4)
    rolagem.pack(side="left", fill="y", pady=4)

    rodape = ttk.Frame(janela, padding=8)
    rodape.pack(fill="x", side="bottom")

    def abas_visiveis() -> list[Aba]:
        texto = filtro_var.get().strip().lower()
        resultado = []
        for a in estado["abas"]:
            if a.interna and not mostrar_internas.get():
                continue
            if texto and texto not in a.titulo.lower() \
                    and texto not in a.url.lower():
                continue
            resultado.append(a)
        return resultado

    def redesenhar():
        arvore.delete(*arvore.get_children())
        visiveis = abas_visiveis()
        for i, a in enumerate(visiveis):
            arvore.insert("", "end", iid=str(i),
                          values=(a.navegador, a.titulo, a.url, a.tipo))
        estado["visiveis"] = visiveis
        fechadas = sum(1 for a in visiveis if a.tipo == TIPO_FECHADA)
        contagem.config(text=f"{len(visiveis)} aba(s) · {fechadas} fechada(s)")

    def atualizar():
        estado["abas"], estado["avisos"] = coletar_abas()
        redesenhar()
        if estado["avisos"]:
            messagebox.showinfo("Restaurar Abas",
                                "\n".join(estado["avisos"]))

    def selecionadas() -> list[Aba]:
        visiveis = estado.get("visiveis", [])
        return [visiveis[int(i)] for i in arvore.selection()
                if int(i) < len(visiveis)]

    def ao_reabrir():
        sel = selecionadas()
        if not sel:
            messagebox.showwarning("Restaurar Abas",
                                   "Selecione ao menos uma aba na lista "
                                   "(clique; Ctrl+clique para várias).")
            return
        abertas, erros = reabrir(sel)
        if abertas:
            messagebox.showinfo("Restaurar Abas",
                                f"{abertas} aba(s) reaberta(s).")
        if erros:
            messagebox.showerror("Restaurar Abas", "\n".join(erros))

    def ao_exportar():
        sel = selecionadas() or estado.get("visiveis", [])
        if not sel:
            messagebox.showwarning("Restaurar Abas",
                                   "Nenhuma aba para exportar.")
            return
        destino = filedialog.asksaveasfilename(
            title="Exportar abas para HTML",
            defaultextension=".html",
            filetypes=[("Página HTML", "*.html")],
            initialfile="abas-restauradas.html")
        if destino:
            exportar_html(sel, Path(destino))
            messagebox.showinfo("Restaurar Abas",
                                f"Exportado para:\n{destino}")

    botoes = [
        ("Reabrir selecionadas", ao_reabrir),
        ("Marcar todas", lambda: arvore.selection_set(arvore.get_children())),
        ("Desmarcar", lambda: arvore.selection_remove(arvore.get_children())),
        ("Exportar para HTML", ao_exportar),
        ("Atualizar lista", atualizar),
    ]
    for texto, comando in botoes:
        ttk.Button(rodape, text=texto, command=comando).pack(side="left", padx=4)

    filtro_var.trace_add("write", lambda *_: redesenhar())
    mostrar_internas.trace_add("write", lambda *_: redesenhar())
    arvore.bind("<Double-1>", lambda _e: ao_reabrir())

    atualizar()
    janela.mainloop()
    return 0


# ---------------------------------------------------------------------------
# Entrada
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Restaurar Abas — lista e reabre abas fechadas.")
    parser.add_argument("--listar", action="store_true",
                        help="modo console: apenas lista as abas encontradas")
    parser.add_argument("--mostrar-internas", action="store_true",
                        help="inclui páginas internas (chrome://, about:...)")
    parser.add_argument("--pasta-teste", metavar="DIR",
                        help="pasta com subpastas localappdata/ e appdata/ "
                             "para teste (sobrescreve as pastas reais)")
    args = parser.parse_args(argv)

    if args.pasta_teste:
        base = Path(args.pasta_teste)
        os.environ["RESTAURAR_ABAS_LOCALAPPDATA"] = str(base / "localappdata")
        os.environ["RESTAURAR_ABAS_APPDATA"] = str(base / "appdata")

    if args.listar:
        return modo_listar(args.mostrar_internas)
    return modo_gui()


# Restaurar Abas — Ápio Carniello e Silva (Marion)
if __name__ == "__main__":
    sys.exit(main())
