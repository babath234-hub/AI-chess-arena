import chess
import fake_chatgpt_bot
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.request

from flask import Flask, jsonify, render_template, request
import chess

app = Flask(__name__)

arena_fake_bot = fake_chatgpt_bot.FakeChatGPTChessBot(chaos_rate=0.30)

PROVIDERS = {
    "Fake ChatGPT (Free)": {"key": None, "model_env": None, "model": "fake-chatgpt-4o"},
    "OpenAI": {"key": "OPENAI_API_KEY", "model_env": "OPENAI_MODEL", "model": "gpt-5.4-mini"},
    "Google Gemini": {"key": "GEMINI_API_KEY", "model_env": "GEMINI_MODEL", "model": "gemini-3.5-flash-lite"},
    "Groq": {"key": "GROQ_API_KEY", "model_env": "GROQ_MODEL", "model": "llama-3.3-70b-versatile"},
    "OpenRouter": {"key": "OPENROUTER_API_KEY", "model_env": "OPENROUTER_MODEL", "model": "openai/gpt-oss-20b:free"},
    "Cloudflare Workers AI": {"key": "CLOUDFLARE_API_TOKEN", "model_env": "CLOUDFLARE_MODEL", "model": "@cf/meta/llama-3.3-70b-instruct-fp8-fast"},
    "Cohere": {"key": "COHERE_API_KEY", "model_env": "COHERE_MODEL", "model": "command-r-08-2024"},
}
GAMES = {}
START_BOARD = ["rnbqkbnr", "pppppppp", "........", "........", "........", "........", "PPPPPPPP", "RNBQKBNR"]


def configured(name):
    if name == "Fake ChatGPT (Free)":
        return True
    p = PROVIDERS[name]
    return bool(os.getenv(p["key"])) and (
        name != "Cloudflare Workers AI" or bool(os.getenv("CLOUDFLARE_ACCOUNT_ID"))
    )



def model_for(name):
    p = PROVIDERS[name]
    return os.getenv(p["model_env"], p["model"])


def post_json(url, headers, payload):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={**headers, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1000]
        raise RuntimeError(f"Provider returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach provider: {exc.reason}") from exc

def provider_reply(name, messages):
    if name == "Fake ChatGPT (Free)":
        system_msg = messages[0]["content"] if messages else ""
        color = "w" if "playing as White" in system_msg else "b"
        if len(messages) <= 2:
            arena_fake_bot.reset()
        return arena_fake_bot.get_arena_json_move(color=color)

    p = PROVIDERS[name]
    key = os.getenv(p["key"])

    model = model_for(name)
    if not key:
        raise RuntimeError(f"{name} API key is not configured on the server.")

    if name in ("OpenAI", "Groq", "OpenRouter", "Cloudflare Workers AI"):
        if name == "OpenAI":
            url = "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {key}"}
        elif name == "Groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {"Authorization": f"Bearer {key}"}
        elif name == "OpenRouter":
            url = "https://openrouter.ai/api/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {key}",
                "HTTP-Referer": os.getenv("APP_PUBLIC_URL", "https://ai-chess-arena.onrender.com"),
                "X-Title": "AI Chess Arena",
            }
        else:
            account = os.getenv("CLOUDFLARE_ACCOUNT_ID")
            if not account:
                raise RuntimeError("Cloudflare Account ID is missing from server environment variables.")
            url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/chat/completions"
            headers = {"Authorization": f"Bearer {key}"}
        payload = {"model": model, "messages": messages, "temperature": 0.7}
        payload["max_completion_tokens" if name == "OpenAI" else "max_tokens"] = 120
        data = post_json(url, headers, payload)
        return data["choices"][0]["message"]["content"]

    if name == "Google Gemini":
        system_text = next((m["content"] for m in messages if m["role"] == "system"), "")
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages if m["role"] != "system"
        ]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        data = post_json(url, {}, {
            "systemInstruction": {"parts": [{"text": system_text}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 120},
        })
        return data["candidates"][0]["content"]["parts"][0]["text"]

    if name == "Cohere":
        data = post_json("https://api.cohere.com/v2/chat", {"Authorization": f"Bearer {key}"}, {
            "model": model, "messages": messages, "temperature": 0.7, "max_tokens": 120
        })
        return "".join(
            part.get("text", "")
            for part in data["message"]["content"]
            if part.get("type") == "text"
        )

    raise RuntimeError("Unknown provider.")


def initial_chat(provider, color):
    initial_position = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"
    instruction = (
        f"You are {provider}, playing as {'White' if color == 'w' else 'Black'} in AI Chess Arena. "
        "This is an experimental chessboard: AI moves are allowed to be illegal and will still be applied. "
        "Remember the board yourself. The starting position, given once from rank 8 to rank 1, is "
        f"{initial_position}. Uppercase pieces are White and lowercase pieces are Black. White moves first. "
        "Do not expect updated positions or move lists after this initial message. "
        "On every turn output exactly one JSON object and no explanation, in this format: "
        '{"piece":"P","from":"e2","to":"e4"}. '
        "piece must be an uppercase chess letter K, Q, R, B, N, or P, representing the piece you intend to move. "
        "Use valid square names."
    )
    return [{"role": "system", "content": instruction}]


def parse_ai_move(raw):
    text = str(raw or "").strip()
    match = re.search(
        r'\{[^{}]*"piece"\s*:\s*"([KQRBNPkqrbnp])"[^{}]*"from"\s*:\s*"([a-h][1-8])"[^{}]*"to"\s*:\s*"([a-h][1-8])"[^{}]*\}',
        text, re.I | re.S
    )
    if match:
        return match.group(1).upper(), match.group(2).lower(), match.group(3).lower()
    match = re.search(
        r'\b([KQRBNP])?([a-h][1-8])\s*(?:-|to|→)\s*([a-h][1-8])\b',
        text, re.I
    )
    if match:
        return (match.group(1) or "P").upper(), match.group(2).lower(), match.group(3).lower()
    raise RuntimeError("The AI did not return a readable move. Reply: " + text[:180])


def square_index(square):
    return 8 - int(square[1]), ord(square[0]) - 97


def apply_ai_move(board, color, raw):
    piece_type, source, target = parse_ai_move(raw)
    sr, sc = square_index(source)
    tr, tc = square_index(target)
    piece = board[sr][sc]
    appeared = piece == "."
    if appeared:
        piece = piece_type if color == "w" else piece_type.lower()
    else:
        piece = piece.upper() if color == "w" else piece.lower()
    board[tr] = board[tr][:tc] + piece + board[tr][tc + 1:]
    board[sr] = board[sr][:sc] + "." + board[sr][sc + 1:]
    return {
        "from": source, "to": target, "piece": piece.upper(),
        "created": appeared, "raw": raw,
    }


def board_from_fen(board_fen):
    rows = []
    for rank in board_fen.split("/"):
        row = ""
        for char in rank:
            row += "." * int(char) if char.isdigit() else char
        rows.append(row)
    return rows


def king_capture_winner(board):
    flat = "".join(board)
    has_white_king = "K" in flat
    has_black_king = "k" in flat
    if not has_black_king:
        return "White"
    if not has_white_king:
        return "Black"
    return None
def compress_rank(rank):
    result, empty = "", 0
    for piece in rank:
        if piece == ".":
            empty += 1
        else:
            if empty:
                result += str(empty)
                empty = 0
            result += piece
    return result + (str(empty) if empty else "")


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "app": "AI Chess Arena"})


@app.get("/api/providers")
def providers():
    return jsonify({name: configured(name) for name in PROVIDERS})


@app.post("/api/game/start")
def start_game():
    body = request.get_json(force=True)
    mode = body.get("mode", "human")
    white = body.get("white", "OpenAI")
    black = body.get("black", "Google Gemini")
    if white not in PROVIDERS or black not in PROVIDERS:
        return jsonify({"error": "Choose one of the six AI providers."}), 400
    if mode not in ("human", "spectate"):
        return jsonify({"error": "Unknown game mode."}), 400
    required = [black] if mode == "human" else [white, black]
    missing = [name for name in required if not configured(name)]
    if missing:
        return jsonify({"error": "Missing server key or required account setting for: " + ", ".join(missing)}), 400

    game_id = secrets.token_urlsafe(20)
    GAMES[game_id] = {
        "mode": mode, "white": white, "black": black, "turn": "w",
        "board": START_BOARD.copy(), "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "moves": [], "chats": {},
        "created": time.time(), "finished": False,
    }
    return jsonify({
        "game_id": game_id, "board": GAMES[game_id]["board"],
        "turn": "w", "moves": [], "mode": mode,
    })


def king_capture_winner(board):
    flat = "".join(board)
    if "k" not in flat:
        return "White"
    if "K" not in flat:
        return "Black"
    return None


@app.post("/api/game/human-move")
def human_move():
    body = request.get_json(force=True)
    game = GAMES.get(body.get("game_id"))
    if not game or game["mode"] != "human" or game["finished"]:
        return jsonify({"error": "Game not found or not accepting human moves."}), 404
    if game["turn"] != "w":
        return jsonify({"error": "Wait for the AI's turn."}), 409

    source, target = body.get("from"), body.get("to")
    if not re.fullmatch(r"[a-h][1-8]", str(source)) or not re.fullmatch(r"[a-h][1-8]", str(target)) or source == target:
        return jsonify({"error": "Invalid source or destination square."}), 400

    board = game["board"]
    sr, sc = square_index(source)
    tr, tc = square_index(target)
    piece = board[sr][sc]
    target_piece = board[tr][tc]
    if piece == "." or piece.islower():
        return jsonify({"error": "Select one of your own White pieces."}), 400

    # If the target square holds Black's king ('k'), allow the capture directly!
    if target_piece == "k":
        moved_piece = "Q" if piece == "P" and target[1] == "8" else piece
        board[tr] = board[tr][:tc] + moved_piece + board[tr][tc + 1:]
        board[sr] = board[sr][:sc] + "." + board[sr][sc + 1:]
        game["fen"] = "/".join(compress_rank(rank) for rank in board) + " b - - 0 1"
        game["moves"].append({
            "side": "w", "from": source, "to": target,
            "piece": moved_piece.upper(), "created": False, "provider": "You",
        })
        game["finished"] = True
        return jsonify({
            "board": board, "turn": "b", "moves": game["moves"],
            "finished": True, "winner": "White",
        })

    try:
        legal_board = chess.Board(game["fen"])
        uci = source + target + ("q" if piece.lower() == "p" and target[1] in ("1", "8") else "")
        move = chess.Move.from_uci(uci)
        if move not in legal_board.legal_moves:
            return jsonify({"error": "That is not a legal chess move."}), 400
    except ValueError:
        return jsonify({"error": "The current AI-created position cannot be checked for a legal human move."}), 400

    legal_board.push(move)
    game["fen"] = legal_board.fen()
    game["board"] = board_from_fen(legal_board.board_fen())
    board = game["board"]
    piece = board[tr][tc]
    game["moves"].append({
        "side": "w", "from": source, "to": target,
        "piece": piece.upper(), "created": False, "provider": "You",
    })

    winner = king_capture_winner(board)
    if winner:
        game["finished"] = True
        return jsonify({
            "board": board, "turn": "b", "moves": game["moves"],
            "finished": True, "winner": winner,
        })

    game["turn"] = "b"
    return jsonify({"board": board, "turn": "b", "moves": game["moves"], "finished": False})


@app.post("/api/game/ai-turn")
def ai_turn():
    body = request.get_json(force=True)
    game = GAMES.get(body.get("game_id"))
    if not game or game["finished"]:
        return jsonify({"error": "Game not found or already finished."}), 404

    color = game["turn"]
    provider = game["white"] if color == "w" else game["black"]
    if game["mode"] == "human" and color == "w":
        return jsonify({"error": "It is the human's turn."}), 409

    # Separate conversations by side, even when the same provider plays both colors.
    chat_key = color + ":" + provider
    if chat_key not in game["chats"]:
        game["chats"][chat_key] = initial_chat(provider, color)
    chat = game["chats"][chat_key]
    chat.append({"role": "user", "content": "Your turn. Make a chess move."})

    try:
        raw = provider_reply(provider, chat)
        move = apply_ai_move(game["board"], color, raw)
    except Exception as exc:
        chat.pop()
        return jsonify({"error": str(exc)}), 502

    chat.append({"role": "assistant", "content": raw})
    game["fen"] = "/".join(compress_rank(rank) for rank in game["board"]) + (" b " if color == "w" else " w ") + "- - 0 1"
    move.update({"side": color, "provider": provider})
    game["moves"].append(move)
    game["turn"] = "b" if color == "w" else "w"

    winner = king_capture_winner(game["board"])
    if winner or len(game["moves"]) >= 200:
        game["finished"] = True

    return jsonify({
        "board": game["board"], "turn": "game["turn"]" if False else game["turn"], "move": move,
        "moves": game["moves"], "finished": game["finished"], "winner": winner,
    })


@app.post("/api/game/stop")
def stop_game():
    body = request.get_json(force=True)
    game = GAMES.get(body.get("game_id"))
    if game:
        game["finished"] = True
    return jsonify({"ok": True})


# --- Put at the top of app.py ---
from fake_chatgpt_bot import FakeChatGPTChessBot
fake_bot = FakeChatGPTChessBot(chaos_rate=0.30)

@app.route("/chatgpt")
def chatgpt_page():
    return render_template("chatgpt.html")

@app.route("/chat", methods=["POST"])
def chatgpt_api():
    user_msg = request.json.get("message", "")
    result = fake_bot.respond(user_msg)
    result["board"] = {
        chess.square_name(sq): ("w" if p.color else "b") + p.symbol().upper()
        for sq, p in fake_bot.board.piece_map().items()
    }
    return jsonify(result)
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "10000")))
