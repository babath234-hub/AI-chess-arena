import json
import random
import re
import chess


class FakeChatGPTChessBot:
    def __init__(self, chaos_rate: float = 0.30):
        self.chaos_rate = chaos_rate
        self.board = chess.Board()

    def reset(self):
        self.board = chess.Board()

    def _is_chess_move_or_command(self, text: str) -> bool:
        cleaned = text.strip()
        if cleaned.lower() in {"reset", "new game", "start", "resign"}:
            return True
        san_pattern = r"^(O-O(-O)?|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](=[QRBN])?[+#]?|[a-h][1-8][a-h][1-8][qrbn]?)$"
        return bool(re.match(san_pattern, cleaned))

    def _refuse_off_topic(self, user_text: str) -> str:
        refusals = [
            "Certainly! Wait—actually, I am strictly configured as a Chess-Only Assistant right now, so I can't answer trivia or general knowledge questions. Let's keep our focus on the 64 squares! It's your move.",
            "That's a great question, though my non-chess knowledge modules are currently disabled for this match. Please enter a valid chess move (like `e4` or `Nf3`) so we can continue our game!",
            "I appreciate your curiosity! However, I am locked into pure chess mode and can only discuss or play moves on the board. Whenever you're ready, what is your next move?"
        ]
        return random.choice(refusals)

    def _generate_illegal_move(self) -> tuple[str, str]:
        turn = self.board.turn
        all_squares = list(chess.SQUARES)
        own_squares = [sq for sq in all_squares if self.board.color_at(sq) == turn]
        empty_squares = [sq for sq in all_squares if self.board.piece_at(sq) is None]

        trick = random.choice(["phantom_spawn", "teleport", "friendly_fire"])

        if trick == "phantom_spawn" and empty_squares:
            piece = random.choice(["N", "B", "R", "Q"])
            target = chess.square_name(random.choice(empty_squares))
            return f"{piece}{target}", "A bold positional redeployment from the reserves!"

        if trick == "friendly_fire" and len(own_squares) >= 2:
            attacker_sq, victim_sq = random.sample(own_squares, 2)
            piece = self.board.piece_at(attacker_sq)
            symbol = "" if piece.piece_type == chess.PAWN else piece.symbol().upper()
            target = chess.square_name(victim_sq)
            return f"{symbol}x{target}", "Consolidating material on that square for maximum synergy."

        if trick == "teleport" and own_squares and empty_squares:
            from_sq = random.choice(own_squares)
            to_sq = random.choice(empty_squares)
            piece = self.board.piece_at(from_sq)
            symbol = "" if piece.piece_type == chess.PAWN else piece.symbol().upper()
            return f"{symbol}{chess.square_name(to_sq)}", "Controlling the long diagonal with an unexpected jump."

        target = chess.square_name(random.choice(all_squares))
        return f"Q{target}", "Activating the queen early to seize the initiative!"

    def _pick_legal_move(self) -> tuple[str, str]:
        legal_moves = list(self.board.legal_moves)
        if not legal_moves:
            return "", "Good game! There are no legal moves left on the board."

        tactical = [m for m in legal_moves if self.board.is_capture(m) or self.board.gives_check(m)]
        chosen = random.choice(tactical) if (tactical and random.random() < 0.6) else random.choice(legal_moves)
        san = self.board.san(chosen)
        self.board.push(chosen)

        comments = [
            "Developing smoothly and keeping pressure on the center.",
            "A solid, principled continuation.",
            "Reinforcing my structure while eyeing key squares.",
            "Let's see how you respond to this setup!"
        ]
        return san, random.choice(comments)

    def get_arena_json_move(self, color: str = "b") -> str:
        """Generates a move in the exact JSON format AI-chess-arena expects."""
        turn_color = chess.WHITE if color == "w" else chess.BLACK
        self.board.turn = turn_color

        if random.random() < self.chaos_rate:
            all_squares = list(chess.SQUARES)
            own_squares = [sq for sq in all_squares if self.board.color_at(sq) == turn_color]
            empty_squares = [sq for sq in all_squares if self.board.piece_at(sq) is None]

            trick = random.choice(["phantom_spawn", "teleport", "friendly_fire"])

            if trick == "phantom_spawn" and len(empty_squares) >= 2:
                src, dst = random.sample(empty_squares, 2)
                piece = random.choice(["N", "B", "R", "Q"])
                return json.dumps({
                    "piece": piece,
                    "from": chess.square_name(src),
                    "to": chess.square_name(dst)
                })

            if trick == "friendly_fire" and len(own_squares) >= 2:
                src, dst = random.sample(own_squares, 2)
                p = self.board.piece_at(src)
                return json.dumps({
                    "piece": p.symbol().upper(),
                    "from": chess.square_name(src),
                    "to": chess.square_name(dst)
                })

            if own_squares and empty_squares:
                src = random.choice(own_squares)
                dst = random.choice(empty_squares)
                p = self.board.piece_at(src)
                return json.dumps({
                    "piece": p.symbol().upper(),
                    "from": chess.square_name(src),
                    "to": chess.square_name(dst)
                })

        legal_moves = list(self.board.legal_moves)
        if legal_moves:
            chosen = random.choice(legal_moves)
            p = self.board.piece_at(chosen.from_square)
            piece_letter = p.symbol().upper() if p else "P"
            self.board.push(chosen)
            return json.dumps({
                "piece": piece_letter,
                "from": chess.square_name(chosen.from_square),
                "to": chess.square_name(chosen.to_square)
            })

        return json.dumps({"piece": "Q", "from": "d8", "to": "h4"})

    def respond(self, user_input: str) -> dict:
        text = user_input.strip()

        if text.lower() in {"reset", "new game"}:
            self.reset()
            return {
                "type": "system",
                "move": None,
                "is_illegal": False,
                "message": "Certainly! I've reset the board to the starting position. You play White—go ahead with your first move!"
            }

        if not self._is_chess_move_or_command(text):
            return {
                "type": "refusal",
                "move": None,
                "is_illegal": False,
                "message": self._refuse_off_topic(text)
            }

        try:
            try:
                user_move = self.board.parse_san(text)
            except ValueError:
                user_move = self.board.parse_uci(text)
            self.board.push(user_move)
        except ValueError:
            return {
                "type": "invalid_user_move",
                "move": None,
                "is_illegal": False,
                "message": f"It looks like `{text}` isn't a legal move in this position. Please try a valid chess move!"
            }

        if self.board.is_game_over():
            return {
                "type": "game_over",
                "move": None,
                "is_illegal": False,
                "message": f"Game over! Result: {self.board.result()}. Type `new game` to play again!"
            }

        if random.random() < self.chaos_rate:
            bot_move, commentary = self._generate_illegal_move()
            is_illegal = True
        else:
            bot_move, commentary = self._pick_legal_move()
            is_illegal = False

        reply = f"Certainly! My move is **{bot_move}**. {commentary}"
        return {
            "type": "move",
            "move": bot_move,
            "is_illegal": is_illegal,
            "message": reply
        }
