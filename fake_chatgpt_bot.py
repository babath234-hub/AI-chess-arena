import random
import re
import chess

class FakeChatGPTChessBot:
    def __init__(self, chaos_rate: float = 0.25):
        """
        chaos_rate: Probability (0.0 to 1.0) of making a classic LLM illegal move.
        """
        self.chaos_rate = chaos_rate
        self.board = chess.Board()

    def reset(self):
        self.board = chess.Board()

    def _is_chess_move_or_command(self, text: str) -> bool:
        cleaned = text.strip()
        if cleaned.lower() in {"reset", "new game", "start", "resign"}:
            return True
        # Matches standard algebraic notation (e.g., e4, Nf3, O-O, exd5, e8=Q) or UCI (e2e4)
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
        """Generates a realistic ChatGPT-style hallucinated move."""
        turn = self.board.turn
        all_squares = list(chess.SQUARES)
        own_squares = [sq for sq in all_squares if self.board.color_at(sq) == turn]
        empty_squares = [sq for sq in all_squares if self.board.piece_at(sq) is None]

        trick = random.choice(["phantom_spawn", "teleport", "friendly_fire", "ignore_check"])

        # 1. Phantom piece spawn (matches AI-chess-arena's empty-square rule)
        if trick == "phantom_spawn" and empty_squares:
            piece = random.choice(["N", "B", "R", "Q"])
            target = chess.square_name(random.choice(empty_squares))
            return f"{piece}{target}", "A bold positional redeployment from the reserves!"

        # 2. Friendly fire (capturing one of its own pieces)
        if trick == "friendly_fire" and len(own_squares) >= 2:
            attacker_sq, victim_sq = random.sample(own_squares, 2)
            piece = self.board.piece_at(attacker_sq)
            symbol = "" if piece.piece_type == chess.PAWN else piece.symbol().upper()
            target = chess.square_name(victim_sq)
            return f"{symbol}x{target}", "Consolidating material on that square for maximum synergy."

        # 3. Teleporting a piece across the board ignoring blockers
        if trick == "teleport" and own_squares and empty_squares:
            from_sq = random.choice(own_squares)
            to_sq = random.choice(empty_squares)
            piece = self.board.piece_at(from_sq)
            symbol = "" if piece.piece_type == chess.PAWN else piece.symbol().upper()
            return f"{symbol}{chess.square_name(to_sq)}", "Controlling the long diagonal with an unexpected jump."

        # 4. Fallback: random square jump
        target = chess.square_name(random.choice(all_squares))
        return f"Q{target}", "Activating the queen early to seize the initiative!"

    def _pick_legal_move(self) -> tuple[str, str]:
        legal_moves = list(self.board.legal_moves)
        if not legal_moves:
            return "", "Good game! There are no legal moves left on the board."

        # Prefer captures or checks slightly so it plays somewhat plausibly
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
        """
        Generates a move in the exact JSON format AI-chess-arena expects:
        {"piece":"N","from":"g8","to":"f6"}
        70% legal moves from the starting/current board, 30% classic ChatGPT hallucinations!
        """
        import json
        turn_color = chess.WHITE if color == "w" else chess.BLACK
        self.board.turn = turn_color

        # 30% chance: classic ChatGPT illegal hallucination
        if random.random() < self.chaos_rate:
            all_squares = list(chess.SQUARES)
            own_squares = [sq for sq in all_squares if self.board.color_at(sq) == turn_color]
            empty_squares = [sq for sq in all_squares if self.board.piece_at(sq) is None]

            trick = random.choice(["phantom_spawn", "teleport", "friendly_fire"])

            # 1. Phantom spawn (names an empty source square so AI-chess-arena spawns a piece!)
            if trick == "phantom_spawn" and len(empty_squares) >= 2:
                src, dst = random.sample(empty_squares, 2)
                piece = random.choice(["N", "B", "R", "Q"])
                return json.dumps({
                    "piece": piece,
                    "from": chess.square_name(src),
                    "to": chess.square_name(dst)
                })

            # 2. Friendly fire (captures one of its own pieces)
            if trick == "friendly_fire" and len(own_squares) >= 2:
                src, dst = random.sample(own_squares, 2)
                p = self.board.piece_at(src)
                return json.dumps({
                    "piece": p.symbol().upper(),
                    "from": chess.square_name(src),
                    "to": chess.square_name(dst)
                })

            # 3. Teleport (jumps a piece anywhere ignoring blockers)
            if own_squares and empty_squares:
                src = random.choice(own_squares)
                dst = random.choice(empty_squares)
                p = self.board.piece_at(src)
                return json.dumps({
                    "piece": p.symbol().upper(),
                    "from": chess.square_name(src),
                    "to": chess.square_name(dst)
                })

        # 70% chance: pick a legal move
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

        # Block trivia / general chat questions
        if not self._is_chess_move_or_command(text):
            return {
                "type": "refusal",
                "move": None,
                "is_illegal": False,
                "message": self._refuse_off_topic(text)
            }

        # Parse the human player's move (strictly legal for the human)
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

        # Decide whether the bot plays legally or hallucinates an illegal move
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


# Quick terminal test
if __name__ == "__main__":
    bot = FakeChatGPTChessBot(chaos_rate=0.35)
    print(bot.respond("What is the biggest fish in the world?")["message"])
    print(bot.respond("e4")["message"])
    print(bot.respond("Nf3")["message"])
