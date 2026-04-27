const socket = io();

// UI Elements
const screens = {
    join: document.getElementById('join-screen'),
    lobby: document.getElementById('lobby-screen'),
    game: document.getElementById('game-screen'),
    gameOver: document.getElementById('game-over-screen')
};

const nameInput = document.getElementById('name-input');
const joinBtn = document.getElementById('join-btn');
const readyBtn = document.getElementById('ready-btn');
const playerList = document.getElementById('player-list');
const playerGridGame = document.getElementById('player-grid-game');
const distDisplay = document.getElementById('distribution-display');
const timerDisplay = document.getElementById('timer-display');
const phaseText = document.getElementById('phase-text');
const myRoleText = document.getElementById('my-role-text');
const gameInfo = document.getElementById('game-info');
const deadOverlay = document.getElementById('dead-overlay');
const winnerText = document.getElementById('winner-text');
const finalRoles = document.getElementById('final-roles');
const topRoleToggle = document.getElementById('top-role-toggle');
const toggleRolesBtn = document.getElementById('toggle-roles-btn');
const closeDeadBtn = document.getElementById('close-dead-btn');

// Day vote countdown widget
const dvcdWidget = document.getElementById('day-vote-countdown-widget');
const dvcdSeconds = document.getElementById('dvcd-seconds');

// Vote confirmation panel
const voteConfirmPanel = document.getElementById('vote-confirm-panel');
const voteConfirmName = document.getElementById('vote-confirm-name');
const submitVoteBtn = document.getElementById('submit-vote-btn');
const voteSubmitStatus = document.getElementById('vote-submit-status');

let myRole = null;
let mafiaTeammates = []; // SIDs of mafia teammates (only set if I am mafia)
let currentPhase = null;
let isDead = false;
let showRolesEnabled = false;
let lastPlayersData = [];
let selectedTargetSid = null;   // Currently selected (not yet submitted)
let hasSubmittedVote = false;   // Whether I've confirmed my vote this phase

// ─── Join ────────────────────────────────────────────────────────────────────
joinBtn.onclick = () => {
    const name = nameInput.value.trim();
    if (name) {
        socket.emit('join', { name });
        showScreen('lobby');
    }
};

// Enter key to join
nameInput.addEventListener('keydown', e => { if (e.key === 'Enter') joinBtn.click(); });

// ─── Ready ───────────────────────────────────────────────────────────────────
readyBtn.onclick = () => {
    socket.emit('toggle_ready');
};

// ─── Death popup close ───────────────────────────────────────────────────────
closeDeadBtn.onclick = () => {
    deadOverlay.classList.add('hidden');
    topRoleToggle.classList.remove('hidden');
};

// ─── Toggle roles (top-right button) ─────────────────────────────────────────
toggleRolesBtn.onclick = () => {
    showRolesEnabled = !showRolesEnabled;
    toggleRolesBtn.innerText = showRolesEnabled ? '👁 HIDE ROLES' : '👁 SHOW ROLES';
    if (showRolesEnabled) {
        socket.emit('get_all_roles');
    }
    renderGameGrid(lastPlayersData);
};

// ─── Submit vote button ───────────────────────────────────────────────────────
submitVoteBtn.onclick = () => {
    if (selectedTargetSid && !hasSubmittedVote) {
        socket.emit('submit_vote');
        hasSubmittedVote = true;
        submitVoteBtn.disabled = true;
        submitVoteBtn.innerText = '⏳ Vote submitted';
        voteConfirmPanel.classList.add('submitted');
        voteSubmitStatus.classList.remove('hidden');
    }
};

// ─── Helpers ─────────────────────────────────────────────────────────────────
function showScreen(key) {
    Object.values(screens).forEach(s => s.classList.add('hidden'));
    screens[key].classList.remove('hidden');
}

function resetVoteUI() {
    selectedTargetSid = null;
    hasSubmittedVote = false;
    voteConfirmPanel.classList.add('hidden');
    voteConfirmPanel.classList.remove('submitted');
    voteSubmitStatus.classList.add('hidden');
    submitVoteBtn.disabled = false;
    submitVoteBtn.innerText = '✅ CONFIRM VOTE';
    voteConfirmName.innerText = '—';
}

// ─── Socket events ────────────────────────────────────────────────────────────
socket.on('game_update', (data) => {
    lastPlayersData = data.players;

    // Check if my own submitted status was reset (new phase)
    const me = data.players.find(p => p.sid === socket.id);
    if (me && !me.has_submitted && hasSubmittedVote) {
        // New phase started; reset vote state
        resetVoteUI();
    }

    updateUI(data);
});

socket.on('timer', (data) => {
    const t = data.seconds > 0 ? data.seconds : '';
    timerDisplay.innerText = t;
    const bar = document.getElementById('game-timer');
    // Timer bar normalised: night phases = 30s, day vote = 105s
    const maxSecs = currentPhase === 'DAY_VOTE' ? 105 : 30;
    if (bar) bar.style.width = `${(data.seconds / maxSecs) * 100}%`;
});

// Pre-vote countdown (shows "Voting starts in X" on top-right)
socket.on('day_vote_countdown', (data) => {
    if (data.seconds > 0) {
        dvcdWidget.classList.remove('hidden');
        dvcdSeconds.innerText = data.seconds;
        // Pulse animation reset
        dvcdSeconds.classList.remove('pulse');
        void dvcdSeconds.offsetWidth; // reflow
        dvcdSeconds.classList.add('pulse');
    } else {
        dvcdWidget.classList.add('hidden');
    }
});

socket.on('private_role', (data) => {
    myRole = data.role;
    mafiaTeammates = data.mafia_teammates || [];

    myRoleText.innerText = data.role.toUpperCase();
    myRoleText.className = `role-${data.role}`;
    document.getElementById('role-reveal').classList.remove('hidden');
    setTimeout(() => {
        document.getElementById('role-reveal').classList.add('hidden');
    }, 5000);
});

socket.on('detective_result', (data) => {
    gameInfo.innerText = data.is_mafia
        ? '✅ Person you suspected IS MAFIA!'
        : '❌ Person you suspected IS NOT mafia.';
    setTimeout(() => gameInfo.innerText = '', 5000);
});

// ─── UI Update ────────────────────────────────────────────────────────────────
function updateUI(data) {
    const { state, players, distribution, winner } = data;
    const prevPhase = currentPhase;
    currentPhase = state;

    // Reset vote UI when phase transitions
    if (prevPhase !== state && state !== 'RESOLUTION' && state !== 'GAME_OVER') {
        resetVoteUI();
    }

    if (state === 'LOBBY' || state === 'COUNTDOWN') {
        dvcdWidget.classList.add('hidden');
        renderLobby(players, distribution);
    } else if (state === 'GAME_OVER') {
        dvcdWidget.classList.add('hidden');
        topRoleToggle.classList.add('hidden');
        renderGameOver(winner, players);
    } else {
        showScreen('game');
        renderGameGrid(players);
        updatePhaseBanner(state, data);
        updateVotePanel(state, players);

        // Hide vote confirm + submit on resolution/role reveal
        if (state === 'RESOLUTION' || state === 'ROLE_REVEAL') {
            voteConfirmPanel.classList.add('hidden');
            voteSubmitStatus.classList.add('hidden');
        }

        // Check if I just died
        const me = players.find(p => p.sid === socket.id);
        if (me && !me.is_alive && !isDead) {
            isDead = true;
            showDeathPopup();
        }
    }
}

function showDeathPopup() {
    deadOverlay.classList.remove('hidden');
    setTimeout(() => {
        if (!deadOverlay.classList.contains('hidden')) {
            deadOverlay.classList.add('hidden');
            topRoleToggle.classList.remove('hidden');
        }
    }, 5000);
}

// ─── Vote panel helper ────────────────────────────────────────────────────────
function updateVotePanel(state, players) {
    const isVotingPhase = ['MAFIA_TURN', 'DETECTIVE_TURN', 'DOCTOR_TURN', 'DAY_VOTE'].includes(state);
    if (!isVotingPhase || isDead) {
        voteConfirmPanel.classList.add('hidden');
        return;
    }

    // Check if I (alive) have already submitted
    const me = players.find(p => p.sid === socket.id);
    if (me && me.has_submitted) {
        hasSubmittedVote = true;
        voteConfirmPanel.classList.add('submitted');
        submitVoteBtn.disabled = true;
        submitVoteBtn.innerText = '⏳ Vote submitted';
        voteConfirmPanel.classList.remove('hidden');
        voteSubmitStatus.classList.remove('hidden');
    }
}

// ─── Lobby ────────────────────────────────────────────────────────────────────
function renderLobby(players, dist) {
    showScreen('lobby');
    distDisplay.innerHTML = `
        <span style="color:var(--mafia)">Mafia: ${dist.mafia}</span>
        <span style="color:var(--detective)">Detective: ${dist.detective}</span>
        <span style="color:var(--doctor)">Doctor: ${dist.doctor}</span>
        <span style="color:var(--villager)">Villagers: ${dist.villager}</span>
    `;
    playerList.innerHTML = '';
    players.forEach(p => {
        const div = document.createElement('div');
        div.className = `player-card ${p.is_ready ? 'ready' : ''}`;
        div.innerText = p.name + (p.sid === socket.id ? ' (YOU)' : '');
        playerList.appendChild(div);
    });

    const me = players.find(p => p.sid === socket.id);
    if (me) {
        readyBtn.innerText = me.is_ready ? 'NOT READY' : 'READY';
        readyBtn.style.background = me.is_ready ? 'var(--mafia)' : 'var(--primary)';
    }
}

// ─── Game Grid ────────────────────────────────────────────────────────────────
function renderGameGrid(players) {
    playerGridGame.innerHTML = '';
    const isMafiaTurn = currentPhase === 'MAFIA_TURN';
    const isDayVote = currentPhase === 'DAY_VOTE';

    players.forEach(p => {
        const div = document.createElement('div');
        const isSelf = p.sid === socket.id;
        const isMyMafiaTeammate = mafiaTeammates.includes(p.sid);

        // Mafia can't vote for other mafia during mafia turn
        const isMafiaVotingMafia = isMafiaTurn && myRole === 'mafia' && isMyMafiaTeammate;
        const isDeadCard = !p.is_alive;

        let classes = 'player-card';
        if (isDeadCard) classes += ' dead';
        if (isMafiaVotingMafia) classes += ' disabled';
        if (p.sid === selectedTargetSid) classes += ' selected';
        if (p.has_submitted) classes += ' submitted-vote';

        div.className = classes;

        // Name line
        let nameHtml = isMyMafiaTeammate
            ? `<strong class="mafia-teammate-name">🔴 ${p.name}</strong>`
            : `<strong>${p.name}</strong>`;
        if (isSelf) nameHtml += ' <span style="opacity:0.6">(YOU)</span>';

        // Show vote-submitted checkmark on card
        if (p.has_submitted) {
            nameHtml += ' <span class="vote-check">✔</span>';
        }

        div.innerHTML = nameHtml;

        if (showRolesEnabled && p.role) {
            div.innerHTML += `<br><span class="role-${p.role}">${p.role}</span>`;
        }

        // Clickable only if:
        // 1. Not in a non-voting phase
        // 2. Alive, not dead ourselves, not disabled, not self
        // 3. Haven't already submitted vote
        const isVotingPhase = ['MAFIA_TURN', 'DETECTIVE_TURN', 'DOCTOR_TURN', 'DAY_VOTE'].includes(currentPhase);

        // Doctor can save themselves; everyone else cannot vote for themselves
        const canTargetSelf = currentPhase === 'DOCTOR_TURN' && myRole === 'doctor' && isSelf;

        if (isVotingPhase && p.is_alive && !isDead && !isMafiaVotingMafia && (!isSelf || canTargetSelf) && !hasSubmittedVote) {
            // During day vote, dead players can't be voted for (they're hidden)
            if (!isDeadCard) {
                div.style.cursor = 'pointer';
                div.onclick = () => {
                    // Deselect all
                    document.querySelectorAll('#player-grid-game .player-card').forEach(c => c.classList.remove('selected'));
                    div.classList.add('selected');

                    selectedTargetSid = p.sid;

                    // Emit selection to server (stage 1)
                    socket.emit('select_vote', { target_sid: p.sid });

                    // Show confirm panel (stage 2 prompt)
                    voteConfirmName.innerText = p.name;
                    voteConfirmPanel.classList.remove('hidden');
                    voteConfirmPanel.classList.remove('submitted');
                    submitVoteBtn.disabled = false;
                    submitVoteBtn.innerText = '✅ CONFIRM VOTE';
                };
            }
        } else if (!isDeadCard && !isMafiaVotingMafia) {
            div.style.cursor = 'default';
        }

        playerGridGame.appendChild(div);
    });
}

// ─── Phase Banner ─────────────────────────────────────────────────────────────
function updatePhaseBanner(state, data) {
    if (state === 'RESOLUTION') {
        const killedSid = data && data.killed_sid;
        if (killedSid) {
            const killedPlayer = data.players.find(p => p.sid === killedSid);
            const killedName = killedPlayer ? killedPlayer.name : 'Someone';
            phaseText.innerHTML = `💀 <span style="color:var(--mafia)">${killedName}</span> was killed last night`;
        } else {
            phaseText.innerHTML = '😮 <span style="color:var(--primary)">No one died</span> last night';
        }
        return;
    }

    const bannerMap = {
        'ROLE_REVEAL': 'Check your role...',
        'MAFIA_TURN': '🔪 Choose a person to kill',
        'DETECTIVE_TURN': '🔍 Choose a person you suspect is mafia',
        'DOCTOR_TURN': '💊 Choose a person you want to save',
        'DAY_VOTE': '🗳 Town Vote — Who is the Mafia?',
    };
    phaseText.innerText = bannerMap[state] || state;
}

// ─── Game Over ────────────────────────────────────────────────────────────────
function renderGameOver(winner, players) {
    showScreen('gameOver');
    winnerText.innerText = `${winner.toUpperCase()} WINS!`;
    winnerText.style.color = winner === 'Mafia' ? 'var(--mafia)' : 'var(--primary)';
    finalRoles.innerHTML = '';
    players.forEach(p => {
        const div = document.createElement('div');
        div.className = `player-card`;
        div.innerHTML = `<strong>${p.name}</strong><br><span class="role-${p.role}">${p.role}</span>`;
        if (!p.is_alive) div.classList.add('dead');
        finalRoles.appendChild(div);
    });
}
