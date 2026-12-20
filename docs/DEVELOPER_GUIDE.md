# Guide du développeur

Ce guide explique comment le projet est construit, pour pouvoir le modifier sans tout casser.
Pour simplement lancer l'application, voir le [README](../README.md).

## 1. Vue d'ensemble

Le projet a deux parties qui tournent en même temps, chacune dans son terminal :

| Partie   | Techno                     | Port   | Rôle                                                      |
|----------|----------------------------|--------|-----------------------------------------------------------|
| Backend  | FastAPI + Pydantic AI      | `8000` | reçoit les messages, fait tourner l'agent, renvoie le flux |
| Frontend | Next.js + React + Tailwind | `3000` | affiche la conversation dans le navigateur                 |

Le chemin d'un message :

1. Tu écris dans la page (`frontend/app/page.tsx`). Le hook `useChat` envoie la conversation en `POST /api/chat`.
2. Next.js ne traite pas lui-même `/api/chat` : il le **relaie** vers `http://localhost:8000/chat` (règle `rewrites` dans `frontend/next.config.ts`). Le navigateur ne parle donc qu'à Next.js, sans souci de CORS.
3. FastAPI (`main.py`) passe la requête à `VercelAIAdapter`, qui lit les messages, lance l'agent et renvoie la réponse en **SSE** (Server-Sent Events) : une suite de petits événements `data: {...}`.
4. `useChat` reçoit ces événements et met à jour la page au fur et à mesure.

Les principaux événements du flux :

| Événement           | Contenu                                  | Affiché comme                 |
|---------------------|------------------------------------------|-------------------------------|
| `reasoning-delta`   | un morceau de la réflexion du modèle     | bloc « Voir la réflexion »     |
| `text-delta`        | un morceau de la réponse                 | Markdown rendu par Streamdown |
| `finish`            | fin de la réponse                        | le bouton Stop redevient Envoyer |

## 2. Les fichiers

```
hands-on-fastapi/
├── main.py                  # backend : modèle, agent, route /chat
├── pyproject.toml           # dépendances Python
├── docs/DEVELOPER_GUIDE.md  # ce guide
└── frontend/
    ├── next.config.ts       # Tailwind (Turbopack) + relais /api/chat → FastAPI
    ├── package.json         # dépendances JavaScript
    └── app/
        ├── layout.tsx       # squelette HTML commun, polices
        ├── globals.css      # Tailwind, couleurs du thème
        └── page.tsx         # toute l'interface de chat
```

### `main.py`

Trois blocs, dans l'ordre :

1. **Le modèle** : `OpenAIChatModel` + `OpenAIProvider(base_url=...)`. N'importe quel serveur qui parle l'API OpenAI convient.
2. **L'agent** : `Agent(model, instructions=...)`. C'est ici que vit ton « harness » : instructions, outils, etc.
3. **La route** : `POST /chat`, qui délègue tout à `VercelAIAdapter.dispatch_request(...)`.

### `frontend/app/page.tsx`

- `useChat(...)` fournit `messages`, `sendMessage`, `status`, `stop` et `error`.
- Chaque message a une liste de **parts** (`m.parts`). On affiche les parts `text` avec `<Streamdown>` et les parts `reasoning` avec le composant `Thoughts`.
- `status` vaut `submitted` (requête envoyée), `streaming` (réponse en cours), `ready` ou `error`.
- `chatId` est l'identifiant de la conversation. « Nouvelle conversation » en génère un nouveau : `useChat` repart alors d'une liste de messages vide. (Les conversations ne sont pas encore sauvegardées.)
- Sous chaque réponse terminée, `CopyButton` copie `answerText(m)` : toutes les parts `text` du message, en Markdown brut, sans la réflexion. La dernière réponse montre toujours ses boutons, les plus anciennes seulement au survol.

## 3. Tâches courantes

### Changer de modèle ou de serveur

Sans toucher au code, avec les variables d'environnement :

```bash
# Ollama (par défaut)
MODEL_NAME=qwen3:8b uv run uvicorn main:app --reload --port 8000

# vLLM (attention : vLLM écoute aussi sur 8000 par défaut, lance-le sur un autre port)
MODEL_NAME=Qwen/Qwen3-8B BASE_URL=http://localhost:8001/v1 uv run uvicorn main:app --reload --port 8000

# Proxy LiteLLM
MODEL_NAME=gpt-4o BASE_URL=http://localhost:4000/v1 API_KEY=sk-... uv run uvicorn main:app --reload --port 8000
```

### Changer le comportement de l'agent

Modifie `instructions=` dans `main.py`. Avec `--reload`, uvicorn redémarre tout seul.

### Donner un outil à l'agent

Un outil est une simple fonction Python décorée :

```python
@agent.tool_plain
def heure_actuelle() -> str:
    """Donne l'heure actuelle."""  # la docstring est lue par le modèle
    from datetime import datetime
    return datetime.now().strftime("%H:%M")
```

Le modèle doit savoir appeler des outils (c'est le cas de `qwen3`, `llama3.1` et suivants, par exemple).
Pour l'instant, la page n'affiche pas les appels d'outils : seulement la réponse finale.

### Changer le port du backend

Le port apparaît à deux endroits qui doivent rester d'accord :

- la commande `uvicorn ... --port 8000` ;
- la destination du `rewrites` dans `frontend/next.config.ts`.

Après une modification de `next.config.ts`, il faut **arrêter et relancer** `npm run dev`.

### Modifier l'apparence

Les styles sont des classes Tailwind directement dans `page.tsx` (`rounded-3xl`, `bg-neutral-100`...).
Les couleurs du thème (clair et sombre) sont dans `frontend/app/globals.css`.

## 4. Pièges connus (à lire avant de toucher la config)

**La règle Tailwind de `next.config.ts`.**
Avec cette version de Next.js, Tailwind passe par le loader `@tailwindcss/turbopack`, déclaré dans `turbopack.rules`.
Si cette règle disparaît, aucune classe ne s'applique et tout se retrouve collé en haut à gauche.

**L'en-tête `no-transform` dans `main.py`.**
Next.js compresse (gzip) les réponses qu'il relaie, et le compresseur attend la fin de la réponse avant d'envoyer quoi que ce soit.
La route `/chat` renvoie donc `Cache-Control: no-cache, no-transform` pour désactiver la compression sur cette réponse.
Sans cet en-tête, le texte apparaît d'un seul coup au lieu de mot par mot.

**Les lignes `@source` de `globals.css`.**
Tailwind ne génère que les classes qu'il trouve dans le code. Les lignes `@source "../node_modules/streamdown/..."` lui disent de lire aussi le code de Streamdown.
Sans elles, le Markdown et les blocs de code perdent leur mise en forme.

**Les couleurs `--muted`, `--border`, etc. de `globals.css`.**
Streamdown utilise les mêmes noms de couleurs que shadcn/ui. Sans ces variables, les bordures deviennent noires et épaisses.

**`localhost` contre `127.0.0.1`.**
Sur macOS, Node essaie parfois `localhost` en IPv6 (`::1`) alors que uvicorn n'écoute qu'en IPv4.
Si le terminal de Next.js affiche `ECONNREFUSED ::1:8000`, remplace `localhost` par `127.0.0.1` dans `next.config.ts`.

## 5. Dépannage

| Symptôme                                   | Cause probable                                   | Que faire                                                        |
|--------------------------------------------|--------------------------------------------------|------------------------------------------------------------------|
| Erreur en rouge sous les messages          | modèle introuvable ou serveur de modèle arrêté   | `ollama list`, vérifier `MODEL_NAME` et `BASE_URL`               |
| Aucune réponse, aucune erreur              | le relais n'atteint pas FastAPI                  | vérifier le port (section 3) et le terminal de `npm run dev`     |
| Le texte arrive d'un seul coup             | compression du relais                            | vérifier l'en-tête `no-transform` dans `main.py`                 |
| Page sans style                            | règle Tailwind absente de `next.config.ts`       | voir la section 4                                                |
| Pas de bloc « Voir la réflexion »          | le modèle ne réfléchit pas                       | `ollama show <modèle>` doit lister `thinking`                    |

Pour tester le backend seul, sans le navigateur :

```bash
curl -N http://127.0.0.1:8000/chat \
  -H 'content-type: application/json' \
  -d '{"trigger":"submit-message","id":"c1","messages":[{"id":"m1","role":"user","parts":[{"type":"text","text":"Bonjour"}]}]}'
```

Si tu vois défiler des lignes `data: {"type":"text-delta",...}`, le backend fonctionne et le problème est côté frontend.

## 6. Façon de travailler avec git

Une branche par changement, puis merge dans `main` une fois testé :

```bash
git checkout -b feat/ma-fonctionnalite   # ou fix/..., docs/...
# ... modifications, test ...
git add -A && git commit -m "Ce que fait le changement"
git checkout main && git merge feat/ma-fonctionnalite
```

Préfixes utilisés : `feat/` (nouvelle fonctionnalité), `fix/` (correction), `docs/` (documentation).
