import random

class GameState:
    LOBBY = "LOBBY"
    COUNTDOWN = "COUNTDOWN"
    ROLE_REVEAL = "ROLE_REVEAL"
    MAFIA_TURN = "MAFIA_TURN"
    DETECTIVE_TURN = "DETECTIVE_TURN"
    DOCTOR_TURN = "DOCTOR_TURN"
    DAY_VOTE = "DAY_VOTE"
    RESOLUTION = "RESOLUTION"
    GAME_OVER = "GAME_OVER"

class Player:
    def __init__(self, sid, name):
        self.sid = sid
        self.name = name
        self.role = None
        self.is_ready = False
        self.is_alive = True
        self.vote = None

class GameManager:
    def __init__(self):
        self.players = {}  # sid -> Player
        self.state = GameState.LOBBY
        self.mafia_target = None
        self.detective_target = None
        self.doctor_target = None
        self.killed_player_sid = None
        self.day_vote_eliminated = None
        self.winner = None
        self.submitted_votes = set()  # sids who have confirmed/submitted their vote

    def add_player(self, sid, name):
        if self.state != GameState.LOBBY:
            return False
        self.players[sid] = Player(sid, name)
        return True

    def remove_player(self, sid):
        if sid in self.players:
            del self.players[sid]
            # If in lobby, check if all ready might have changed
            # If in game, might need to handle player leaving (for simplicity, we focus on alive state)
            return True
        return False

    def toggle_ready(self, sid):
        if self.state not in [GameState.LOBBY, GameState.COUNTDOWN] or sid not in self.players:
            return
        self.players[sid].is_ready = not self.players[sid].is_ready
        
        all_ready = all(p.is_ready for p in self.players.values()) and len(self.players) >= 4
        if all_ready:
            self.state = GameState.COUNTDOWN
        else:
            self.state = GameState.LOBBY

    def get_distribution(self):
        count = len(self.players)
        if count < 4:
            return {"mafia": 1, "detective": 1, "doctor": 1, "villager": max(0, count - 3)}
        if count <= 5: return {"mafia": 1, "detective": 1, "doctor": 1, "villager": count - 3}
        if count <= 8: return {"mafia": 2, "detective": 1, "doctor": 1, "villager": count - 4}
        if count <= 11: return {"mafia": 3, "detective": 1, "doctor": 1, "villager": count - 5}
        return {"mafia": 4, "detective": 1, "doctor": 1, "villager": count - 6}

    def assign_roles(self):
        dist = self.get_distribution()
        roles = (['mafia'] * dist['mafia'] + 
                 ['detective'] * dist['detective'] + 
                 ['doctor'] * dist['doctor'] + 
                 ['villager'] * dist['villager'])
        random.shuffle(roles)
        
        for i, player in enumerate(self.players.values()):
            player.role = roles[i]
            player.is_alive = True
            player.vote = None
        
        self.state = GameState.ROLE_REVEAL

    def reset_votes(self):
        for p in self.players.values():
            p.vote = None
        self.submitted_votes = set()

    def select_vote(self, sid, target_sid):
        """Stage 1: Player selects a target (not yet confirmed)."""
        if sid in self.players:
            self.players[sid].vote = target_sid

    def submit_vote(self, sid):
        """Stage 2: Player confirms/submits their selected vote."""
        if sid in self.players and self.players[sid].vote is not None:
            self.submitted_votes.add(sid)
            return True
        return False

    def alive_voters_count(self):
        """Number of alive players who are eligible to vote in current phase."""
        if self.state == GameState.MAFIA_TURN:
            return sum(1 for p in self.players.values() if p.is_alive and p.role == 'mafia')
        elif self.state == GameState.DETECTIVE_TURN:
            return sum(1 for p in self.players.values() if p.is_alive and p.role == 'detective')
        elif self.state == GameState.DOCTOR_TURN:
            return sum(1 for p in self.players.values() if p.is_alive and p.role == 'doctor')
        elif self.state == GameState.DAY_VOTE:
            return sum(1 for p in self.players.values() if p.is_alive)
        return 0

    def all_eligible_submitted(self):
        """Returns True if all eligible voters have submitted their votes."""
        if self.state == GameState.MAFIA_TURN:
            eligible = {p.sid for p in self.players.values() if p.is_alive and p.role == 'mafia'}
        elif self.state == GameState.DETECTIVE_TURN:
            eligible = {p.sid for p in self.players.values() if p.is_alive and p.role == 'detective'}
        elif self.state == GameState.DOCTOR_TURN:
            eligible = {p.sid for p in self.players.values() if p.is_alive and p.role == 'doctor'}
        elif self.state == GameState.DAY_VOTE:
            eligible = {p.sid for p in self.players.values() if p.is_alive}
        else:
            return False
        return bool(eligible) and eligible.issubset(self.submitted_votes)

    def resolve_mafia_turn(self):
        votes = {}
        for p in self.players.values():
            if p.role == 'mafia' and p.is_alive and p.vote:
                votes[p.vote] = votes.get(p.vote, 0) + 1
        
        if not votes:
            # Randomly pick an alive non-mafia if mafia didn't vote
            targets = [p.sid for p in self.players.values() if p.role != 'mafia' and p.is_alive]
            self.mafia_target = random.choice(targets) if targets else None
            return

        max_votes = max(votes.values())
        top_targets = [sid for sid, count in votes.items() if count == max_votes]
        self.mafia_target = random.choice(top_targets)

    def resolve_detective_turn(self):
        # Find detective's vote
        det_vote = None
        for p in self.players.values():
            if p.role == 'detective' and p.is_alive:
                det_vote = p.vote
                break
        
        if det_vote and det_vote in self.players:
            return self.players[det_vote].role == 'mafia'
        return None

    def resolve_doctor_turn(self):
        doc_vote = None
        for p in self.players.values():
            if p.role == 'doctor' and p.is_alive:
                doc_vote = p.vote
                break
        self.doctor_target = doc_vote

    def resolve_day_vote(self):
        """Resolve day voting: eliminate the player with most votes among alive players.
        On a tie, no one is eliminated."""
        votes = {}
        for p in self.players.values():
            if p.is_alive and p.vote and p.vote in self.players:
                votes[p.vote] = votes.get(p.vote, 0) + 1

        self.day_vote_eliminated = None
        if votes:
            max_votes = max(votes.values())
            top_targets = [sid for sid, cnt in votes.items() if cnt == max_votes]
            if len(top_targets) == 1:
                # Clear winner — eliminate them
                self.day_vote_eliminated = top_targets[0]
                self.players[self.day_vote_eliminated].is_alive = False
            # else: tie — no one is eliminated, day_vote_eliminated stays None

    def resolve_night(self):
        self.killed_player_sid = None
        if self.mafia_target and self.mafia_target != self.doctor_target:
            self.killed_player_sid = self.mafia_target
            self.players[self.killed_player_sid].is_alive = False
        
        # Check win conditions
        mafia_alive = sum(1 for p in self.players.values() if p.role == 'mafia' and p.is_alive)
        others_alive = sum(1 for p in self.players.values() if p.role != 'mafia' and p.is_alive)
        
        if mafia_alive == 0:
            self.winner = "Villagers"
            self.state = GameState.GAME_OVER
        elif mafia_alive >= others_alive:
            self.winner = "Mafia"
            self.state = GameState.GAME_OVER
        else:
            self.state = GameState.DAY_VOTE  # Proceed to day voting phase

    def check_and_resolve_day_vote_win(self):
        """After day vote elimination, check win conditions."""
        mafia_alive = sum(1 for p in self.players.values() if p.role == 'mafia' and p.is_alive)
        others_alive = sum(1 for p in self.players.values() if p.role != 'mafia' and p.is_alive)

        if mafia_alive == 0:
            self.winner = "Villagers"
            self.state = GameState.GAME_OVER
        elif mafia_alive >= others_alive:
            self.winner = "Mafia"
            self.state = GameState.GAME_OVER
        else:
            self.state = GameState.MAFIA_TURN  # Next night cycle

    def get_player_data(self, request_sid=None):
        data = []
        # Check if request_sid belongs to a dead player
        is_requestor_dead = False
        if request_sid in self.players:
            is_requestor_dead = not self.players[request_sid].is_alive

        for sid, p in self.players.items():
            p_data = {
                "sid": sid,
                "name": p.name,
                "is_ready": p.is_ready,
                "is_alive": p.is_alive,
                "has_submitted": sid in self.submitted_votes,
            }
            # Send role if: it's self, OR game is over, OR requestor is dead
            if request_sid == sid or self.state == GameState.GAME_OVER or is_requestor_dead:
                p_data["role"] = p.role
            data.append(p_data)
        return data
