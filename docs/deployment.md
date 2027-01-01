# Deployment: decisions and status

Record of what was decided and built in `feature/deploy_commands`, as of 2027-01-01.
How to use the commands is in the [README](../README.md#publishing).

## Goal

Publish the Power BI projects with commands similar to dbt's `run`, `test` and `build`.
Local commands publish only to Develop. Homologation and Production are published by branch.

## Decisions

| Topic | Decision |
|---|---|
| Commands | `./pbi test` validates, `./pbi run` publishes and refreshes, `./pbi build` tests and then runs |
| Deploy tool | `fabric-cicd` 1.6.0, called from `scripts/pbi.py` |
| Environments | `develop` from a local machine; `homologation` and `main` branches through GitHub Actions |
| Workspaces | `Development`, `Homologation`, `Production` |
| Data per environment | Develop and Homologation accept `dev` or `prod`; Production accepts only `prod` |
| Current data | Develop `dev`, Homologation `dev`, Production `prod` |
| Local sign-in | Service principal read from `.env` (ignored by Git); device code if there is none |
| Service principals | One for local use, with access to Develop only; another for GitHub Actions |
| Databricks | Ruled out |

## Implemented

- `pbi` and `scripts/pbi.py`: the three commands.
- `scripts/environments.json`: workspace and data source of each environment.
- Publishing works on a copy of `src/`, where `DSN` and `DATABASE` take the target values.
  The files in the repository are not changed.
- Refresh after publishing, waiting for the result. A failed refresh fails the command.
- `test` checks: environment and data source pairs, Power Query parameters, no hardcoded DSN or
  database, no Athena connector, relative report reference, data cache out of Git.
- `.github/workflows/deploy.yml`: runs `build` on push to `homologation` or `main`.
- The 24 tables use `Odbc.DataSource` instead of `AmazonAthena.Databases`.

## Findings

- A Power BI Pro workspace accepts the semantic model and the report; no Fabric capacity was needed.
- Publishing by API rejects `AmazonAthena.Databases`
  (`DatasourceAnalysisFailedWithUnknownFunctions`). The ODBC version is accepted.
- The repository holds no data: no data file in any commit and no inline data in the model.
  The local `.pbi/cache.abf` holds data and is ignored by Git.

## Status

| Item | Status |
|---|---|
| `test` | Passes |
| Publishing to Develop | Worked |
| Refresh | Fails with `ModelRefreshFailed_CredentialsNotSpecified`: no gateway or data source credentials |
| Data loading in Desktop after the ODBC conversion | Not verified |
| GitHub Actions | Never run |

## Open: how to refresh the data

A service principal gives access to Power BI, not to Athena. With Athena through ODBC, the service
needs a gateway. Nothing below is decided or built.

| Option | Gateway | Estimated cost | Notes |
|---|---|---|---|
| Gateway on a Windows machine you own | Yes | No AWS charge | The machine must be on during refreshes |
| Gateway on EC2 `t3.large` | Yes | About US$ 89/month always on, US$ 7 at 1 h/day | Start and stop need automation |
| Redshift Serverless over the Glue catalog | No | Compute US$ 1.50 to 30/month | Public endpoint, database user and password; queries must be rewritten |
| Refresh in Desktop and publish manually | No | None | The commands would not refresh |

Cost assumptions: `us-east-1` list prices, about 70 MB of Parquet per environment, Import mode.
For Redshift: 4 RPU at US$ 0.375 per RPU-hour, 2 to 5 minutes per refresh (not measured), 30 to 240
refreshes a month, and possibly up to US$ 11/month more for public IPv4 addresses. Refreshing a model
over Redshift external tables without a gateway has not been tested.

## Pending

- [ ] Choose how to refresh the data.
- [ ] Open the project in Desktop, refresh, and check column types and relationships.
- [ ] Create the GitHub Actions service principal and the three `AZURE_*` secrets.
- [ ] Create the `homologation` branch.
- [ ] Delete the `teste-odbc` model from `Development`.
- [ ] Confirm that the local service principal has no access to `Production`.
- [ ] Commit, marking `pbi` as executable (`git update-index --chmod=+x pbi`).
