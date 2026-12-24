# Contribuer

## Préparer son poste

Python 3.11 ou plus pour développer (l'application, elle, accepte 3.10), git, et Linux pour les tests d'installation.

```bash
git clone https://github.com/flo-roule/Any2MD.git
cd Any2MD
python3 -m venv .venv
.venv/bin/pip install -e . pytest
```

Essayer sans rien installer dans son dossier personnel : `.venv/bin/any2md document.docx`.

## Vérifier

```bash
tools/check.sh
```

Moins d'une minute : tests, puis documentation. Les diagrammes ne sont vérifiés que si
[mermaid-cli](https://github.com/mermaid-js/mermaid-cli) est installé. C'est aussi la commande de la CI.

Un seul fichier de tests : `.venv/bin/python -m pytest tests/test_cli.py`.

## Se repérer

- [Architecture](docs/architecture/README.md) : blocs, flux, où modifier quoi.
- [Ligne de commande](docs/reference/cli.md) et [formats](docs/reference/formats.md) : générés depuis le code.
- [Plan](docs/plan-implementation.md) : ce qui est prévu.

## Proposer un changement

1. Une branche par sujet, une PR vers `main`.
2. Un test qui échoue sans le changement.
3. Commits au format [Conventional Commits](https://www.conventionalcommits.org/fr/), en français : `fix: …`, `feat: …`.
4. La documentation dans le même commit. Options, codes ou formats modifiés : `.venv/bin/python tools/documenter.py generer`.
   Ne pas modifier `docs/reference/` à la main.

## Signaler un problème

Dans les [tickets](https://github.com/flo-roule/Any2MD/issues), avec `any2md --version`, le système, la commande et le message.
Ne pas joindre de document confidentiel.
