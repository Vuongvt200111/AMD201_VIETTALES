# VIETTALES: Discover the Magic of Vietnamese Folklore
## (Act 1: Thanh Giong, Act 2: Thach Sanh, Act 3: Tam Cam, Act 4: Son Tinh and Thuy Tinh)

> **Course:** AMD201: Advanced Microservices Development and Deployment (COS1303)  
> **Unified Project:** `VIETTALES` (Production Offline-First + Hybrid Cloud Sync)  
> **Overview:** Discover the Magic of Vietnamese Folklore. A multi-act Match-3 tactical RPG inspired by classic Vietnamese legends (Thanh Giong, Thach Sanh, Tam Cam, Son Tinh and Thuy Tinh).  
> **Architecture:** 6 Client Microservices (Python 3.11+ / Pygame-CE / 16-column SQLite WAL) + 4 Cloud Microservices (ASP.NET Core 8.0 / EF Core / SQL Server 2022)  
> **Platforms:** Windows Desktop (`420x720` 9:16, DPI-Aware), Android Mobile (`.apk` Fullscreen Scaled), Docker Compose Cloud Backend  

---

## 1. Quick Start on Desktop Client

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Launch the game (60 FPS, supports --seed N and --disable-service <name> for fault-isolation testing)
python main.py
python main.py --disable-service battle_engine

# 3. Run the 28-test regression and integration suite (100% PASS)
python tests/test_battle_and_microservices.py

# 4. Run the 100-match AI balance simulator and inspect SQLite Anti-Cheat DB
python tools/simulate.py 100
python view_db.py
```

---

## 2. Project Directory Structure (`VIETTALES/`)

```text
VIETTALES/
├── assets/                             # Dong Son Pixel Art, 14 Story scenes, 7 SFX, Times New Roman fonts
├── config/
│   └── game_config.py                  # SSOT balance constants, Five Elements, Pip 3/4/3/5, VI/EN I18N
├── microservices/                      # 6 CLIENT MICROSERVICES (BOUNDED CONTEXTS)
│   ├── auth_profile_service/           # S1: Player profiles and Soft-Delete management
│   ├── battle_engine_service/          # S2: Dual-Pass Scan, Two-Pointer Gravity, 3-Phase FSM, AI Hint
│   ├── inventory_service/              # S3: 4 Sacred Relics, 5 Quality tiers, and Durability wear
│   ├── storage_service/                # S4: 16-column SQLite WAL, Atomic Snapshot, SHA-256, Safe FIFO-50
│   ├── gateway_orchestrator/           # S5: API Gateway / Facade connecting MVC with all services
│   └── sync_service/                   # S6: SyncService, SyncApiClient, and NetworkSyncWorker (3s Wi-Fi probe)
├── mvc/                                # 5-TIER PRESENTATION LAYER (MVC)
│   ├── controllers/game_controller.py  # 9 ScreenState routing, 10s Auto-Hint, Auto-Save Snapshot
│   ├── models/view_models.py           # ScreenState, FloatingText (Zone Stacking), Particle
│   └── views/                          # InGame5TierRenderer (2.5D Auto-Slide/Arcade), Menu, 14-scene Story, Tutorial
├── p4a-recipes/                        # Local python-for-android recipe for pygame-ce 2.5.8 (Python 3.14 + SDL2)
├── saves/                              # Isolated runtime storage (game_data.db, settings.json, active_run.json)
├── Server/                             # CLOUD BACKEND (ASP.NET CORE 8.0 WEB API in C#)
│   ├── Controllers/                    # AuthController (/auth/register, /login) and SyncController (/sync/batch, /my-runs, /leaderboard)
│   ├── Services/                       # AuthService, AntiCheatService (Plausibility + SHA-256), RunHistoryService, LeaderboardService
│   ├── Data/, Models/, DTOs/           # EF Core ApplicationDbContext, ApplicationUser, RunHistory
│   ├── Dockerfile                      # Multi-Stage Docker Build (SDK 8.0 to ASP.NET Runtime 8.0)
│   └── Program.cs                      # Kestrel Pipeline, SnakeCaseLower JSON, JWT HS256, Retry EnsureCreated
├── docker-compose.yml                  # 2-Container Orchestration: amd201-sync-api (Port 5000) + amd201-sqlserver (Port 1433)
├── buildozer.spec                      # Android APK packaging spec (package.name = viettales, arm64-v8a)
├── mobile_buildozer/                   # Google Colab 1-Click Notebook (Build_APK_VIETTALES.ipynb) and APK guide
├── .github/workflows/build_apk.yml     # GitHub Actions CI/CD workflow for Android APK builds
├── tests/                              # 27 Unit and Integration Tests (test_battle_and_microservices.py)
└── tools/                              # Headless Bot Simulator (simulate.py, headless_play.py)
```

---

## 3. Docker Packaging and Deployment (Cloud Backend + SQL Server)

The architecture cleanly separates the Edge Client (Pygame Desktop / Android APK) from the containerized Cloud Backend:

```bash
# Build and start the 2-container stack (ASP.NET Core 8.0 API + SQL Server 2022)
docker compose up -d --build

# Check container status and healthcheck endpoint
docker compose ps
curl http://localhost:5000/api/v1/health
```
- **Swagger UI:** `http://localhost:5000/swagger`
- **Core Endpoints:** `POST /api/v1/auth/register`, `POST /api/v1/sync/batch`, `GET /api/v1/sync/my-runs`, `GET /api/v1/leaderboard/top100`, `GET /api/v1/leaderboard/me`, `GET /api/v1/health`.

---

## 4. Android APK Packaging and Mobile Testing

See [`mobile_buildozer/README_BUILDOZER.md`](./mobile_buildozer/README_BUILDOZER.md) for the complete build and installation guide:
1. **Google Colab (Recommended):** Upload `mobile_buildozer/Build_APK_VIETTALES.ipynb` and the POSIX source archive to Google Colab, then run all cells to cross-compile `pygame-ce 2.5.8` (SDL2, `arm64-v8a`) and download the `.apk`.
2. **GitHub Actions CI/CD:** Push the repository to GitHub; `.github/workflows/build_apk.yml` automatically builds and publishes the `VIETTALES-Android-APK` artifact.
3. **Android Device Installation:** Transfer the `.apk` to an Android 7.0+ (API 24 to 34, 64-bit `arm64-v8a`) device, enable *Install unknown apps*, and play fullscreen touch-native (`pygame.SCALED | pygame.FULLSCREEN`) fully offline.
