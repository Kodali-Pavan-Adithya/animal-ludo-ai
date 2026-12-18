"""
FastAPI Server for Animal Ludo AI
Run locally: uvicorn main:app --reload
Deploy live: Render.com / Railway / Hugging Face Spaces
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ai_engine import choose_ai_move
from game_engine import COLORS, LudoGame

app = FastAPI(
    title="Animal Ludo AI — FastAPI",
    description="Playable Ludo game with Red Lion, Green Frog, Yellow Tiger, and Blue Shark tokens powered by an Explainable Heuristic AI engine.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# In-memory session store (swap for Redis in multi-worker production)
GAMES: Dict[str, LudoGame] = {}


class NewGameRequest(BaseModel):
    mode: str = Field(
        default="1p",
        description="Game mode: '1p' (1 Human vs 3 AI), '2p' (2 Humans vs 2 AI), or 'ai_demo' (4 AI bots)",
    )
    ai_difficulty: str = Field(
        default="hard",
        description="AI difficulty: 'easy', 'medium', or 'hard'",
    )


class MoveRequest(BaseModel):
    token_id: int = Field(..., ge=0, le=3)


def _get_game_or_404(game_id: str) -> LudoGame:
    game = GAMES.get(game_id)
    if not game:
        raise HTTPException(status_code=404, detail=f"Game '{game_id}' not found.")
    return game


@app.get("/", include_in_schema=False)
def serve_frontend():
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html missing.")
    return FileResponse(str(index_path))


@app.get("/api/health")
def health_check():
    return {"status": "ok", "active_games": len(GAMES)}


@app.post("/api/game/new")
def create_game(req: NewGameRequest):
    if req.mode == "2p":
        player_types = {"red": "human", "green": "ai", "yellow": "human", "blue": "ai"}
    elif req.mode == "ai_demo":
        player_types = {c: "ai" for c in COLORS}
    else:
        player_types = {"red": "human", "green": "ai", "yellow": "ai", "blue": "ai"}

    difficulty = req.ai_difficulty if req.ai_difficulty in {"easy", "medium", "hard"} else "hard"
    game = LudoGame(player_types=player_types, ai_difficulty=difficulty)
    GAMES[game.game_id] = game
    return game.to_dict()


@app.get("/api/game/{game_id}")
def get_game(game_id: str):
    return _get_game_or_404(game_id).to_dict()


@app.post("/api/game/{game_id}/roll")
def roll_dice(game_id: str):
    game = _get_game_or_404(game_id)
    try:
        return game.roll_dice()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/game/{game_id}/move")
def make_move(game_id: str, req: MoveRequest):
    game = _get_game_or_404(game_id)
    try:
        res = game.apply_move(req.token_id)
        return {
            "move": {
                "color": res.color,
                "token_id": res.token_id,
                "old_progress": res.old_progress,
                "new_progress": res.new_progress,
                "captured": res.captured,
                "reached_home": res.reached_home,
                "bonus_turn": res.bonus_turn,
                "winner": res.winner,
            },
            "state": game.to_dict(),
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/game/{game_id}/ai-step")
def run_ai_step(game_id: str):
    """Execute one full AI decision step (roll if needed, then pick & apply best move)."""
    game = _get_game_or_404(game_id)
    if game.winner:
        return {"ai_decision": None, "state": game.to_dict()}

    acting_color = game.current_color
    roll_info: Optional[Dict] = None
    if game.phase == "roll":
        roll_info = game.roll_dice()
        if not roll_info["valid_moves"]:
            return {
                "acting_color": acting_color,
                "dice": roll_info["dice"],
                "forfeited": roll_info["forfeited"],
                "ai_decision": None,
                "state": game.to_dict(),
            }

    decision = choose_ai_move(game)
    if decision is None:
        return {"acting_color": acting_color, "ai_decision": None, "state": game.to_dict()}

    dice_used = game.dice_value
    move_res = game.apply_move(decision.token_id)
    return {
        "acting_color": acting_color,
        "dice": dice_used,
        "ai_decision": {
            "token_id": decision.token_id,
            "score": decision.score,
            "reason": decision.reason,
            "candidates": decision.candidates,
        },
        "move": {
            "old_progress": move_res.old_progress,
            "new_progress": move_res.new_progress,
            "captured": move_res.captured,
            "reached_home": move_res.reached_home,
            "bonus_turn": move_res.bonus_turn,
        },
        "state": game.to_dict(),
    }
