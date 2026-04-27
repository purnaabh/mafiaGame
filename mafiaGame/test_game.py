from game import GameManager, GameState

def test_role_distribution():
    gm = GameManager()
    for i in range(4):
        gm.add_player(f"sid{i}", f"Player{i}")
    
    dist = gm.get_distribution()
    assert dist['mafia'] == 1
    assert dist['detective'] == 1
    assert dist['doctor'] == 1
    
    gm.assign_roles()
    roles = [p.role for p in gm.players.values()]
    assert 'mafia' in roles
    assert 'detective' in roles
    assert 'doctor' in roles

def test_mafia_vote_resolution():
    gm = GameManager()
    # 4 players: 1 mafia, 1 detective, 1 doctor, 1 villager
    for i in range(4):
        gm.add_player(f"sid{i}", f"Player{i}")
    gm.assign_roles()
    
    # Force roles for deterministic test
    players = list(gm.players.values())
    players[0].role = 'mafia'
    players[1].role = 'detective'
    players[2].role = 'doctor'
    players[3].role = 'villager'
    
    gm.select_vote("sid0", "sid3") # Mafia selects villager
    gm.submit_vote("sid0")         # Mafia confirms vote
    gm.resolve_mafia_turn()
    assert gm.mafia_target == "sid3"

def test_doctor_save_logic():
    gm = GameManager()
    for i in range(4):
        gm.add_player(f"sid{i}", f"Player{i}")
    gm.assign_roles()
    
    # Mafia kills sid3, Doctor saves sid3
    players = list(gm.players.values())
    players[0].role = 'mafia'
    players[1].role = 'detective'
    players[2].role = 'doctor'
    players[3].role = 'villager'
    
    gm.select_vote("sid0", "sid3")  # Mafia selects villager
    gm.submit_vote("sid0")           # Mafia confirms
    gm.resolve_mafia_turn()
    
    gm.select_vote("sid2", "sid3")  # Doctor selects to save
    gm.submit_vote("sid2")           # Doctor confirms
    gm.resolve_doctor_turn()
    
    gm.resolve_night()
    assert gm.killed_player_sid is None
    assert gm.players["sid3"].is_alive is True

def test_win_condition_mafia():
    gm = GameManager()
    for i in range(4):
        gm.add_player(f"sid{i}", f"Player{i}")
    gm.assign_roles()
    
    players = list(gm.players.values())
    players[0].role = 'mafia'
    players[1].role = 'detective'
    players[2].role = 'doctor'
    players[3].role = 'villager'
    
    # Kill detective
    players[1].is_alive = False
    # Kill doctor
    players[2].is_alive = False
    
    gm.resolve_night() # Should detect mafia wins (1 mafia vs 1 villager)
    assert gm.winner == "Mafia"
    assert gm.state == GameState.GAME_OVER

def test_day_vote_resolution():
    """All alive players vote; most-voted player gets eliminated."""
    gm = GameManager()
    for i in range(4):
        gm.add_player(f"sid{i}", f"Player{i}")
    gm.assign_roles()

    players = list(gm.players.values())
    players[0].role = 'mafia'
    players[1].role = 'detective'
    players[2].role = 'doctor'
    players[3].role = 'villager'

    gm.state = GameState.DAY_VOTE
    # 3 players vote for sid0 (the mafia)
    for voter_sid in ["sid1", "sid2", "sid3"]:
        gm.select_vote(voter_sid, "sid0")
        gm.submit_vote(voter_sid)

    assert not gm.all_eligible_submitted()  # 4 alive players; only 3 voted so far

    # 4th player votes too
    gm.select_vote("sid0", "sid1")
    gm.submit_vote("sid0")
    assert gm.all_eligible_submitted()

    gm.resolve_day_vote()
    assert gm.day_vote_eliminated == "sid0"  # sid0 had 3 votes
    assert gm.players["sid0"].is_alive is False

def test_day_vote_tie_no_elimination():
    """On a tie in day vote, no one gets eliminated."""
    gm = GameManager()
    for i in range(4):
        gm.add_player(f"sid{i}", f"Player{i}")
    gm.assign_roles()

    players = list(gm.players.values())
    players[0].role = 'mafia'
    players[1].role = 'detective'
    players[2].role = 'doctor'
    players[3].role = 'villager'

    gm.state = GameState.DAY_VOTE
    # 2 vote for sid0, 2 vote for sid1 — a tie
    gm.select_vote("sid1", "sid0"); gm.submit_vote("sid1")
    gm.select_vote("sid2", "sid0"); gm.submit_vote("sid2")
    gm.select_vote("sid0", "sid1"); gm.submit_vote("sid0")
    gm.select_vote("sid3", "sid1"); gm.submit_vote("sid3")

    gm.resolve_day_vote()
    assert gm.day_vote_eliminated is None  # Tie — no one eliminated
    assert all(p.is_alive for p in gm.players.values())

if __name__ == "__main__":
    test_role_distribution()
    test_mafia_vote_resolution()
    test_doctor_save_logic()
    test_win_condition_mafia()
    test_day_vote_resolution()
    print("All core logic tests passed!")
