# AI Chess Arena

A Flask chess arena for playing against six AI providers or watching two providers play each other.

## Modes

- **You vs AI:** you play White using legal chess moves; the selected provider plays Black.
- **AI vs AI:** choose a White provider and a Black provider and watch them play.
- **Permissive AI moves:** AI moves are not checked for chess legality. If an AI names an empty source square, the piece type it returned appears on the destination square. AI moves are still recorded in the move list.

## Six supported providers

OpenAI, Google Gemini, Groq, OpenRouter, Cloudflare Workers AI, and Cohere.

## Provider configuration

Set the provider API keys as **server-side environment variables** in Render. Cloudflare also requires `CLOUDFLARE_ACCOUNT_ID`. Optional model environment variables let you change the default model IDs; see `.env.example`.

Never put real API keys in GitHub, browser JavaScript, or chat messages. Do not enable paid API billing or use paid API credits without a parent or guardian's permission. Provider availability, model IDs, rate limits, and pricing can change; a key being present does not guarantee the provider account can call the selected model.

## AI memory behavior

Each AI has its own server-side conversation for the game. The initial prompt contains the starting position and rules once. On later turns, that AI receives only `Your turn. Make a chess move.` The server retains the provider conversation history and does not send updated board positions or move lists to the AI.

## Run locally

```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
cp .env.example .env
python app.py
```

Add real secrets to your local `.env` file only (it is gitignored), or to Render's environment settings. The site uses `PORT` supplied by Render.
