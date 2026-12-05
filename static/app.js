(() => {
  const game = new Chess();
  const boardEl = document.getElementById("board");
  const movesEl = document.getElementById("moves");
  const statusEl = document.getElementById("gameStatus");
  const hintEl = document.getElementById("selectionHint");
  const countEl = document.getElementById("moveCount");
  let selected = null;
  let legalTargets = [];
  let flipped = false;
  const glyphs = { w:{k:"♔",q:"♕",r:"♖",b:"♗",n:"♘",p:"♙"}, b:{k:"♚",q:"♛",r:"♜",b:"♝",n:"♞",p:"♟"} };

  function render() {
    boardEl.innerHTML = "";
    const files = flipped ? "hgfedcba" : "abcdefgh";
    const ranks = flipped ? "12345678" : "87654321";
    for (const rank of ranks) for (const file of files) {
      const square = file + rank;
      const piece = game.get(square);
      const el = document.createElement("button");
      el.type = "button";
      el.className = "square " + ((files.indexOf(file) + ranks.indexOf(rank)) % 2 ? "dark" : "light");
      el.setAttribute("aria-label", square + (piece ? " " + piece.color + " " + piece.type : ""));
      if (square === selected) el.classList.add("selected");
      if (legalTargets.includes(square)) el.classList.add(piece ? "capture" : "legal");
      el.textContent = piece ? glyphs[piece.color][piece.type] : "";
      el.addEventListener("click", () => clickSquare(square));
      boardEl.appendChild(el);
    }
    renderMoves();
    if (game.game_over()) {
      statusEl.textContent = game.in_checkmate() ? "Checkmate" : game.in_draw() ? "Draw" : "Game over";
    } else {
      statusEl.textContent = game.turn() === "w" ? "White to move" : "Black to move";
    }
  }
  function clickSquare(square) {
    const piece = game.get(square);
    if (!selected) {
      if (!piece || piece.color !== game.turn()) return;
      selected = square;
      legalTargets = game.moves({square, verbose:true}).map(m => m.to);
      hintEl.textContent = legalTargets.length ? "Choose a highlighted destination." : "No legal moves for that piece.";
      render(); return;
    }
    if (square === selected) { selected = null; legalTargets = []; render(); return; }
    const move = game.move({from:selected,to:square,promotion:"q"});
    if (!move && piece && piece.color === game.turn()) {
      selected = square;
      legalTargets = game.moves({square,verbose:true}).map(m => m.to);
      render(); return;
    }
    selected = null; legalTargets = [];
    if (move) hintEl.textContent = move.san + " played. AI move connection is the next build step.";
    else hintEl.textContent = "That move isn't legal. Choose a highlighted square.";
    render();
  }
  function renderMoves() {
    const history = game.history();
    countEl.textContent = history.length + (history.length === 1 ? " move" : " moves");
    movesEl.innerHTML = "";
    if (!history.length) {
      const li = document.createElement("li"); li.className = "empty"; li.textContent = "Moves will appear here."; movesEl.appendChild(li); return;
    }
    for (let i=0;i<history.length;i+=2) {
      const li = document.createElement("li");
      li.textContent = Math.floor(i/2+1) + ". " + history[i] + (history[i+1] ? "   " + history[i+1] : "");
      movesEl.appendChild(li);
    }
  }
  document.getElementById("resetBtn").addEventListener("click", () => { game.reset(); selected=null; legalTargets=[]; hintEl.textContent="New game started. White moves first."; render(); });
  document.getElementById("flipBtn").addEventListener("click", () => { flipped=!flipped; render(); });
  document.getElementById("startBtn").addEventListener("click", async () => {
    const provider = document.getElementById("provider").value;
    const mode = document.getElementById("mode").value;
    try {
      const response = await fetch("/api/providers");
      const keys = await response.json();
      const configured = keys[provider];
      hintEl.textContent = configured
        ? provider + " key detected. Provider gameplay is the next integration step."
        : provider + " key isn't configured on the server yet. Add it in Render environment variables.";
      if (mode === "spectate") hintEl.textContent = "AI vs AI selected. Connect both provider keys in the next integration step.";
    } catch { hintEl.textContent = "Couldn't check provider settings. Please try again."; }
  });
  render();
})();