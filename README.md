# camara-senado-data-pbi

Power BI reports on data from the Brazilian Chamber of Deputies and Senate, versioned in the
Power BI Project format (`.pbip`). The data comes from the marts tables built on Athena by the
`camara-senado-data-transformation` repository.

## Requirements

- Windows with a recent version of Power BI Desktop (Desktop does not run on Linux or WSL)
- Amazon Athena ODBC driver and a configured DSN
- Read access to the marts databases on Athena
- Git for Windows

## Clone

Clone into the Windows file system, in a short path, outside OneDrive and SharePoint.
Windows limits paths to 260 characters by default, and PBIP creates deep folders.

```powershell
git clone git@github.com:DamodaraBarbosa/camara-senado-data-pbi.git C:\dev\camara-pbi
```

## Structure

```
src/<subject>/
├── <subject>.pbip
├── <subject>.SemanticModel/   subject semantic model, in TMDL (definition/)
└── <subject>.Report/          report, in PBIR (definition/)
docs/       documentation
scripts/    automation
.github/    CI/CD workflows
```

There is one semantic model per subject (`votacoes`, `despesas`, `deputados`, ...), using the same
subject names as dbt. Each report points to the model of its subject by relative path.

## Data

| Environment | Athena database |
|---|---|
| dev | `dataplatform-camara-dev-db-marts` |
| prod | `dataplatform-camara-prod-db-marts` |

The DSN and the database go into the model as Power Query parameters, never hardcoded in queries.

## Workflow

1. Create a branch from `develop`: `feature/<name>`.
2. Open the `.pbip` in Desktop, make your changes and save.
3. Review `git diff` before committing: it should contain only what you changed.
4. Open a PR to `develop`. The release to `main` is a separate PR.

Publishing and data refresh are manual for now.

## Watch out

- `.pbi/cache.abf` holds the model data and must not go into Git.
- To edit files outside Desktop: save and close Desktop first, and save as UTF-8 without BOM.
- Avoid having two branches change the same page or the same table at the same time.
- Sensitivity labels are not supported in PBIP projects.

## Language

Code comments and documentation are written in English.
