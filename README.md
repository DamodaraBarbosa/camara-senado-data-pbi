# camara-senado-data-pbi

Relatórios Power BI sobre os dados da Câmara e do Senado, versionados no formato de projeto (`.pbip`).
Os dados vêm das tabelas marts geradas no Athena pelo repositório `camara-senado-data-transformation`.

## Requisitos

- Windows com uma versão recente do Power BI Desktop (o Desktop não roda em Linux nem no WSL)
- Driver ODBC do Amazon Athena e um DSN configurado
- Acesso de leitura aos databases de marts no Athena
- Git para Windows

## Clonar

Clone no sistema de arquivos do Windows, em um caminho curto, fora de OneDrive e SharePoint.
O Windows limita caminhos a 260 caracteres por padrão, e o PBIP cria pastas profundas.

```powershell
git clone git@github.com:DamodaraBarbosa/camara-senado-data-pbi.git C:\dev\camara-pbi
```

## Estrutura

```
src/<assunto>/
├── <assunto>.pbip
├── <assunto>.SemanticModel/   subject semantic model, in TMDL (definition/)
└── <assunto>.Report/          report, in PBIR (definition/)
docs/       documentation
scripts/    automation
.github/    CI/CD workflows
```

Há um modelo semântico por assunto (`votacoes`, `despesas`, `deputados`, ...), com os mesmos nomes
de assunto do dbt. Cada relatório aponta para o modelo do seu assunto por caminho relativo.

## Dados

| Ambiente | Database no Athena |
|---|---|
| dev | `dataplatform-camara-dev-db-marts` |
| prod | `dataplatform-camara-prod-db-marts` |

DSN e database entram no modelo como parâmetros do Power Query, nunca fixos nas consultas.

## Fluxo de trabalho

1. Crie uma branch a partir de `develop`: `feature/<nome>`.
2. Abra o `.pbip` no Desktop, altere e salve.
3. Revise o `git diff` antes do commit: deve conter só o que você mudou.
4. Abra um PR para `develop`. A release para `main` é outro PR.

Publicação e atualização dos dados são manuais por ora.

## Cuidados

- `.pbi/cache.abf` guarda os dados do modelo e não vai para o Git.
- Para editar arquivos fora do Desktop: salve e feche o Desktop antes, e grave em UTF-8 sem BOM.
- Evite duas branches alterando a mesma página ou a mesma tabela ao mesmo tempo.
- Rótulos de confidencialidade (sensitivity labels) não são suportados em projetos PBIP.
