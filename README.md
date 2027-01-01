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
scripts/    test and publishing scripts, used by ./pbi
.github/    CI/CD workflows
```

There is one semantic model per subject (`votacoes`, `despesas`, `deputados`, ...), using the same
subject names as dbt. Each report points to the model of its subject by relative path.

## Data

| Data | DSN | Athena database |
|---|---|---|
| dev | `athena-camara-dev` | `dataplatform-camara-dev-db-marts` |
| prod | `athena-camara-prod` | `dataplatform-camara-prod-db-marts` |

The DSN and the database go into the model as Power Query parameters, never hardcoded in queries.
Queries reach Athena through `Odbc.DataSource`: the Power BI service rejects a model published by
API that uses the `AmazonAthena.Databases` connector. The gateway connection is of type ODBC.
Publishing replaces them with the values of the target environment:

| Environment | Published from | Allowed data |
|---|---|---|
| Develop | your machine, with `./pbi` | dev or prod |
| Homologation | push to `homologation` | dev or prod |
| Production | push to `main` | prod only |

The workspace and the data of each environment are set in `scripts/environments.json`.

## Publishing

Decisions, current status and open points are in [docs/deployment.md](docs/deployment.md).

```bash
./pbi test    # validate the projects, publish nothing
./pbi run     # publish to Develop and refresh the data
./pbi build   # test, then publish only if every check passes
```

`test` needs only Python 3.8 or later. `run` and `build` need Python 3.9 or later with the
dependencies installed:

```bash
python3 -m venv .venv
.venv/bin/pip install -r scripts/requirements.txt
```

To publish without signing in on the web, create a `.env` file at the repository root with the
credentials of a service principal. Git ignores it.

```
AZURE_TENANT_ID=
AZURE_CLIENT_ID=
AZURE_CLIENT_SECRET=
```

Use an app with access to the Develop workspace only, separate from the one GitHub Actions uses.
Without these values, local publishing asks you to sign in with a device code. `run` and `build` refresh the data after publishing and wait for the result. The repository holds
no data: it lives only in the published model and in the local `.pbi/cache.abf`, which Git ignores.
The refresh needs a gateway with the DSN configured and bound to the model. A failed refresh makes
the command fail, but what was published stays in the workspace.

### Creating a service principal

1. In Entra ID, under "App registrations", register an app and note the tenant ID and client ID.
2. Under "Certificates & secrets", create a client secret. Never commit it.
3. Create a security group and add the app to it.
4. In the Fabric admin portal (Fabric admin required), allow the group under
   "Service principals can call Fabric public APIs".
5. Give the group the Contributor role on the workspaces it publishes to.
6. In GitHub, save `AZURE_TENANT_ID`, `AZURE_CLIENT_ID` and `AZURE_CLIENT_SECRET` as Actions secrets.

## Workflow

1. Create a branch from `develop`: `feature/<name>`.
2. Open the `.pbip` in Desktop, make your changes and save.
3. Review `git diff` before committing: it should contain only what you changed.
4. Run `./pbi test` and open a PR to `develop`.
5. Release with a PR to `homologation`, then a PR to `main`. Each merge publishes its environment.

## Watch out

- `.pbi/cache.abf` holds the model data and must not go into Git.
- To edit files outside Desktop: save and close Desktop first, and save as UTF-8 without BOM.
- Avoid having two branches change the same page or the same table at the same time.
- Sensitivity labels are not supported in PBIP projects.

## Language

Code comments and documentation are written in English.
