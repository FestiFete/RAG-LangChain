"""Copie les clés LangFuse du fichier .env local vers SSM Parameter Store (SecureString), SANS les afficher.

Les clés restent en mémoire : ni argument de commande (visible dans la liste des processus), ni fichier temporaire.
Terraform ne connaît que le NOM des paramètres : la valeur n'entre jamais dans l'état (ADR-0055).

    AWS_PROFILE=rag-dev uv run python scripts/put_langfuse_keys.py [dev]
"""

import os
import sys
from pathlib import Path

import boto3


def read_env(path: Path) -> dict[str, str]:
    values = {}
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values


if __name__ == "__main__":
    environment = sys.argv[1] if len(sys.argv) > 1 else "dev"
    env = read_env(Path(__file__).resolve().parent.parent / ".env")
    ssm = boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "eu-west-3"))
    for kind in ("public", "secret"):
        var = f"LANGFUSE_{kind.upper()}_KEY"
        if not env.get(var):
            sys.exit(f"{var} absent du fichier .env")
        name = f"/rag/{environment}/langfuse/{kind}-key"
        ssm.put_parameter(Name=name, Value=env[var], Type="SecureString", Overwrite=True,
                          Description=f"Clé LangFuse ({var}), créée hors de Terraform")
        print(f"Paramètre {name} écrit (SecureString).")
