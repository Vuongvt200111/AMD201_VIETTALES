import sys
import os

# Auto-configure UTF-8 encoding for Windows console to prevent UnicodeEncodeError
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

# Enable Per-Monitor DPI Awareness on Windows before initializing Pygame
# Prevents Windows DWM bilinear scaling from blurring Times New Roman text on 125%/150% displays
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

import pygame

# Ensure import paths resolve properly across all environments
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from config.game_config import SCREEN_WIDTH, SCREEN_HEIGHT, FPS
from mvc.controllers.game_controller import GameController

def main():
    # 1. Initialize Pygame & Audio
    pygame.init()
    try:
        pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
    except Exception as e:
        print(f"[Warning] Audio mixer initialization failed: {e}")

    # 2. Initialize graphics window simulating 9:16 vertical mobile aspect ratio
    # Auto-detect Android APK environment to enable SCALED | FULLSCREEN fitting phone touchscreens
    is_android = ("ANDROID_PRIVATE" in os.environ) or ("ANDROID_ARGUMENT" in os.environ)
    display_flags = (pygame.SCALED | pygame.FULLSCREEN) if is_android else 0
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), display_flags)
    pygame.display.set_caption("VIETTALES")

    # Initialize frame clock (and window icon if available)
    clock = pygame.time.Clock()

    # Parse fixed random seed from command-line arguments (e.g., python main.py --seed 42)
    seed = None
    if "--seed" in sys.argv:
        try:
            seed_idx = sys.argv.index("--seed") + 1
            if seed_idx < len(sys.argv):
                seed = int(sys.argv[seed_idx])
                print(f"[SEED] Khoi tao voi Hat Ngau Nhien Co Dinh (Fixed Seed) = {seed}", flush=True)
        except ValueError:
            pass

    # Parse optional Chaos Testing flags (e.g., python main.py --disable-service battle_engine)
    disabled_services = []
    i = 1
    while i < len(sys.argv):
        arg = sys.argv[i]
        if arg == "--disable-service" and i + 1 < len(sys.argv):
            disabled_services.append(sys.argv[i + 1])
            i += 2
            continue
        elif arg.startswith("--disable-service="):
            disabled_services.append(arg.split("=", 1)[1])
        i += 1

    # 3. Initialize Master Controller (MVC Presentation Layer)
    controller = GameController(
        surface=screen,
        base_dir=current_dir,
        seed=seed,
        disabled_services=disabled_services
    )

    # 3.5. Start Background Sync Worker (Hybrid Storage)
    controller.gateway.start_sync_worker()

    health_summary = " | ".join(
        f"{k}={v}" for k, v in controller.gateway.get_service_health().items()
    )

    print("HUYEN THOAI CO TICH VIET (ACT 1: THANH GIONG) DA SAN SANG HOAT DONG!", flush=True)
    print(f"Do phan giai mo phong: {SCREEN_WIDTH} x {SCREEN_HEIGHT} (Chuan Mobile 9:16)", flush=True)
    print("Kien truc: Microservices doc lap (Auth, Battle, Inventory, Storage, Gateway, Sync)", flush=True)
    print(f"[SERVICE HEALTH] {health_summary}", flush=True)
    if controller.gateway.disabled_services:
        print(
            f"[CHAOS MODE] Disabled services: {sorted(controller.gateway.disabled_services)}",
            flush=True
        )
    print("Thao tac: Click/Keo chuot de trao doi the ngoc Match-3 & kich hoat ky nang.", flush=True)

    # 4. Main Game Loop (60 FPS)
    while controller.is_running:
        dt = clock.tick(FPS) / 1000.0  # Delta time in seconds

        # Poll input events
        for event in pygame.event.get():
            controller.handle_event(event)

        # Update game logic & animations
        controller.update(dt)

        # Render 5-tier UI
        controller.render()

        # Present frame to display
        pygame.display.flip()

    # 5. Exit application
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
