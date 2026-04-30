# Lead Processing Engine

A Flask Multi-Lead Hub that pulls the latest 20 Gmail leads, analyzes them with OpenAI `gpt-4o-mini`, persists lead history in Vercel-managed Postgres/Neon, and creates professional Gmail drafts for every lead scoring 4 or higher.

## Production Setup

1. Deploy the `lead-engine` folder to Vercel.
2. Add a Neon Postgres store from the Vercel Marketplace and expose `DATABASE_URL`.
3. Set `OPENAI_API_KEY`, `FLASK_SECRET_KEY`, `GOOGLE_OAUTH_CLIENT_SECRETS`, and `GOOGLE_REDIRECT_URI`.
4. In Google Cloud Console, register `https://your-project.vercel.app/oauth2callback`.
5. Visit the app, connect Google, then click `Process Latest Leads`.

The app requests Gmail read and compose scopes. It creates drafts only; it never sends emails automatically.
