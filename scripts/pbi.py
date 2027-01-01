"""Test and publish the Power BI projects under src/.

test   validates the projects without publishing
run    publishes the semantic models and reports, then refreshes the data
build  runs test and, if every check passes, run

Locally the target is always the develop environment. In GitHub Actions it
follows the branch that was pushed.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
CONFIG = ROOT / "scripts" / "environments.json"

CI_BRANCHES = {"homologation": "homologation", "main": "production"}
ALLOWED_DATA = {
    "develop": {"dev", "prod"},
    "homologation": {"dev", "prod"},
    "production": {"prod"},
}
PARAMETERS = ("DSN", "DATABASE")
POWER_BI_API = "https://api.powerbi.com/v1.0/myorg"
POWER_BI_SCOPE = "https://analysis.windows.net/powerbi/api/.default"
REFRESH_TIMEOUT = 60 * 60  # seconds
REFRESH_POLL = 15


def target_environment() -> str:
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return "develop"
    branch = os.environ.get("GITHUB_REF_NAME", "")
    if branch not in CI_BRANCHES:
        raise SystemExit(f"No environment is published from branch '{branch}'.")
    return CI_BRANCHES[branch]


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def parameter_pattern(name: str) -> re.Pattern:
    return re.compile(rf'^(expression {name} = )"([^"\r\n]*)"', re.MULTILINE)


def check_environments(config: dict) -> list[str]:
    errors = []
    workspaces = []
    for name, allowed in ALLOWED_DATA.items():
        environment = config["environments"].get(name)
        if environment is None:
            errors.append(f"environments.json: environment '{name}' is missing")
            continue
        data = environment.get("data")
        if data not in allowed:
            errors.append(f"environments.json: {name} cannot use '{data}' data")
        if environment.get("workspace"):
            workspaces.append(environment["workspace"].casefold())
    if len(workspaces) != len(set(workspaces)):
        errors.append("environments.json: each environment needs its own workspace")
    # DSN and database must come from the same data source, never mixed.
    for data, source in config["data_sources"].items():
        if not source.get("DSN", "").endswith(f"-{data}"):
            errors.append(f"environments.json: DSN of '{data}' does not end in -{data}")
        if f"-{data}-" not in source.get("DATABASE", ""):
            errors.append(f"environments.json: DATABASE of '{data}' is not a {data} database")
    return errors


def check_models(config: dict) -> list[str]:
    errors = []
    models = sorted(SRC.glob("*/*.SemanticModel"))
    if not models:
        return ["src/: no semantic model found"]
    literals = {v for source in config["data_sources"].values() for v in source.values()}
    for model in models:
        expressions = model / "definition" / "expressions.tmdl"
        text = expressions.read_text(encoding="utf-8-sig") if expressions.exists() else ""
        for name in PARAMETERS:
            if not parameter_pattern(name).search(text):
                errors.append(f"{model.name}: Power Query parameter {name} is missing")
        for file in sorted((model / "definition").rglob("*.tmdl")):
            if file == expressions:
                continue
            code = file.read_text(encoding="utf-8-sig")
            where = f"{model.name}/{file.name}"
            if any(value in code for value in literals):
                errors.append(f"{where}: hardcoded DSN or database")
            # The service rejects the Athena connector when a model is published by API.
            if "AmazonAthena." in code:
                errors.append(f"{where}: use Odbc.DataSource, not the Athena connector")
            if re.search(r'Odbc\.DataSource\((?!\s*"dsn="\s*&\s*DSN\b)', code):
                errors.append(f"{where}: data source does not use the DSN parameter")
            if re.search(r'Name\s*=\s*"[^"]*"\s*,\s*Kind\s*=\s*"Schema"', code):
                errors.append(f"{where}: schema does not use the DATABASE parameter")
    return errors


def check_reports() -> list[str]:
    errors = []
    for report in sorted(SRC.glob("*/*.Report")):
        definition = json.loads((report / "definition.pbir").read_text(encoding="utf-8-sig"))
        path = definition.get("datasetReference", {}).get("byPath", {}).get("path")
        if not path or Path(path).is_absolute():
            errors.append(f"{report.name}: must reference its model by relative path")
        elif not (report / path / "definition.pbism").is_file():
            errors.append(f"{report.name}: referenced model '{path}' does not exist")
    return errors


def check_git() -> list[str]:
    tracked = subprocess.run(
        ["git", "ls-files", "*cache.abf"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout.split()
    return [f"{file}: data cache must not be in Git" for file in tracked]


def test() -> bool:
    config = load_config()
    checks = {
        "environments and data sources": check_environments(config),
        "semantic model parameters": check_models(config),
        "report references": check_reports(),
        "data cache out of Git": check_git(),
    }
    for name, errors in checks.items():
        print(f"{'FAIL' if errors else 'PASS'}  {name}")
        for error in errors:
            print(f"      {error}")
    return not any(checks.values())


def stage(destination: Path, source: dict) -> None:
    """Copy src/ to destination with the parameters of the target data source."""
    shutil.copytree(
        SRC, destination,
        ignore=shutil.ignore_patterns(".pbi", "*.pbip", ".gitkeep"),
        dirs_exist_ok=True,
    )
    for expressions in destination.glob("*/*.SemanticModel/definition/expressions.tmdl"):
        text = expressions.read_bytes().decode("utf-8-sig")
        for name in PARAMETERS:
            text, count = parameter_pattern(name).subn(
                lambda match: f'{match[1]}"{source[name]}"', text
            )
            if count != 1:
                raise SystemExit(f"{expressions}: could not set parameter {name}")
        expressions.write_bytes(text.encode("utf-8"))


def load_env_file() -> None:
    """Read KEY=VALUE lines from .env, without overriding the environment."""
    path = ROOT / ".env"
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.partition("=")
        if separator and not key.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def credential():
    """Service principal from the environment or .env; device code otherwise."""
    from azure.identity import ClientSecretCredential, DeviceCodeCredential

    ci = os.environ.get("GITHUB_ACTIONS") == "true"
    if not ci:
        load_env_file()
    names = ("AZURE_TENANT_ID", "AZURE_CLIENT_ID", "AZURE_CLIENT_SECRET")
    missing = [name for name in names if not os.environ.get(name)]
    if not missing:
        return ClientSecretCredential(*(os.environ[name] for name in names))
    # A partly filled service principal is a mistake, not a request to sign in.
    if ci or len(missing) < len(names):
        raise SystemExit(f"Missing credentials: {', '.join(missing)}")
    return DeviceCodeCredential()


def model_names() -> list[str]:
    """Display names of the semantic models, as they appear in the workspace."""
    return [
        json.loads(file.read_text(encoding="utf-8-sig"))["metadata"]["displayName"]
        for file in sorted(SRC.glob("*/*.SemanticModel/.platform"))
    ]


def power_bi(token_credential, method: str, path: str, **kwargs):
    import requests

    token = token_credential.get_token(POWER_BI_SCOPE).token
    response = requests.request(
        method, f"{POWER_BI_API}/{path}",
        headers={"Authorization": f"Bearer {token}"}, timeout=60, **kwargs,
    )
    if not response.ok:
        raise SystemExit(f"Power BI API {response.status_code}: {response.text[:1000]}")
    return response


def refresh(token_credential, workspace_id: str, name: str) -> None:
    """Refresh one semantic model and wait until the service finishes."""
    datasets = f"groups/{workspace_id}/datasets"
    found = power_bi(token_credential, "GET", datasets).json()["value"]
    ids = [dataset["id"] for dataset in found if dataset["name"] == name]
    if len(ids) != 1:
        raise SystemExit(f"Expected one semantic model named '{name}', found {len(ids)}.")
    refreshes = f"{datasets}/{ids[0]}/refreshes"

    print(f"Refreshing '{name}'...", flush=True)
    # Service principals cannot ask for e-mail notifications.
    started = power_bi(
        token_credential, "POST", refreshes, json={"notifyOption": "NoNotification"}
    )
    request_id = started.headers["RequestId"]
    deadline = time.monotonic() + REFRESH_TIMEOUT
    while time.monotonic() < deadline:
        time.sleep(REFRESH_POLL)
        history = power_bi(token_credential, "GET", f"{refreshes}?$top=5").json()["value"]
        current = next((r for r in history if r.get("requestId") == request_id), None)
        # "Unknown" is how the service reports a refresh still in progress.
        if current is None or current["status"] == "Unknown":
            continue
        if current["status"] == "Completed":
            print(f"Refreshed '{name}'.")
            return
        reason = current.get("serviceExceptionJson", "no details")
        raise SystemExit(f"Refresh of '{name}' {current['status'].lower()}: {reason}")
    raise SystemExit(f"Refresh of '{name}' is still running; follow it in the workspace.")


def run() -> None:
    config = load_config()
    name = target_environment()
    environment = config["environments"][name]
    data = environment["data"]
    if data not in ALLOWED_DATA[name]:
        raise SystemExit(f"{name} cannot use '{data}' data.")
    if not environment["workspace"]:
        raise SystemExit(f"Set the {name} workspace name in {CONFIG.relative_to(ROOT)}.")
    try:
        from fabric_cicd import FabricWorkspace, publish_all_items
    except ImportError:
        raise SystemExit("Dependencies are missing: see 'Publishing' in README.md.")

    print(f"Publishing to {name}: workspace '{environment['workspace']}', {data} data")
    token_credential = credential()
    with tempfile.TemporaryDirectory() as directory:
        stage(Path(directory), config["data_sources"][data])
        workspace = FabricWorkspace(
            workspace_name=environment["workspace"],
            repository_directory=directory,
            item_type_in_scope=["SemanticModel", "Report"],
            token_credential=token_credential,
        )
        publish_all_items(workspace)
    print("Published. Refreshing the data.")
    for model in model_names():
        refresh(token_credential, workspace.workspace_id, model)


def main() -> None:
    command = sys.argv[1] if len(sys.argv) == 2 else None
    if command not in ("test", "run", "build"):
        raise SystemExit("Usage: ./pbi test|run|build")
    if command in ("test", "build") and not test():
        raise SystemExit(1)
    if command in ("run", "build"):
        run()


if __name__ == "__main__":
    main()
