# Git Commit AI

[![CI](https://github.com/Andassa/git-commit-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/Andassa/git-commit-ai/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Conventional Commits](https://img.shields.io/badge/Conventional%20Commits-1.0.0-yellow.svg)](https://conventionalcommits.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Git Commit AI** génère automatiquement des messages de commit [Conventional Commits](https://www.conventionalcommits.org/) à partir du diff stagé, via un hook Git `prepare-commit-msg` et un LLM local **Ollama** — sans clé API.

## Fonctionnalités

- **Zero config** : Ollama local par défaut (`localhost:11434`)
- Génération automatique depuis le diff stagé (Conventional Commits strict)
- Mode interactif : accepter, éditer, regénérer ou skip
- Providers optionnels : OpenAI, Anthropic (clé API)
- Fallback gracieux : le commit n'est **jamais** bloqué

## Installation

### 1. Ollama (requis)

```bash
# https://ollama.com — puis téléchargez un modèle
ollama pull llama3.2
```

### 2. Git Commit AI

```bash
git clone https://github.com/Andassa/git-commit-ai.git
cd git-commit-ai
pip install -e .
git-commit-ai install
```

Aucune clé API, aucun fichier de config obligatoire. Vérifiez l'état :

```bash
git-commit-ai config
# Ollama ready at http://localhost:11434 (model: llama3.2)
```

## Utilisation

1. Stagez vos changements : `git add .`
2. Committez normalement : `git commit`
3. Le hook génère un message — choisissez **Accepter** / **Éditer** / **Regénérer** / **Skip**

```bash
# Mode non-interactif (CI/CD)
git-commit-ai config --set behavior.auto_accept=true
```

## Configuration (optionnelle)

Fichier : `~/.gitcommitai.toml` (voir [`gitcommitai.toml.example`](gitcommitai.toml.example))

```toml
[llm]
provider  = "ollama"              # défaut — aucune clé API
model     = "llama3.2"
base_url  = ""                    # vide = http://localhost:11434
timeout   = 15

[format]
language   = "en"                 # en | fr
max_length = 72

[behavior]
auto_accept       = false
fallback_on_error = true
```

Variable d'environnement alternative : `OLLAMA_HOST=http://localhost:11434`

### Providers cloud (optionnels)

| Provider | Clé requise | Modèle par défaut |
|----------|-------------|-------------------|
| `ollama` | Aucune | `llama3.2` |
| `anthropic` | `ANTHROPIC_API_KEY` | `claude-sonnet-4-20250514` |
| `openai` | `OPENAI_API_KEY` | `gpt-4o-mini` |

```bash
git-commit-ai config --set llm.provider=anthropic
export ANTHROPIC_API_KEY="sk-ant-..."
```

## CLI

| Commande | Description |
|----------|-------------|
| `git-commit-ai install [--global]` | Installe le hook + vérifie Ollama |
| `git-commit-ai run <COMMIT_MSG_FILE>` | Appelé par le hook |
| `git-commit-ai config [--set key=value]` | Affiche ou modifie la config |
| `git-commit-ai uninstall [--global]` | Supprime le hook |

## Développement

```bash
pip install -e ".[dev]"
pre-commit install
pytest --cov=git_commit_ai --cov-report=term-missing
```

## Fallback gracieux

Si Ollama est arrêté ou le modèle absent, Git ouvre l'éditeur habituel avec un message d'aide dans les logs. Le commit n'est jamais bloqué.

## License

MIT — voir [LICENSE](LICENSE).
