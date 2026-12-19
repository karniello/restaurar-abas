# Restaurar Abas 🔖

[![Release](https://img.shields.io/github/v/release/karniello/restaurar-abas)](https://github.com/karniello/restaurar-abas/releases)
![Python](https://img.shields.io/badge/Python-3.x-blue)
![Windows](https://img.shields.io/badge/Windows-10%2F11-0078D6)
![Sem dependências](https://img.shields.io/badge/depend%C3%AAncias-nenhuma-green)

Programa para Windows que lista as **abas fechadas** (e as abertas) dos seus
navegadores e permite reabrir as que você escolher — mesmo depois de fechar
o navegador, travar ou reiniciar o computador.

## ✨ O que ele faz

- Detecta automaticamente os navegadores instalados e seus perfis
- Lista as abas encontradas com **título, endereço, navegador e tipo**
  (fechada, aberta ou de sessão salva)
- Filtro por texto para achar uma aba no meio de centenas
- **Reabre as abas selecionadas** direto no navegador de origem
- **Exporta a lista para HTML** (página de favoritos clicável)
- Modo de diagnóstico no terminal: `python restaurar-abas.py --listar`

## 🌐 Navegadores suportados

| Navegador | O que é lido |
|---|---|
| Google Chrome | Arquivos de sessão `Session_*` e `Tabs_*` de cada perfil |
| Microsoft Edge | Idem |
| Brave | Idem |
| Opera | Idem |
| Mozilla Firefox | `sessionstore.jsonlz4` e backups de sessão (abas e janelas fechadas, com data) |

## 🚀 Como usar

1. Instale o [Python 3](https://www.python.org/downloads/) (se ainda não
   tiver) — durante a instalação, marque **"Add python.exe to PATH"**.
2. Baixe o ZIP na [release mais recente](https://github.com/karniello/restaurar-abas/releases),
   extraia numa pasta e dê dois cliques em **`RestaurarAbas.bat`**.
3. Na janela que abre, selecione as abas que quer recuperar
   (**Ctrl+clique** para várias, ou o botão **Marcar todas**) e clique em
   **Reabrir selecionadas**.

## 🔒 Privacidade

Tudo acontece **localmente, no seu computador**:

- O programa só **lê** os arquivos de sessão dos navegadores (copia para
  uma pasta temporária antes de ler, para não interferir com o navegador
  aberto). Nada é modificado.
- Nenhum dado é enviado para a internet. Sem servidor, sem conta, sem
  telemetria.
- Só biblioteca padrão do Python — nada para instalar além do Python.

## ⚠️ O que ele consegue (e o que não consegue) recuperar

O Restaurar Abas lê as **sessões que o próprio navegador salvou** no disco:

- ✅ Abas fechadas recentemente e abas da sessão atual
- ❌ Abas de sessões muito antigas ou já descartadas pelo navegador
  (limpeza de dados, várias sessões depois) — o navegador não guarda mais
  essa informação
- ❌ Abas de janelas anônimas/privadas (nunca são salvas)

**Dica rápida:** dentro do navegador, `Ctrl+Shift+T` reabre a última aba
fechada. O Restaurar Abas é para quando o navegador já foi fechado, travou,
ou você quer ver a lista completa e escolher o que reabrir.

## 🛠️ Como funciona (para curiosos)

- **Chromium (Chrome/Edge/Brave/Opera):** parser do formato binário SNSS
  dos arquivos de sessão, extraindo o comando `UpdateTabNavigation`
  (URL + título por aba, mantendo a navegação mais recente de cada aba).
- **Firefox:** descompressor LZ4 implementado em Python puro para ler o
  formato `mozLz4` do `sessionstore.jsonlz4`, incluindo `_closedTabs` e
  `_closedWindows`.

## ✍️ Autor

**Ápio Carniello e Silva — Marion**

## 📝 Histórico de versões

- **v1.0.1** (19/12/2026) — Marcas de autoria no código e na documentação.
  Sem alteração funcional.
- **v1.0** — Primeira versão pública.

## 📄 Licença

Uso livre para fins pessoais e educacionais. Feito por
[Apio Carniello](https://github.com/karniello) com a ajuda da Muse.
