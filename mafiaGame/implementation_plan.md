# Mafia Game Website — Implementation Plan

A real-time multiplayer Mafia game website inspired by Among Us mechanics, built with Python.

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Backend | **Flask + Flask-SocketIO** | Lightweight Python web framework with real-time WebSocket support |
| Frontend | **HTML / CSS / Vanilla JS** | No build tooling needed; SocketIO JS client for real-time comms |
| Transport | **Socket.IO** | Handles lobby sync, voting, timers, and state broadcasts |

> [!NOTE]
> All players connect to the same server. Each browser tab = one player. The game runs on `localhost` (or any machine on the same network). No database needed — game state lives in memory.

---

## Architecture Overview

```mermaid
flowchart LR
    subgraph Browser["Browser (per player)"]
        UI[HTML/CSS/JS]
        SIO_C[SocketIO Client]
    end
    subgraph Server["Flask Server"]
        APP[Flask App]
        SIO_S[Flask-SocketIO]
        GM[GameManager]
    end
    SIO_C <-->|WebSocket| SIO_S
    SIO_S --> GM
    GM --> SIO_S
```

---

## Role Distribution Logic

Roles are distributed based on total player count:

| Players | Mafia | Detective | Doctor | Villagers |
|---------|-------|-----------|--------|-----------|
| 4–5     | 1     | 1         | 1      | rest      |
| 6–8     | 2     | 1         | 1      | rest      |
| 9–11    | 3     | 1         | 1      | rest      |
| 12+     | 4     | 1         | 1      | rest      |

> [!IMPORTANT]
> Minimum 4 players required to start a game.

---

## Game Flow (Stages)

```mermaid
stateDiagram-v2
    [*] --> Lobby
    Lobby --> Countdown: All Ready
    Countdown --> Lobby: Someone Un-readies
    Countdown --> RoleReveal: 10s elapsed
    RoleReveal --> MafiaTurn: 5s reveal
    MafiaTurn --> DetectiveTurn: Vote done / Timer up
    DetectiveTurn --> DoctorTurn: Vote done / Timer up
    DoctorTurn --> Resolution: Vote done / Timer up
    Resolution --> DayVoteCountdown: 5s display, game continues
    DayVoteCountdown --> DayVote: 10s elapsed
    DayVote --> MafiaTurn: No win condition met
    DayVote --> GameOver: Win condition met
    Resolution --> GameOver: Win condition met
```

### Stage 1 — Lobby
- Players enter a name and join
- Each player toggles **Ready / Not Ready**
- Role distribution preview shown (e.g. "2 Mafia, 1 Detective, 1 Doctor, 3 Villagers")

### Stage 2 — Countdown
- Starts when **all** players (≥4) are ready
- 10-second countdown visible to everyone
- If any player un-readies → countdown resets, returns to lobby state

### Stage 3 — Role Reveal
- Roles randomly assigned per distribution table
- Each player sees **only their own role** on screen for 5 seconds
- Mafia players additionally see the SIDs of their teammates (highlighted in red)

### Stage 4 — Mafia Turn (30s vote)
- Screen: *"🔪 Choose a person to kill"*
- All players see the grid and can select (to obscure who is mafia)
- **Only mafia votes count** in resolution
- Tie → random pick among tied mafia targets
- **Two-step confirmation** required (see Enhancement section below)
- **Early end** if all alive mafia submit their vote

### Stage 5 — Detective Turn (30s vote)
- Screen: *"🔍 Choose a person you suspect is mafia"*
- All players see the grid
- **Only the detective's vote matters**
- Detective receives a private socket message: `✅ Mafia` or `❌ Not Mafia`
- Runs even if the detective is dead — no information is leaked to others
- **Two-step confirmation** required
- **Early end** if the alive detective submits their vote (or immediately if detective is dead, via natural timer)

### Stage 6 — Doctor Turn (30s vote)
- Screen: *"💊 Choose a person you want to save"*
- All players see the grid
- **Only the doctor's vote matters**
- Doctor **can target themselves** (self-heal)
- If doctor's pick == mafia's target → target is **saved**, `killed_player_sid` stays `None`
- Runs even if the doctor is dead — no information is leaked
- **Two-step confirmation** required
- **Early end** if the alive doctor submits their vote

### Stage 7 — Resolution (5s display)
- Phase banner shows:
  - **`💀 [Name] was killed last night`** (name in red) if someone was killed
  - **`😮 No one died last night`** (in green) if doctor saved or no kill occurred
- Dead players see a popup: *"💀 YOU ARE DEAD"* + a **"Show Roles"** toggle in the top-right
- Win conditions are checked immediately:
  - **Mafia wins** if alive mafia count ≥ alive non-mafia count
  - **Villagers win** if all mafia are dead
- If no win condition → proceeds to Day Vote after 5 seconds

### Stage 8 — Day Vote Countdown (10s pre-vote)
- A styled widget appears in the **top-right corner**: *"🗳 Voting starts in X"*
- Each second the number pulses with a CSS animation
- Widget hides automatically when voting begins

### Stage 9 — Day Vote (105s vote)
- Screen: *"🗳 Town Vote — Who is the Mafia?"*
- All **alive** players vote on who to eliminate from the game
- **Two-step confirmation** required (see Enhancement below)
- **Early end**: if every alive player submits their vote, the phase ends immediately
- **Tie → no elimination** — if two or more players share the most votes, the vote is voided and no one is eliminated
- After elimination, win conditions are re-checked:
  - Game over if win condition met, otherwise → next night cycle (Stage 4)

---

## Enhancement — Two-Step Vote Confirmation (all voting phases)

Applied uniformly to Mafia Turn, Detective Turn, Doctor Turn, and Day Vote.

1. **Stage 1 — Select**: Player clicks a player card → card highlights, a `select_vote` event is sent to the server (tentative, changeable)
2. **Stage 2 — Confirm**: A panel slides up beneath the grid showing *"Selected: [Name]"* and a gold **✅ CONFIRM VOTE** button
3. On confirm, a `submit_vote` event is sent → vote is locked (button grays out, cannot change)
4. A **✔ checkmark** badge appears on that player's card for all clients to see
5. A status bar shows *"✔ Vote submitted — waiting for others..."*
6. Server tracks `submitted_votes` (a set of SIDs) per phase; phase ends early once all **eligible** voters have submitted

> [!NOTE]
> Eligible voters per phase: Mafia (alive mafia only), Detective (alive detective only), Doctor (alive doctor only), Day Vote (all alive players). If the eligible role is dead, the phase runs for its full duration.

---

## Bug Fixes Applied

### Deadlock in `run_phase_timer` (Critical)
**Problem:** `resolution_func()` and `next_phase_func()` were called **while holding `_phase_end_lock`**. Since `next_phase_func()` chains into the next `run_phase_timer()` call, which also tries to acquire the same non-reentrant `threading.Lock`, this caused a **silent deadlock** — the game froze after detective/doctor submitted their votes.

**Fix:** A boolean flag `end_early` is set inside the lock, then the lock is released before calling the handler functions.

```python
# Before (deadlocks)
with _phase_end_lock:
    ...
    next_phase_func()   # ← tries to re-acquire lock → deadlock

# After (correct)
end_early = False
with _phase_end_lock:
    if ...: end_early = True   # lock released here

if end_early:
    next_phase_func()          # ← called outside lock
```

### Double Resolve in `resolve_day_vote_result`
**Problem:** `gm.resolve_day_vote()` was called once by `run_phase_timer` as `resolution_func`, and again inside `resolve_day_vote_result()`, re-processing stale votes.

**Fix:** Removed the redundant second call. `resolve_day_vote_result()` now only calls `broadcast_state()` and checks win conditions.

---

## Project Structure

```
mafiaGame/
├── app.py              # Flask app, SocketIO events, phase orchestration, timers
├── game.py             # GameManager class, state machine, role logic, vote resolution
├── requirements.txt    # flask, flask-socketio, eventlet
├── test_game.py        # Pytest unit tests for GameManager logic
├── static/
│   ├── style.css       # Dark theme, animations, vote UI, day-vote countdown widget
│   └── app.js          # SocketIO client, two-step voting, timer sync, phase rendering
└── templates/
    └── index.html      # Single-page app skeleton
```

### `game.py` — GameManager API

| Method | Description |
|--------|-------------|
| `add_player(sid, name)` | Adds a player; fails if game already started |
| `remove_player(sid)` | Removes a player from the session |
| `toggle_ready(sid)` | Toggles ready state; transitions to COUNTDOWN if all ready |
| `assign_roles()` | Shuffles and distributes roles per distribution table |
| `get_distribution()` | Returns `{mafia, detective, doctor, villager}` counts |
| `reset_votes()` | Clears all votes and the `submitted_votes` set |
| `select_vote(sid, target_sid)` | Stage 1: stores tentative vote selection |
| `submit_vote(sid)` | Stage 2: locks in vote; adds to `submitted_votes` |
| `all_eligible_submitted()` | Returns `True` if all eligible voters for current phase have submitted |
| `alive_voters_count()` | Returns count of eligible voters for current phase |
| `resolve_mafia_turn()` | Counts mafia votes; sets `mafia_target` |
| `resolve_detective_turn()` | Returns whether detective's target is mafia |
| `resolve_doctor_turn()` | Sets `doctor_target` from doctor's vote |
| `resolve_day_vote()` | Eliminates most-voted player; skips on tie |
| `resolve_night()` | Applies kill (if not doctor-saved); checks win conditions |
| `check_and_resolve_day_vote_win()` | Checks win conditions after day vote elimination |
| `get_player_data(request_sid)` | Returns sanitised player list (roles hidden unless dead/game over) |

### `app.py` — SocketIO Events

| Event (incoming) | Handler | Description |
|-----------------|---------|-------------|
| `join` | `on_join` | Player joins with a name; enters 'game' room |
| `disconnect` | `on_disconnect` | Removes player; broadcasts updated state |
| `toggle_ready` | `on_toggle_ready` | Toggles ready; starts countdown background task if all ready |
| `select_vote` | `on_select_vote` | Stage 1 vote: records tentative target |
| `submit_vote` | `on_submit_vote` | Stage 2 vote: locks in confirmed vote; broadcasts |
| `get_all_roles` | `on_get_all_roles` | Sends full role data to dead players or game-over state |

| Event (outgoing) | Description |
|-----------------|-------------|
| `game_update` | Full game state broadcast: state, players, distribution, winner, killed_sid, day_vote_eliminated |
| `timer` | Countdown seconds for current phase |
| `day_vote_countdown` | Pre-vote "Voting starts in X" countdown (top-right widget) |
| `private_role` | Sent only to the player: their role + mafia teammate SIDs |
| `detective_result` | Sent only to the detective: `{is_mafia: bool}` |

---

## Verification Plan

### Automated Tests (`test_game.py`)

```bash
cd /Users/purnaabh/Desktop/Projects/mafiaGame
python3 -m pytest test_game.py -v
```

Current test coverage:

| Test | What it verifies |
|------|-----------------|
| `test_role_distribution` | Correct role counts for 4-player game; all roles assigned |
| `test_mafia_vote_resolution` | Mafia's two-step vote selects correct target |
| `test_doctor_save_logic` | Doctor saving mafia's target prevents kill |
| `test_win_condition_mafia` | Mafia wins when count ≥ non-mafia alive |
| `test_day_vote_resolution` | Most-voted player eliminated in day vote |
| `test_day_vote_tie_no_elimination` | Tied day vote results in no elimination |

### Manual Verification (Browser)

1. **Start the server**: `python3 app.py` → opens at `http://localhost:5001`
2. **Open 4+ browser tabs** to simulate players
3. **Lobby**: Join with different names; verify distribution updates; toggle ready states
4. **Countdown**: All ready → 10s countdown; un-ready one → resets to lobby
5. **Role reveal**: After countdown each tab shows a unique role for 5s; mafia tabs show teammates in red
6. **Mafia turn**: Select + confirm vote; verify early end when all mafia submit
7. **Detective turn**: Submit vote; verify private `✅/❌` feedback only on detective's tab; game progresses
8. **Doctor turn**: Submit vote; test self-heal (doctor selects their own card)
9. **Doctor save**: Doctor picks same target as mafia → verify *"No one died last night"* banner
10. **Resolution banner**: Verify killed player's name shown, or "No one died"
11. **Day vote countdown**: Verify top-right widget counts 10→0 before day vote starts
12. **Day vote**: All alive players vote; test early end; test tie (no elimination)
13. **Dead player**: Click "Show Roles" → verify all roles visible only to dead player
14. **Win condition**: Eliminate all mafia → villagers win; mafia ≥ others → mafia wins

> [!TIP]
> For quick testing, open multiple tabs in the same browser. Each tab acts as an independent player since identity is tied to the SocketIO session ID.
