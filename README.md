# hands-on-fastapi

Une interface de chat (style Claude) pour un agent **Pydantic AI**, servi par **FastAPI** et affiché avec **Next.js**.
Le modèle tourne sur n'importe quel serveur compatible OpenAI : Ollama, vLLM ou un proxy LiteLLM.

```
Navigateur (Next.js)  →  /api/chat  →  FastAPI /chat  →  Agent Pydantic AI  →  Ollama / vLLM / LiteLLM
                      ←  réponse en streaming  ←
```

## Fonctionnalités

- Réponses affichées en streaming, mot par mot
- Markdown et code coloré (tous langages), tableaux, boutons copier / télécharger sur le code
- Réflexion du modèle repliable (« Voir la réflexion ») pour les modèles qui réfléchissent
- Bouton « Nouvelle conversation » et bouton « Copier » pour récupérer toute une réponse en Markdown
- Mode clair / sombre automatique

## Démarrage rapide

Il faut **Python 3.12+**, **Node.js 20+** et un serveur de modèle (par exemple [Ollama](https://ollama.com) avec un modèle téléchargé).

**1. Backend** (à la racine du projet)

```bash
uv sync                                   # ou : pdm install
uv run uvicorn main:app --reload --port 8000
```

**2. Frontend** (dans un deuxième terminal)

```bash
cd frontend
npm install
npm run dev
```

Ouvre ensuite <http://localhost:3000>.

## Choisir le modèle

Le backend lit trois variables d'environnement :

| Variable     | Rôle                                  | Valeur par défaut            |
|--------------|---------------------------------------|------------------------------|
| `MODEL_NAME` | nom du modèle sur le serveur          | `ornith-1.5:9b`              |
| `BASE_URL`   | adresse du serveur compatible OpenAI  | `http://localhost:11434/v1`  |
| `API_KEY`    | clé, si le serveur en demande une     | `not-needed`                 |

Exemple avec un proxy LiteLLM :

```bash
MODEL_NAME=gpt-4o BASE_URL=http://localhost:4000/v1 API_KEY=sk-... uv run uvicorn main:app --reload --port 8000
```

## Pour aller plus loin

Le [guide du développeur](docs/DEVELOPER_GUIDE.md) explique comment le projet fonctionne, comment le modifier et comment résoudre les problèmes courants.
