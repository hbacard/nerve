# Nerve — frontend

The Next.js chat interface of Nerve. See the [project README](../README.md) and the
[developer guide](../docs/DEVELOPER_GUIDE.md) for how it fits with the FastAPI backend.

```bash
npm install
npm run dev        # http://localhost:3000, forwards /api/chat to BACKEND_URL (default http://localhost:8000)
npm run lint       # ESLint
npm run typecheck  # TypeScript
npm run build      # production build (standalone output, used by the Dockerfile)
```
