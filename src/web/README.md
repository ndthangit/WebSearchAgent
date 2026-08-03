# Web frontend

This folder contains the React UI for the FastAPI-backed WebSearchAgent.

## Development

Run the API server from the repository root:

```bash
websearchagent-web --reload
```

Run the frontend in this folder:

```bash
npm install
npm run dev
```

The Vite dev server proxies `/api` requests to `http://127.0.0.1:8000`.