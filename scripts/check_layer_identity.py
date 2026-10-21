"""Contrôle de l'identité des couches Terraform (P7.2a, ADR-0062, constats d'audit TF-F1 et TF-F2).

Une couche copiée d'un environnement vers un autre (envs/dev/app → envs/prod/app) ne doit rien garder de
l'original. Trois règles, vérifiées avant chaque commit et dans la CI (hook pre-commit) :

1. la clé d'état correspond au chemin du dossier :
       infra/envs/prod/app  →  key = "prod/app/terraform.tfstate"
       infra/shared         →  key = "shared/terraform.tfstate"
2. dans infra/envs/<env>/<couche>, l'environnement est déclaré SANS valeur par défaut et fixé dans
   terraform.tfvars à la valeur du chemin : environment = "<env>" ;
3. aucun bloc « import » dans infra/envs : une importation est une opération ponctuelle, retirée une fois
   faite (sinon, recopiée, elle importerait la ressource d'un autre environnement).

    python scripts/check_layer_identity.py      # code de sortie 1 si une règle est enfreinte
"""

import re
import sys
from pathlib import Path

INFRA = Path(__file__).resolve().parent.parent / "infra"
SKIP = {".terraform"}


def roots() -> list[Path]:
    """Dossiers racines : ceux qui déclarent un backend (les modules n'en ont pas)."""
    return sorted(p.parent for p in INFRA.rglob("backend.tf") if not SKIP & set(p.parts))


def expected_key(root: Path) -> str:
    rel = root.relative_to(INFRA).as_posix()
    return f"{rel.removeprefix('envs/')}/terraform.tfstate"


def check(root: Path) -> list[str]:
    errors = []
    rel = root.relative_to(INFRA.parent).as_posix()

    key = re.search(r'^\s*key\s*=\s*"([^"]+)"', (root / "backend.tf").read_text(), re.MULTILINE)
    if not key or key.group(1) != expected_key(root):
        found = key.group(1) if key else "absente"
        errors.append(f"{rel}/backend.tf : clé d'état « {found} », attendu « {expected_key(root)} »")

    parts = root.relative_to(INFRA).parts
    if len(parts) == 3 and parts[0] == "envs":
        env = parts[1]
        variables = (root / "variables.tf").read_text()
        block = re.search(r'variable\s+"environment"\s*{(.*?)\n}', variables, re.DOTALL)
        if not block:
            errors.append(f"{rel}/variables.tf : variable « environment » absente")
        elif re.search(r"^\s*default\s*=", block.group(1), re.MULTILINE):
            errors.append(f"{rel}/variables.tf : « environment » ne doit pas avoir de valeur par défaut")

        tfvars = root / "terraform.tfvars"
        value = re.search(r'^\s*environment\s*=\s*"([^"]+)"', tfvars.read_text(), re.MULTILINE) if tfvars.exists() else None
        if not value or value.group(1) != env:
            found = value.group(1) if value else "absent"
            errors.append(f"{rel}/terraform.tfvars : environment = « {found} », attendu « {env} »")

        for tf in sorted(root.glob("*.tf")):
            if re.search(r"^\s*import\s*{", tf.read_text(), re.MULTILINE):
                errors.append(f"{rel}/{tf.name} : bloc « import » (opération ponctuelle, à retirer une fois faite)")

    return errors


def main() -> int:
    errors = [e for root in roots() for e in check(root)]
    for e in errors:
        print(f"❌ {e}")
    if not errors:
        print(f"✅ {len(roots())} couches : clés d'état, environnements et imports conformes")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
