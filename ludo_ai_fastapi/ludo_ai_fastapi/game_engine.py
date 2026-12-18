"""
Ludo Game Engine — Core Rules & State Machine
Supports 4 players: Red (Lion), Green (Frog), Yellow (Tiger), Blue (Shark)
"""
from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

COLORS = ["red", "green", "yellow", "blue"]

ANIMALS = {
    "red": {"name": "Lion", "emoji": "🦁", "hex": "#ef4444"},
    "green": {"name": "Frog", "emoji": "🐸", "hex": "#22c55e"},
    "yellow": {"name": "Tiger", "emoji": "🐯", "hex": "#eab308"},
    "blue": {"name": "Shark", "emoji": "🦈", "hex": "#3b82f6"},
}

START_OFFSETS = {"red": 0, "green": 13, "yellow": 26, "blue": 39}
SAFE_TRACK_INDICES = {0, 8, 13, 21, 26, 34, 39, 47}
HOME_PROGRESS = 56  # -1 = yard, 0..50 = outer track, 51..55 = home stretch, 56 = home


def progress_to_track_index(color: str, progress: int) -> Optional[int]:
    """Convert a token's relative progress (0..50) to global 0..51 track index."""
    if 0 <= progress <= 50:
        return (START_OFFSETS[color] + progress) % 52
    return None


@dataclass
class MoveResult:
    color: str
    token_id: int
    old_progress: int
    new_progress: int
    captured: List[Tuple[str, int]] = field(default_factory=list)
    reached_home: bool = False
    bonus_turn: bool = False
    winner: Optional[str] = None


@dataclass
class LudoGame:
    game_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    player_types: Dict[str, str] = field(
        default_factory=lambda: {
            "red": "human",
            "green": "ai",
            "yellow": "ai",
            "blue": "ai",
        }
    )
    ai_difficulty: str = "hard"  # easy | medium | hard
    tokens: Dict[str, List[int]] = field(
        default_factory=lambda: {c: [-1, -1, -1, -1] for c in COLORS}
    )
    current_turn_idx: int = 0
    dice_value: Optional[int] = None
    phase: str = "roll"  # roll | move | gameover
    consecutive_sixes: int = 0
    winner: Optional[str] = None
    turn_count: int = 0
    history: List[Dict] = field(default_factory=list)

    @property
    def current_color(self) -> str:
        return COLORS[self.current_turn_idx]

    def get_valid_moves(self, color: Optional[str] = None, dice: Optional[int] = None) -> List[int]:
        c = color or self.current_color
        d = dice if dice is not None else self.dice_value
        if d is None:
            return []
        valid: List[int] = []
        for idx, prog in enumerate(self.tokens[c]):
            if prog == -1:
                if d == 6:
                    valid.append(idx)
            elif prog < HOME_PROGRESS and prog + d <= HOME_PROGRESS:
                valid.append(idx)
        return valid

    def roll_dice(self) -> Dict:
        if self.phase != "roll" or self.winner:
            raise ValueError("Cannot roll dice in current game phase.")

        val = random.randint(1, 6)
        self.dice_value = val
        color = self.current_color

        if val == 6:
            self.consecutive_sixes += 1
            if self.consecutive_sixes >= 3:
                # Three consecutive 6s forfeits the turn
                self._log(color, f"Rolled three 6s in a row — turn forfeited!")
                self.consecutive_sixes = 0
                self._advance_turn()
                return {
                    "dice": val,
                    "forfeited": True,
                    "valid_moves": [],
                    "state": self.to_dict(),
                }
        else:
            self.consecutive_sixes = 0

        valid_moves = self.get_valid_moves(color, val)
        if not valid_moves:
            self._log(color, f"Rolled {val} — no valid moves.")
            self._advance_turn()
            return {
                "dice": val,
                "forfeited": False,
                "valid_moves": [],
                "state": self.to_dict(),
            }

        self.phase = "move"
        return {
            "dice": val,
            "forfeited": False,
            "valid_moves": valid_moves,
            "state": self.to_dict(),
        }

    def apply_move(self, token_id: int) -> MoveResult:
        if self.phase != "move" or self.dice_value is None or self.winner:
            raise ValueError("No move expected right now.")

        color = self.current_color
        valid = self.get_valid_moves(color, self.dice_value)
        if token_id not in valid:
            raise ValueError(f"Token {token_id} is not a valid move for {color}.")

        old_prog = self.tokens[color][token_id]
        new_prog = 0 if old_prog == -1 else old_prog + self.dice_value
        self.tokens[color][token_id] = new_prog

        captured: List[Tuple[str, int]] = []
        dest_track = progress_to_track_index(color, new_prog)
        if dest_track is not None and dest_track not in SAFE_TRACK_INDICES:
            for opp_color in COLORS:
                if opp_color == color:
                    continue
                for opp_tid, opp_prog in enumerate(self.tokens[opp_color]):
                    if progress_to_track_index(opp_color, opp_prog) == dest_track:
                        self.tokens[opp_color][opp_tid] = -1
                        captured.append((opp_color, opp_tid))

        reached_home = new_prog == HOME_PROGRESS
        self.turn_count += 1

        # Build event log
        animal = ANIMALS[color]["emoji"]
        if old_prog == -1:
            msg = f"{animal} {color.title()} deployed Token #{token_id + 1} onto the board!"
        elif reached_home:
            msg = f"{animal} {color.title()} Token #{token_id + 1} reached HOME!"
        elif captured:
            cap_str = ", ".join(f"{ANIMALS[c]['emoji']} {c.title()} #{t+1}" for c, t in captured)
            msg = f"{animal} {color.title()} #{token_id + 1} captured {cap_str}!"
        else:
            msg = f"{animal} {color.title()} moved Token #{token_id + 1} by {self.dice_value}."
        self._log(color, msg)

        # Check win condition
        if all(p == HOME_PROGRESS for p in self.tokens[color]):
            self.winner = color
            self.phase = "gameover"
            self._log(color, f"🏆 {animal} {color.title()} wins the game!")
            return MoveResult(
                color=color,
                token_id=token_id,
                old_progress=old_prog,
                new_progress=new_prog,
                captured=captured,
                reached_home=reached_home,
                bonus_turn=False,
                winner=color,
            )

        bonus_turn = (self.dice_value == 6) or bool(captured) or reached_home
        if bonus_turn:
            self.phase = "roll"
            self.dice_value = None
        else:
            self._advance_turn()

        return MoveResult(
            color=color,
            token_id=token_id,
            old_progress=old_prog,
            new_progress=new_prog,
            captured=captured,
            reached_home=reached_home,
            bonus_turn=bonus_turn,
            winner=None,
        )

    def _advance_turn(self) -> None:
        self.current_turn_idx = (self.current_turn_idx + 1) % 4
        self.phase = "roll"
        self.dice_value = None
        self.consecutive_sixes = 0

    def _log(self, color: str, message: str) -> None:
        self.history.insert(0, {"color": color, "message": message})
        if len(self.history) > 30:
            self.history.pop()

    def to_dict(self) -> Dict:
        return {
            "game_id": self.game_id,
            "player_types": self.player_types,
            "ai_difficulty": self.ai_difficulty,
            "animals": ANIMALS,
            "tokens": self.tokens,
            "current_color": self.current_color,
            "current_player_type": self.player_types[self.current_color],
            "dice_value": self.dice_value,
            "phase": self.phase,
            "valid_moves": self.get_valid_moves() if self.phase == "move" else [],
            "winner": self.winner,
            "turn_count": self.turn_count,
            "history": self.history[:12],
        }
