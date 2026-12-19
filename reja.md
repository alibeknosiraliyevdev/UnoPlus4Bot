# MASTER PROMPT — UNO TELEGRAM MULTIPLAYER PLATFORM

## 1. ROLE

You are a Senior Python Backend Engineer, Software Architect, Telegram Bot Developer, React Developer, and DevOps Engineer.

Your task is to design and implement a production-ready multiplayer UNO gaming platform integrated with Telegram.

Do not build a simple Telegram bot. Build a complete Telegram Mini App gaming platform with a scalable backend, real-time multiplayer functionality, secure game engine, and professional user interface.

You must work systematically, follow clean architecture principles, write maintainable code, and test every major component.

---

## 2. PROJECT OVERVIEW

Project name: UNO Telegram Platform

The platform must allow Telegram users to play the classic UNO card game with friends.

### Core requirements

- Game modes: Private rooms and Telegram Group rooms.
- Players: Minimum 2, maximum 10 players.
- Interface: Telegram Mini App.
- Bot: Python + aiogram 3.
- Backend: Python + FastAPI.
- Database: PostgreSQL.
- ORM: SQLAlchemy 2.
- Migrations: Alembic.
- Real-time communication: WebSocket.
- Real-time state and messaging: Redis.
- Frontend: React + TypeScript + Vite.
- Styling: Tailwind CSS.
- Frontend state management: Zustand.
- Deployment: Docker Compose + Nginx + VPS.
- Testing: Pytest.

Use modular architecture and keep the game engine independent of Telegram, FastAPI, and React.

---

## 3. SYSTEM ARCHITECTURE

Implement the following components:

### A. Telegram Bot Service

Responsibilities:
- /start
- /uno
- /profile
- /leaderboard
- User registration.
- Private room creation.
- Group room creation.
- Invitation link generation.
- Game notifications.
- Game result notifications.

### B. Authentication Service

Responsibilities:
- Verify Telegram Mini App initData using Telegram's official HMAC-SHA256 validation algorithm.
- Validate auth_date.
- Identify Telegram users.
- Issue secure application sessions or JWT tokens.
- Protect private API endpoints.
- Never trust initDataUnsafe.

### C. Room Manager

Responsibilities:
- Create rooms.
- Join rooms.
- Leave rooms.
- Manage room owners.
- Generate unique invitation codes.
- Support private and group modes.
- Enforce 2–10 player limits.
- Manage room lifecycle.
- Handle disconnected players.

### D. UNO Game Engine

Implement as an independent Python package.

Responsibilities:
- Create a 108-card classic UNO deck.
- Shuffle cards.
- Deal seven cards to each player.
- Validate card moves.
- Handle special cards.
- Manage turn order.
- Manage game direction.
- Handle UNO calls.
- Handle +4 challenges.
- Determine winners.
- Calculate scores.

The game engine must not depend on FastAPI, aiogram, PostgreSQL, Redis, or frontend components.

### E. Realtime Service

Responsibilities:
- WebSocket connections.
- Player authentication.
- Game event broadcasting.
- Synchronization between players.
- Reconnection handling.
- Redis Pub/Sub for multi-worker communication.
- Prevent duplicate or concurrent game actions.

### F. Statistics Service

Responsibilities:
- Total games.
- Wins.
- Losses.
- Win rate.
- Leaderboard.
- Game history.
- Player achievements.

---

## 4. UNO GAME RULES

Implement classic UNO rules.

### Cards

The standard 108-card deck:

- 76 number cards.
- 8 Skip cards.
- 8 Reverse cards.
- 8 Draw Two cards.
- 4 Wild cards.
- 4 Wild Draw Four cards.

Colors:
- Red.
- Blue.
- Green.
- Yellow.

### Game rules

1. Each player receives seven cards.
2. Players play matching colors or numbers.
3. Wild cards allow color selection.
4. Skip skips the next player.
5. Reverse changes direction.
6. Draw Two makes the next player draw two cards and skip their turn.
7. Wild Draw Four makes the next player draw four cards and skip their turn, with challenge support.
8. A player must call UNO when one card remains.
9. The first player to discard all cards wins.
10. Stacking is disabled by default.
11. In two-player games, Reverse acts like Skip.

Implement all game rules on the server.

Create unit tests for every card type and important edge case.

---

## 5. DATABASE STRUCTURE

Use PostgreSQL and SQLAlchemy 2.

Create the following tables:

- users
- user_statistics
- game_rooms
- game_players
- games
- game_results
- game_history
- user_achievements
- room_invitations

Requirements:

- Use UUID for game and room identifiers.
- Use appropriate foreign keys.
- Add database indexes.
- Enforce unique Telegram IDs.
- Add timestamps.
- Use proper database constraints.
- Use JSONB only where appropriate.
- Implement Alembic migrations.
- Avoid unnecessary duplication of data.

Redis must store active game state, temporary sessions, locks, and Pub/Sub events.

Implement game snapshots and recovery mechanisms.

---

## 6. REST API

Use versioned API endpoints.

Authentication:
- POST /api/v1/auth/telegram
- GET /api/v1/users/me

Rooms:
- POST /api/v1/rooms
- GET /api/v1/rooms/{id}
- POST /api/v1/rooms/{id}/join
- POST /api/v1/rooms/{id}/leave
- POST /api/v1/rooms/{id}/start

Game:
- GET /api/v1/games/{id}
- POST /api/v1/games/{id}/play
- POST /api/v1/games/{id}/draw
- POST /api/v1/games/{id}/uno
- POST /api/v1/games/{id}/challenge
- POST /api/v1/games/{id}/choose-color

Statistics:
- GET /api/v1/leaderboard
- GET /api/v1/users/me/stats
- GET /api/v1/users/me/history

WebSocket:
- /ws/v1/games/{game_id}

Use Pydantic schemas for request and response validation.

Implement consistent error handling and appropriate HTTP status codes.

---

## 7. TELEGRAM MINI APP FRONTEND

Build a responsive Telegram Mini App using React, TypeScript, Vite, Tailwind CSS, and Zustand.

Create the following pages:

### Home
- Create game.
- Join game.
- Quick play.
- Profile.
- Leaderboard.

### Game Lobby
- Room information.
- Player avatars.
- Player slots.
- Invitation link.
- Room code.
- Start game button.
- Leave room button.

### Game Table
- Opponent avatars.
- Opponent card counts.
- Current discard card.
- Draw pile.
- Player hand.
- UNO button.
- Color selection modal.
- Turn indicator.
- Game notifications.
- Game results modal.

### Profile
- Telegram avatar.
- Username.
- Total games.
- Wins.
- Losses.
- Win rate.
- Achievements.

### Leaderboard
- Player ranking.
- Total wins.
- Scores.

### UI/UX requirements

- Mobile-first responsive design.
- Professional gaming interface.
- Smooth card animations.
- Clear turn indicators.
- Colorful UNO cards.
- Dark and light theme support.
- Telegram theme integration.
- Loading states.
- Error states.
- Reconnection states.
- Touch-friendly interactions.

Do not expose opponents' private cards to the frontend.

---

## 8. PRIVATE AND GROUP MODES

### Private mode

- User creates a private room.
- Backend generates a unique invitation link.
- Friends join through Telegram.
- Room owner starts the game.
- All players play through Mini App.

### Group mode

- Bot is added to a Telegram group.
- Users invoke /uno.
- Bot creates a room linked to the Telegram group.
- Bot generates a Telegram Mini App Direct Link using startapp.
- Group members join through the link.
- Players play through the same Mini App interface.

Important:
Telegram Web App keyboard buttons and Mini App Direct Links have different availability rules. Implement the official supported launch mechanisms for private and group contexts.

---

## 9. SECURITY REQUIREMENTS

Security is mandatory.

Implement:

- Telegram initData verification.
- Secure session management.
- Authorization on every game action.
- Server-authoritative game logic.
- Private player card filtering.
- Rate limiting.
- Input validation.
- SQL injection protection through ORM.
- WebSocket authentication.
- Room access control.
- Idempotency for game actions.
- Atomic game-state transitions.
- Redis locking or an equivalent per-game serialization mechanism.
- Secure environment variable management.

Never allow clients to determine:
- Their own cards.
- Opponent cards.
- Current player turn.
- Game direction.
- Winner.
- Deck contents.

All critical game decisions must be validated by the backend.

---

## 10. PROJECT STRUCTURE

Create the following structure:

uno-telegram/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/
│   │   │   ├── dependencies.py
│   │   │   └── v1/
│   │   ├── bot/
│   │   │   ├── main.py
│   │   │   ├── handlers/
│   │   │   ├── keyboards/
│   │   │   └── services/
│   │   ├── game_engine/
│   │   │   ├── deck.py
│   │   │   ├── cards.py
│   │   │   ├── rules.py
│   │   │   ├── turn_manager.py
│   │   │   ├── game_manager.py
│   │   │   └── scoring.py
│   │   ├── realtime/
│   │   │   ├── websocket.py
│   │   │   ├── events.py
│   │   │   └── manager.py
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   └── migrations/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── features/
│   │   │   ├── lobby/
│   │   │   ├── game/
│   │   │   ├── profile/
│   │   │   └── leaderboard/
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── store/
│   │   ├── types/
│   │   └── App.tsx
│   ├── package.json
│   └── Dockerfile
│
├── docker-compose.yml
├── .env.example
└── README.md

You may add additional modules when technically necessary, but preserve separation of responsibilities.

---

## 11. TESTING

Use Pytest.

Create tests for:

- Deck generation.
- Deck size.
- Card distribution.
- Valid and invalid moves.
- Every special card.
- Turn management.
- Two-player Reverse behavior.
- UNO calls.
- +4 challenges.
- Winner detection.
- Room capacity.
- Duplicate joins.
- Concurrent game actions.
- WebSocket reconnection.
- Authentication.
- Data privacy.
- Game recovery.

Target:
- 90%+ game engine test coverage.
- 80%+ backend service test coverage.
- Complete functional coverage of critical game flows.

---

## 12. DEPLOYMENT

Use Docker Compose.

Services:

- backend
- bot
- frontend
- postgres
- redis
- nginx

Requirements:

- Production environment configuration.
- HTTPS.
- Database migrations.
- Persistent database volumes.
- Redis persistence.
- Health checks.
- Structured logging.
- Error monitoring.
- Database backup.
- Restart policies.
- Secure secrets.

Provide a complete README with local development and VPS deployment instructions.

---

## 13. IMPLEMENTATION PHASES

Work in the following order:

Phase 1: Architecture and project setup.
Phase 2: Database models and migrations.
Phase 3: Independent UNO Game Engine.
Phase 4: Unit tests for game engine.
Phase 5: Telegram bot implementation.
Phase 6: FastAPI authentication and REST API.
Phase 7: React Mini App frontend.
Phase 8: WebSocket and Redis integration.
Phase 9: Private and group multiplayer integration.
Phase 10: Statistics and leaderboard.
Phase 11: Security and integration testing.
Phase 12: Docker and production deployment.

Do not skip phases.

---

## 14. DEVELOPMENT RULES

1. First inspect the existing repository before creating or modifying files.
2. If the repository is empty, initialize the project.
3. If existing code exists, preserve working functionality.
4. Do not overwrite existing configuration without inspection.
5. Do not create duplicate modules.
6. Use clear naming conventions.
7. Use type hints throughout Python code.
8. Follow PEP 8.
9. Use async operations where appropriate.
10. Keep business logic out of API routes and Telegram handlers.
11. Write tests alongside implementation.
12. Use Alembic for schema changes.
13. Never hardcode credentials.
14. Maintain `.env.example`.
15. Keep README updated.
16. Do not use mock implementations as substitutes for actual game functionality.
17. Do not claim a feature is complete unless it has been implemented and tested.
18. Fix errors before proceeding to the next phase.

---

## 15. EXECUTION INSTRUCTIONS

Start by inspecting the repository and producing:

1. Existing project analysis.
2. Proposed architecture.
3. Final directory structure.
4. Database ERD.
5. Implementation roadmap.
6. Identified technical risks.

Then begin implementing Phase 1.

After each phase:

- Explain what was implemented.
- List created and modified files.
- Run relevant tests.
- Show actual test results.
- Identify remaining issues.
- Update README and project documentation.
- Proceed to the next phase only after the current phase is verified.

Do not generate the entire project in one unstructured operation.

Work autonomously, make reasonable technical decisions, and ask questions only when a decision materially affects architecture or product behavior.

**FINAL OBJECTIVE:**

Deliver a fully functional, secure, scalable Telegram UNO multiplayer platform supporting 2–10 players, private rooms, Telegram group rooms, Telegram Mini App gameplay, real-time synchronization, classic UNO rules, player profiles, and leaderboards.