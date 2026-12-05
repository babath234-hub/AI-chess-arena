# AI Chess Arena

A chess arena for testing language models through move-only prompts.

## Current starter features
- Responsive chessboard with legal human moves
- Move history, board flip, and new-game controls
- Flask backend with health and provider-key presence checks
- Provider checks never expose secret values

## Run locally
1. Install Python 3.11 or newer.
2. Create a virtual environment.
3. Run `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and add keys only to your local private environment.
5. Run `python app.py` and open http://127.0.0.1:10000.

## Render
Create a new Web Service from this repository. Render can use the included `render.yaml`. Add provider secrets under the service's Environment settings.

## Planned next step
Implement persistent per-game provider conversations. Each model receives the initial chess instructions and starting position once. On later turns it receives only a short turn prompt, not updated FEN, board state, legal moves, or move history. Human moves remain legal. AI output parsing and the permissive illegal-move interpreter will be implemented separately.

Never commit real API keys. Do not expose keys in browser JavaScript.
