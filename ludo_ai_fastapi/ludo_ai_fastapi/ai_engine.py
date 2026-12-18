"""
Explainable Heuristic AI Engine for Ludo
Provides Easy (Random), Medium (Greedy), and Hard (Tactical Risk-Reward) agents
with transparent move scoring so users and interviewers can inspect AI reasoning.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Optional

from game_engine import (
    COLORS,
    HOME_PROGRESS,
    SAFE_TRACK_INDICES,
    LudoGame,
    progress_to_track_index,
)


@dataclass
class AIDecision:
    token_id: int
    score: float
    reason: str
    candidates: List[Dict]


def _is_in_danger(game: LudoGame, color: str, track_idx: Optional[int]) -> bool:
    """Return True if an opponent token is 1..6 steps behind `track_idx` on a non-safe cell."""
    if track_idx is None or track_idx in SAFE_TRACK_INDICES:
        return False
    for opp_color in COLORS:
        if opp_color == color:
            continue
        for opp_prog in game.tokens[opp_color]:
            opp_track = progress_to_track_index(opp_color, opp_prog)
            if opp_track is None:
                continue
            dist = (track_idx - opp_track) % 52
            if 1 <= dist <= 6:
                return True
    return False


def _find_captures(game: LudoGame, color: str, dest_track: Optional[int]) -> List[Dict]:
    """Return opponents that would be captured on `dest_track`."""
    if dest_track is None or dest_track in SAFE_TRACK_INDICES:
        return []
    hits = []
    for opp_color in COLORS:
        if opp_color == color:
            continue
        for opp_tid, opp_prog in enumerate(game.tokens[opp_color]):
            if progress_to_track_index(opp_color, opp_prog) == dest_track:
                hits.append({"color": opp_color, "token_id": opp_tid, "progress": opp_prog})
    return hits


def evaluate_move(game: LudoGame, color: str, token_id: int, dice: int, difficulty: str) -> Dict:
    """Score a candidate move using tactical heuristics."""
    old_prog = game.tokens[color][token_id]
    new_prog = 0 if old_prog == -1 else old_prog + dice

    if difficulty == "easy":
        score = round(random.uniform(1.0, 10.0), 1)
        return {"token_id": token_id, "score": score, "reason": "Exploratory random move"}

    score = 0.0
    reasons: List[str] = []

    # 1. Reaching Home (highest priority)
    if new_prog == HOME_PROGRESS:
        score += 100.0
        reasons.append("Reaches Home (+100)")

    # 2. Capturing an opponent token
    dest_track = progress_to_track_index(color, new_prog)
    captures = _find_captures(game, color, dest_track)
    if captures:
        bonus = 85.0 + max(c["progress"] for c in captures) * 0.4
        score += bonus
        cap_names = ", ".join(c["color"].title() for c in captures)
        reasons.append(f"Captures {cap_names} (+{bonus:.0f})")

    # 3. Deploying a new token from Yard on a 6
    if old_prog == -1:
        score += 55.0
        reasons.append("Deploys from Yard (+55)")

    # 4. Entering the safe Home Stretch
    if old_prog <= 50 and 51 <= new_prog < HOME_PROGRESS:
        score += 45.0
        reasons.append("Enters Home Stretch (+45)")

    # 5. Landing on a Safe Star Square
    if dest_track is not None and dest_track in SAFE_TRACK_INDICES and old_prog != -1:
        score += 30.0
        reasons.append("Lands on Safe Star (+30)")

    if difficulty == "hard":
        # 6. Escaping immediate danger
        old_track = progress_to_track_index(color, old_prog)
        was_in_danger = _is_in_danger(game, color, old_track)
        will_be_in_danger = _is_in_danger(game, color, dest_track)

        if was_in_danger and not will_be_in_danger:
            score += 28.0
            reasons.append("Escapes threat (+28)")
        elif not was_in_danger and will_be_in_danger:
            score -= 35.0
            reasons.append("Risk of capture (-35)")
        elif old_track in SAFE_TRACK_INDICES and will_be_in_danger:
            score -= 20.0
            reasons.append("Leaves safe cell into danger (-20)")

    # 7. Positional progress tie-breaker
    if new_prog > 0:
        prog_pts = round(new_prog * 0.45, 1)
        score += prog_pts
        if not reasons:
            reasons.append(f"Advances toward Home (+{prog_pts})")

    return {
        "token_id": token_id,
        "score": round(score, 1),
        "reason": " • ".join(reasons) if reasons else "Standard advance",
    }


def choose_ai_move(game: LudoGame) -> Optional[AIDecision]:
    """Select the highest-scoring valid move for the current AI player."""
    color = game.current_color
    dice = game.dice_value
    valid_moves = game.get_valid_moves(color, dice)
    if not valid_moves or dice is None:
        return None

    evaluated = [
        evaluate_move(game, color, tid, dice, game.ai_difficulty) for tid in valid_moves
    ]
    evaluated.sort(key=lambda item: item["score"], reverse=True)
    best = evaluated[0]

    return AIDecision(
        token_id=best["token_id"],
        score=best["score"],
        reason=best["reason"],
        candidates=evaluated,
    )
