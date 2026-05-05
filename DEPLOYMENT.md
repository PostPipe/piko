# 🚀 Deploying Piko to Vercel

This guide will walk you through deploying your Piko backend to Vercel and making it production-ready.

## 1. Prerequisites
- A [Vercel](https://vercel.com) account.
- [Vercel CLI](https://vercel.com/docs/cli) installed (`npm install -g vercel`).
- A MongoDB database (e.g., [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)).
- An LLM API Key (NVIDIA or OpenAI).

## 2. Environment Variables
You need to set the following environment variables in the Vercel Dashboard (Project Settings > Environment Variables):

| Variable | Description | Example |
| :--- | :--- | :--- |
| `MONGODB_URI` | Your MongoDB connection string | `mongodb+srv://user:pass@cluster.mongodb.net/piko` |
| `NVIDIA_API_KEY` | Your LLM API Key (Nvidia or OpenAI) | `nvapi-xxxxxxxxxxxx` |
| `PIKO_MODEL` | The LLM model to use | `qwen/qwen2.5-coder-32b-instruct` |
| `ALLOWED_ORIGINS` | Comma-separated list of allowed frontend URLs | `https://piko-frontend.vercel.app` |
| `PIKO_API_KEY` | (Optional) Your Postpipe API Key | `pk_xxxxxxxxxxxx` |

## 3. Deployment Steps

### Option A: Using Vercel CLI
1. Open your terminal in the `piko` folder.
2. Run `vercel login` (if not logged in).
3. Run `vercel` to deploy a preview version.
4. Run `vercel --prod` to deploy to production.

### Option B: Using GitHub (Recommended)
1. Push your code to a GitHub repository.
2. Go to [Vercel Dashboard](https://vercel.com/dashboard) and click **"New Project"**.
3. Import your repository.
4. Add the environment variables listed above.
5. Click **"Deploy"**.

## 4. Production Optimizations
The current setup in `vercel.json` and `main.py` is already optimized for Vercel:
- **CORS**: Controlled via `ALLOWED_ORIGINS` to keep your API secure.
- **Routing**: All traffic is routed to `api/index.py`, which initializes the FastAPI app.
- **Database**: MongoDB connections are handled by `db.py`.

## 5. Connecting your Frontend
Once deployed, Vercel will give you a URL (e.g., `https://piko-api.vercel.app`).
- Update your frontend's `API_BASE_URL` to point to this URL.
- Ensure your frontend URL is added to the `ALLOWED_ORIGINS` in your Vercel project settings.

> [!NOTE]
> Streamlit (`app.py`) is intended for local development and testing. For a production frontend, we recommend using a framework like Next.js that consumes the FastAPI endpoints.
