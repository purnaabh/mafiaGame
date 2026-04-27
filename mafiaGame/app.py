from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room
from game import GameManager, GameState
import time
import threading

app = Flask(__name__)
app.config['SECRET_KEY'] = 'mafia_secret!'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

gm = GameManager()

# Lock to prevent early-end races
_phase_end_lock = threading.Lock()
_phase_ended = {}  # phase_key -> bool, tracks if a phase was already ended early

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('join')
def on_join(data):
    name = data.get('name', 'Anonymous')
    sid = request.sid
    if gm.add_player(sid, name):
        join_room('game')
        broadcast_state()
    else:
        emit('error', {'message': 'Game already in progress'})

@socketio.on('disconnect')
def on_disconnect():
    gm.remove_player(request.sid)
    broadcast_state()

@socketio.on('toggle_ready')
def on_toggle_ready():
    gm.toggle_ready(request.sid)
    broadcast_state()
    if gm.state == GameState.COUNTDOWN:
        socketio.start_background_task(run_countdown)

def broadcast_state():
    socketio.emit('game_update', {
        'state': gm.state,
        'players': gm.get_player_data(),
        'distribution': gm.get_distribution(),
        'winner': gm.winner,
        'killed_sid': gm.killed_player_sid,
        'day_vote_eliminated': gm.day_vote_eliminated,
    }, room='game')

def run_countdown():
    seconds = 10
    while seconds >= 0:
        if gm.state != GameState.COUNTDOWN:
            return
        socketio.emit('timer', {'seconds': seconds}, room='game')
        time.sleep(1)
        seconds -= 1
    
    if gm.state == GameState.COUNTDOWN:
        gm.assign_roles()
        broadcast_state()
        # Send private roles + mafia teammates list
        mafia_sids = [sid for sid, p in gm.players.items() if p.role == 'mafia']
        for sid, p in gm.players.items():
            payload = {'role': p.role}
            if p.role == 'mafia':
                payload['mafia_teammates'] = [ms for ms in mafia_sids if ms != sid]
            socketio.emit('private_role', payload, room=sid)
        
        time.sleep(5)  # Role reveal time
        start_night_cycle()

def start_night_cycle():
    # Mafia Turn
    gm.state = GameState.MAFIA_TURN
    gm.reset_votes()
    broadcast_state()
    run_phase_timer(30, 'MAFIA_TURN', gm.resolve_mafia_turn, start_detective_turn)

def start_detective_turn():
    gm.state = GameState.DETECTIVE_TURN
    gm.reset_votes()
    broadcast_state()
    
    def after_detective():
        is_mafia = gm.resolve_detective_turn()
        for p in gm.players.values():
            if p.role == 'detective' and p.is_alive:
                socketio.emit('detective_result', {'is_mafia': is_mafia}, room=p.sid)
        start_doctor_turn()

    run_phase_timer(30, 'DETECTIVE_TURN', lambda: None, after_detective)

def start_doctor_turn():
    gm.state = GameState.DOCTOR_TURN
    gm.reset_votes()
    broadcast_state()
    run_phase_timer(30, 'DOCTOR_TURN', gm.resolve_doctor_turn, resolve_night)

def resolve_night():
    gm.state = GameState.RESOLUTION
    gm.resolve_night()
    broadcast_state()
    
    if gm.state != GameState.GAME_OVER:
        time.sleep(5)  # Show resolution for 5s then go to DAY_VOTE
        start_day_vote()

def start_day_vote():
    """10-second pre-vote countdown on top-right, then 105s voting."""
    # Pre-vote countdown (voting starts in X)
    for seconds in range(10, -1, -1):
        socketio.emit('day_vote_countdown', {'seconds': seconds}, room='game')
        time.sleep(1)

    if gm.state == GameState.GAME_OVER:
        return

    gm.state = GameState.DAY_VOTE
    gm.reset_votes()
    broadcast_state()
    run_phase_timer(105, 'DAY_VOTE', gm.resolve_day_vote, resolve_day_vote_result)

def resolve_day_vote_result():
    # resolve_day_vote() was already called by run_phase_timer as resolution_func
    broadcast_state()
    time.sleep(5)  # Show day vote result
    gm.check_and_resolve_day_vote_win()
    broadcast_state()
    if gm.state != GameState.GAME_OVER:
        time.sleep(3)
        start_night_cycle()

def run_phase_timer(seconds, phase_key, resolution_func, next_phase_func):
    """
    Runs a countdown timer for a voting phase.
    Ends early if all eligible voters have submitted their votes.

    IMPORTANT: resolution_func and next_phase_func must be called OUTSIDE
    the _phase_end_lock to avoid a deadlock — next_phase_func calls the next
    run_phase_timer which also tries to acquire the same lock.
    """
    current_state = gm.state
    _phase_ended[phase_key] = False

    elapsed = 0
    while elapsed <= seconds:
        if gm.state != current_state:
            return  # State changed externally; abort

        socketio.emit('timer', {'seconds': seconds - elapsed}, room='game')

        # Check early-end: all eligible voters submitted
        end_early = False
        with _phase_end_lock:
            if not _phase_ended.get(phase_key, False) and gm.all_eligible_submitted():
                _phase_ended[phase_key] = True
                end_early = True

        if end_early:
            socketio.emit('timer', {'seconds': 0}, room='game')
            if gm.state == current_state:
                resolution_func()
                next_phase_func()
            return

        time.sleep(1)
        elapsed += 1

    # Timer expired naturally — acquire lock, set flag, then call handlers outside lock
    should_proceed = False
    with _phase_end_lock:
        if not _phase_ended.get(phase_key, False):
            _phase_ended[phase_key] = True
            should_proceed = True

    if should_proceed and gm.state == current_state:
        resolution_func()
        next_phase_func()

# ─── Two-step voting: select then submit ──────────────────────────────────────

@socketio.on('select_vote')
def on_select_vote(data):
    """Stage 1: Player selects a target (highlights card, no confirmation yet)."""
    target_sid = data.get('target_sid')
    gm.select_vote(request.sid, target_sid)
    # Broadcast updated state so submitted status visible
    broadcast_state()

@socketio.on('submit_vote')
def on_submit_vote():
    """Stage 2: Player confirms/submits their vote."""
    success = gm.submit_vote(request.sid)
    broadcast_state()
    # If everyone eligible has now submitted, the run_phase_timer loop will catch it.

@socketio.on('get_all_roles')
def on_get_all_roles():
    p = gm.players.get(request.sid)
    # Only allow if dead or game over
    if (p and not p.is_alive) or gm.state == GameState.GAME_OVER:
        emit('game_update', {
            'state': gm.state,
            'players': gm.get_player_data(request.sid),
            'distribution': gm.get_distribution(),
            'winner': gm.winner,
            'killed_sid': gm.killed_player_sid,
            'day_vote_eliminated': gm.day_vote_eliminated,
        })

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5001)
