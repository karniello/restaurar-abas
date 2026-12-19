# Restaurar Abas

Programa para Windows que lista as abas fechadas (e as abertas) dos seus
navegadores e permite reabrir as que você escolher — mesmo depois de
fechar o navegador ou reiniciar o computador.

## Como usar

1. Instale o Python 3 (se ainda não tiver): https://www.python.org/downloads/
   — durante a instalação, marque **"Add python.exe to PATH"**.
2. Dê dois cliques em **`RestaurarAbas.bat`**.
3. Na janela que abre, veja a lista de abas encontradas. Use o campo
   **Filtrar** para procurar por título ou endereço.
4. Selecione as abas que quer recuperar (clique; **Ctrl+clique** para
   várias, ou o botão **Marcar todas**) e clique em
   **Reabrir selecionadas**. As abas abrem no navegador de origem.
5. Se preferir guardar a lista, use **Exportar para HTML**: gera uma
   página com links clicáveis de todas as abas selecionadas (ou de todas
   as visíveis, se nada estiver selecionado).

Também existe um modo de diagnóstico no terminal:

```
python restaurar-abas.py --listar
```

Ele apenas imprime as abas encontradas, sem abrir janela.

## Navegadores suportados

- **Google Chrome**, **Microsoft Edge**, **Brave** e **Opera**
  (arquivos de sessão `Session_*` e `Tabs_*` de cada perfil)
- **Mozilla Firefox** (`sessionstore.jsonlz4` e backups de sessão,
  incluindo abas e janelas fechadas)

O programa detecta automaticamente os perfis instalados. Se um
navegador não estiver instalado ou nenhuma aba for encontrada, ele
avisa na tela.

## O que ele consegue (e o que não consegue) recuperar

O Restaurar Abas lê as **sessões que o próprio navegador salvou** no
disco. Isso significa:

- Abas fechadas recentemente e abas da sessão atual aparecem.
- Abas de sessões muito antigas, ou que o navegador já descartou
  (por exemplo, depois de abrir e fechar o navegador várias vezes, ou
  ao limpar dados de navegação), **não aparecem** — não há como
  recuperá-las, porque o navegador não guarda mais essa informação.
- Janelas anônimas/privadas não são salvas pelo navegador, então suas
  abas não aparecem.

**Dica rápida:** dentro do navegador, `Ctrl+Shift+T` reabre a última
aba fechada (aperte várias vezes para as anteriores). O Restaurar Abas
é útil quando o navegador já foi fechado, travou, ou você quer ver a
lista completa e escolher o que reabrir.

## Privacidade

Tudo acontece **localmente, no seu computador**:

- O programa só **lê** os arquivos de sessão dos navegadores (ele copia
  os arquivos para uma pasta temporária antes de ler, para não
  interferir com o navegador aberto). Nada é modificado.
- Nenhum dado é enviado para a internet. Não há servidor, conta nem
  telemetria.
- O único momento em que algo "sai" do programa é quando você clica em
  **Reabrir selecionadas** — aí os endereços são abertos no seu
  navegador, como se você mesmo os tivesse digitado.

## Arquivos

- `restaurar-abas.py` — o programa (Python 3, só biblioteca padrão)
- `RestaurarAbas.bat` — atalho para abrir com dois cliques
- `LEIA-ME.md` — este arquivo

## Problemas comuns

- **"O Python não foi encontrado"** — instale o Python pelo link acima
  marcando "Add python.exe to PATH" e tente de novo.
- **Nenhuma aba encontrada** — feche o navegador uma vez (isso força o
  salvamento da sessão) e clique em **Atualizar lista**. Se mesmo assim
  não aparecer nada, é provável que o navegador já tenha descartado
  aquelas sessões.
- **Uma aba antiga não aparece** — veja a seção "O que ele consegue
  recuperar" acima.

## Autor

Ápio Carniello e Silva — Marion

Versão 1.0.1 — marcas de autoria no código e na documentação (sem
alteração funcional).
