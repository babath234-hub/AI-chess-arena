(() => {
  const boardEl = document.getElementById("board");
  const movesEl = document.getElementById("moves");
  const statusEl = document.getElementById("gameStatus");
  const hintEl = document.getElementById("selectionHint");
  const countEl = document.getElementById("moveCount");
  const modeEl = document.getElementById("mode");
  const whiteEl = document.getElementById("whiteProvider");
  const blackEl = document.getElementById("blackProvider");
  const startBtn = document.getElementById("startBtn");
  const pauseBtn = document.getElementById("pauseBtn");
  const glyphs = { w:{k:"♔",q:"♕",r:"♖",b:"♗",n:"♘",p:"♙"}, b:{k:"♚",q:"♛",r:"♜",b:"♝",n:"♞",p:"♟"} };
  let gameId = null, board = [], turn = "w", moves = [], selected = null, legalTargets = [], flipped = false, running = false, busy = false, mode = "human", winner = null;


  function compress(row) {
    let out = "", empty = 0;
    for (const p of row) { if (p === ".") empty++; else { if (empty) out += empty; empty = 0; out += p; } }
    return out + (empty || "");
  }
  function fen() { return board.map(compress).join("/") + (turn === "w" ? " w " : " b ") + "- - 0 1"; }
  function chessPosition() { try { const c = new Chess(); return c.load(fen()) ? c : null; } catch { return null; } }
  function squareAt(r,c) { return "abcdefgh"[c] + (8-r); }
  function pieceAt(sq) { const r=8-Number(sq[1]), c=sq.charCodeAt(0)-97; return board[r]?.[c] || "."; }

  function render() {
    boardEl.innerHTML = "";
    const ranks = flipped ? [0,1,2,3,4,5,6,7] : [7,6,5,4,3,2,1,0];
    const files = flipped ? [7,6,5,4,3,2,1,0] : [0,1,2,3,4,5,6,7];
    for (const r of ranks) for (const c of files) {
      const sq = squareAt(r,c), p = board[r]?.[c] || ".", color = p === "." ? null : (p === p.toUpperCase() ? "w" : "b");
      const el = document.createElement("button");
      el.type = "button"; el.className = "square " + ((r+c)%2 ? "dark" : "light");
      if (sq === selected) el.classList.add("selected");
      if (legalTargets.includes(sq)) el.classList.add(p !== "." ? "capture" : "legal");
      el.textContent = p === "." ? "" : glyphs[color][p.toLowerCase()];
      el.setAttribute("aria-label", sq + (p === "." ? " empty" : " " + (color === "w" ? "White " : "Black ") + p));
      el.addEventListener("click", () => clickSquare(sq));
      boardEl.appendChild(el);
    }
      renderMoves();
    if (winner) {
      statusEl.textContent = "🏆 " + winner + " wins! Enemy King captured!";
    } else {
      statusEl.textContent = !gameId ? "Ready to start" : (busy ? "AI is thinking…" : (running ? (turn === "w" ? "White AI to move" : "Black AI to move") : (mode === "human" && turn === "w" ? "Your turn (White)" : (turn === "w" ? "White to move" : "Black to move"))));
    }
  }

  }
  function renderMoves() {
    countEl.textContent = moves.length + (moves.length === 1 ? " move" : " moves");
    movesEl.innerHTML = "";
    if (!moves.length) { const li=document.createElement("li");li.className="empty";li.textContent="Moves will appear here.";movesEl.appendChild(li);return; }
    moves.forEach((m,i) => {
      const li=document.createElement("li");
      const label = m.provider + ": " + (m.piece || "?") + " " + m.from + " → " + m.to + (m.created ? " (piece appeared)" : "");
      li.textContent = (i+1)+". "+label; movesEl.appendChild(li);
    });
  }
   function setState(data) {
    board = data.board; turn = data.turn; moves = data.moves || moves; selected=null; legalTargets=[];
    if (data.winner) winner = data.winner;
    render();
  }

  function clickSquare(square) {
    if (!gameId || mode !== "human" || turn !== "w" || busy || running || winner) return;
    const p = pieceAt(square);
    if (!selected) {
      if (p === "." || p !== p.toUpperCase()) return;
      const c = chessPosition();
      if (!c) { hintEl.textContent = "The AI has made the position too unusual for standard legal-move checking. Start a new game to continue with legal human moves."; return; }
      selected=square; legalTargets=c.moves({square,verbose:true}).map(m=>m.to);
      // Also highlight Black's king ('k') if any square next to it or attacked by this piece is available
      for (let r = 0; r < 8; r++) for (let col = 0; col < 8; col++) {
        if (board[r][col] === "k") legalTargets.push(squareAt(r, col));
      }
      hintEl.textContent=legalTargets.length?"Choose a highlighted legal destination.":"No legal moves for that piece."; render(); return;
    }
    if (square === selected) { selected=null;legalTargets=[];render();return; }
    const isKingCapture = pieceAt(square) === "k";
    const c=chessPosition();
    if (!c && !isKingCapture) { selected=null;legalTargets=[];render();return; }
    const move = isKingCapture ? true : c.move({from:selected,to:square,promotion:"q"});
    if (!move) {
      if (p !== "." && p === p.toUpperCase()) { selected=square;legalTargets=c.moves({square,verbose:true}).map(m=>m.to);render(); }
      else { hintEl.textContent="That move is not legal. Choose a highlighted square."; }
      return;
    }
    const from=selected, to=square, piece=pieceAt(from);
    const sr=8-Number(from[1]),sc=from.charCodeAt(0)-97,tr=8-Number(to[1]),tc=to.charCodeAt(0)-97;
    board[tr]=board[tr].slice(0,tc)+piece+board[tr].slice(tc+1);
    board[sr]=board[sr].slice(0,sc)+"."+board[sr].slice(sc+1);
    turn="b"; selected=null;legalTargets=[];hintEl.textContent="Your move played. Waiting for the AI…";render();
    send("/api/game/human-move",{game_id:gameId,from,to}).then(data=>{
      setState(data);
      if (data.finished || data.winner) {
        running = false; pauseBtn.disabled = true;
        if (data.winner) hintEl.textContent = "Victory! You captured the Black King!";
        return;
      }
      return aiTurn();
    }).catch(showError);
  }

  async function send(url,body) {
    const response=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    const data=await response.json();
    if(!response.ok) throw new Error(data.error || "Request failed.");
    return data;
  }
  function showError(err) { busy=false;running=false;pauseBtn.disabled=true;hintEl.textContent=err.message;statusEl.textContent="Paused — check setup";render(); }
  async function aiTurn() {
    if (!gameId) return;
    busy=true;render();
    try {
      const data=await send("/api/game/ai-turn",{game_id:gameId});
      setState(data);
      const m=data.move;
      hintEl.textContent=m.provider+" played "+m.piece+" "+m.from+" to "+m.to+(m.created ? " (a piece appeared on the destination)." : "."); 
      busy=false;render();
         if (mode==="spectate" && running && !data.finished) { await new Promise(resolve=>setTimeout(resolve,850)); return aiTurn(); }
      if (data.finished) {
        running=false;pauseBtn.disabled=true;
        if (data.winner) {
          winner = data.winner;
          hintEl.textContent = "Game over! " + data.winner + " captured the enemy King!";
          render();
        } else {
          statusEl.textContent="Match reached the 200-move limit";
        }
      }

    } catch(err) { showError(err); }
  }
  modeEl.addEventListener("change",()=>{
    const watching=modeEl.value==="spectate";
    document.getElementById("whiteLabel").textContent=watching?"White AI":"Your opponent";
    document.getElementById("blackLabel").textContent="Black AI";
    blackEl.disabled=false;
    document.getElementById("blackLabel").hidden=!watching;
    blackEl.hidden=!watching;
    hintEl.textContent=watching?"Choose two AIs to watch them play.":"You play White against the selected AI as Black.";
  });
  modeEl.dispatchEvent(new Event("change"));
  startBtn.addEventListener("click",async()=>{
    running=false;busy=true;winner=null;startBtn.disabled=true;pauseBtn.disabled=true;mode=modeEl.value;

    hintEl.textContent="Starting game and checking provider settings…";
    try {
      const data=await send("/api/game/start",{mode,white:whiteEl.value,black: mode==="human"?whiteEl.value:blackEl.value});
      gameId=data.game_id;setState(data);busy=false;startBtn.disabled=false;
      if(mode==="spectate"){running=true;pauseBtn.disabled=false;hintEl.textContent=whiteEl.value+" vs "+blackEl.value+" — both AIs receive only their own conversation history.";await aiTurn();}
      else {hintEl.textContent="You are White. Make a legal move; "+whiteEl.value+" will reply.";statusEl.textContent="Your turn (White)";}
      render();
    } catch(err){busy=false;startBtn.disabled=false;showError(err);}
  });
  pauseBtn.addEventListener("click",async()=>{
    running=false;pauseBtn.disabled=true;
    if(gameId) await send("/api/game/stop",{game_id:gameId}).catch(()=>{});
    hintEl.textContent="AI-vs-AI match paused.";
    statusEl.textContent="Paused";
  });
  document.getElementById("resetBtn").addEventListener("click",async()=>{
    running=false;busy=false;winner=null;gameId=null;board=["rnbqkbnr","pppppppp","........","........","........","........","PPPPPPPP","RNBQKBNR"];turn="w";moves=[];selected=null;legalTargets=[];pauseBtn.disabled=true;hintEl.textContent="Choose providers and start a new game.";render();

  });
  document.getElementById("flipBtn").addEventListener("click",()=>{flipped=!flipped;render();});
  board=["rnbqkbnr","pppppppp","........","........","........","........","PPPPPPPP","RNBQKBNR"];
  render();
})();
