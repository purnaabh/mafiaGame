# 🎭 Mafia Game

A real-time, browser-based multiplayer **Mafia** game built with Python (Flask + SocketIO) and vanilla JavaScript. Inspired by social deduction games like Among Us, players are secretly assigned roles and must work together — or against each other — to eliminate the opposing team.

---

## ✨ Features

- **Real-time multiplayer** via WebSockets — no page reloads needed
- **Role-based gameplay** — Mafia, Detective, Doctor, Villager
- **Dynamic lobby** with live ready indicators and role distribution preview
- **Structured night cycle** — Mafia → Detective → Doctor phases with individual timers
- **Day voting** — all alive players vote to eliminate a suspect (105s timer)
- **Two-step vote confirmation** — select a player, then confirm with a button
- **Early phase end** — phases end the moment all eligible voters submit
- **Day-vote tie safety** — tied votes result in no elimination
- **Doctor self-heal** — doctor can protect themselves
- **Resolution banner** — shows who was killed (or "No one died") each morning
- **Pre-vote countdown** — a 10-second top-right widget before each day vote
- **Dead player spectator mode** — dead players can reveal all roles
- **Dark, animated UI** — Outfit font, glassmorphism panels, smooth micro-animations

---

## 🗂 Project Structure

```
mafiaGame/
├── app.py              # Flask server, SocketIO event handlers, phase orchestration
├── game.py             # GameManager: state machine, roles, vote logic
├── test_game.py        # Pytest unit tests
├── requirements.txt    # Python dependencies
├── static/
│   ├── style.css       # Dark theme, animations, UI components
│   └── app.js          # Client-side logic, voting, timers, screen management
└── templates/
    └── index.html      # Single-page HTML skeleton
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.9+
- pip

### Installation

```bash
# 1. Clone or navigate to the project directory
cd /path/to/mafiaGame

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the server
python3 app.py
```

The server starts at **`http://localhost:5001`**.

> Open multiple browser tabs (or share the local network IP shown in the terminal) to have multiple players join.

---

## 🎮 How to Play

### Lobby
1. Each player opens the game URL and enters their name, then clicks **JOIN GAME**
2. Players click **READY** when they are ready to start
3. Once **all players** (minimum 4) are ready, a 10-second countdown begins
4. Un-readying during the countdown resets it

### Roles (assigned randomly)

| Role | Team | Night Action |
|------|------|-------------|
| 🔴 **Mafia** | Mafia | Collectively vote to kill one non-mafia player |
| 🔵 **Detective** | Village | Investigate one player; learn if they are mafia |
| 🟢 **Doctor** | Village | Protect one player from the mafia kill (can protect self) |
| ⚪ **Villager** | Village | No night action; rely on deduction and day voting |

### Role Distribution

| Players | Mafia | Detective | Doctor | Villagers |
|---------|-------|-----------|--------|-----------|
| 4–5     | 1     | 1         | 1      | rest      |
| 6–8     | 2     | 1         | 1      | rest      |
| 9–11    | 3     | 1         | 1      | rest      |
| 12+     | 4     | 1         | 1      | rest      |

### Night Cycle
Each night consists of three phases, each with a 30-second timer:

1. **🔪 Mafia Turn** — All players see the grid (to disguise who is mafia). Only mafia votes count. The most-voted target is marked for death. On tie, a random pick from tied targets is made.
2. **🔍 Detective Turn** — All players see the grid. Only the detective's vote matters. The detective receives a **private** result: `✅ Mafia` or `❌ Not Mafia`.
3. **💊 Doctor Turn** — All players see the grid. Only the doctor's vote matters. The doctor can select **any alive player including themselves**. If the doctor's pick matches the mafia's target, the kill is prevented.

### Two-Step Voting (all phases)
In every voting phase:
1. **Click a player card** → card highlights (selection, not yet locked)
2. A confirmation panel slides up: *"Selected: [Name]"*
3. **Click ✅ CONFIRM VOTE** → vote is locked in; a ✔ checkmark appears on the card
4. Once all eligible voters confirm, the phase ends immediately (no waiting for the timer)

### Resolution (Morning)
After the night cycle, a 5-second resolution screen shows:
- **`💀 [Name] was killed last night`** — if the mafia's kill went through
- **`😮 No one died last night`** — if the doctor saved the target

### Day Vote
After the resolution screen:
1. A top-right countdown widget counts **10 seconds** (*"🗳 Voting starts in X"*)
2. The **Day Vote** begins with a **105-second** timer
3. All **alive** players vote to eliminate a suspect using two-step confirmation
4. The player with the most votes is eliminated
5. **On a tie → no one is eliminated**

### Win Conditions
| Condition | Winner |
|-----------|--------|
| All mafia are eliminated | 🏆 **Villagers win** |
| Alive mafia ≥ alive non-mafia | 🏆 **Mafia wins** |

---

## 🧪 Running Tests

```bash
python3 -m pytest test_game.py -v
```

| Test | Coverage |
|------|----------|
| `test_role_distribution` | Role counts correct for 4 players |
| `test_mafia_vote_resolution` | Mafia two-step vote targets correctly |
| `test_doctor_save_logic` | Doctor save prevents kill |
| `test_win_condition_mafia` | Mafia win condition triggers correctly |
| `test_day_vote_resolution` | Majority vote eliminates correct player |
| `test_day_vote_tie_no_elimination` | Tied day vote eliminates nobody |

---

## ⚙️ Configuration

| Setting | Default | Location |
|---------|---------|----------|
| Server host | `0.0.0.0` (all interfaces) | `app.py` line 205 |
| Server port | `5001` | `app.py` line 205 |
| Secret key | `mafia_secret!` | `app.py` line 8 |
| Min players to start | `4` | `game.py` — `toggle_ready()` |
| Night phase timer | `30s` | `app.py` — `start_night_cycle()` etc. |
| Day vote pre-countdown | `10s` | `app.py` — `start_day_vote()` |
| Day vote timer | `105s` | `app.py` — `start_day_vote()` |
| Role reveal duration | `5s` | `app.py` — `run_countdown()` |
| Resolution display time | `5s` | `app.py` — `resolve_night()` |

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3, Flask, Flask-SocketIO |
| Transport | Socket.IO (WebSockets with polling fallback) |
| Frontend | HTML5, Vanilla CSS, Vanilla JavaScript |
| Fonts | [Outfit](https://fonts.google.com/specimen/Outfit) via Google Fonts |
| Tests | pytest |

---

## 🔌 SocketIO Event Reference

### Client → Server

| Event | Payload | Description |
|-------|---------|-------------|
| `join` | `{ name: string }` | Join the game lobby |
| `toggle_ready` | — | Toggle ready state |
| `select_vote` | `{ target_sid: string }` | Stage 1 vote: tentative selection |
| `submit_vote` | — | Stage 2 vote: lock in selection |
| `get_all_roles` | — | Request full role list (dead/game-over only) |

### Server → Client

| Event | Payload | Description |
|-------|---------|-------------|
| `game_update` | `{ state, players, distribution, winner, killed_sid, day_vote_eliminated }` | Full state broadcast to all players |
| `timer` | `{ seconds: number }` | Current phase countdown |
| `day_vote_countdown` | `{ seconds: number }` | Pre-vote "Voting starts in X" widget |
| `private_role` | `{ role, mafia_teammates? }` | Your role (+ teammates if mafia) |
| `detective_result` | `{ is_mafia: bool }` | Private investigation result |
| `error` | `{ message: string }` | e.g. "Game already in progress" |

---

## 🐛 Known Limitations

- **No persistence** — game state is in-memory; server restart resets everything
- **Single game instance** — one game at a time per server process
- **No reconnection recovery** — if a player disconnects mid-game, they are removed from the session
- **Minimum 4 players** — the game cannot start with fewer players

---

## 📄 License

MIT — free to use and modify.
