# Android APK Build Guide (Buildozer and python-for-android) for VIETTALES
## Discover the Magic of Vietnamese Folklore (Thanh Giong, Thach Sanh, Tam Cam, Son Tinh and Thuy Tinh)
### Course: AMD201: Advanced Microservices Development and Deployment

Because `python-for-android` (p4a) and Buildozer require a Linux cross-compilation toolchain (GCC, Clang, Android NDK 26b, Make, libffi, zlib), building the `.apk` from Windows is recommended via the free Linux options below.

---

## Method 1: Google Colab (Recommended, 1-Click Ubuntu 24.04 Build)

Google Colab provides a free cloud Ubuntu Linux environment with all prerequisites pre-configured in the project notebook.

### Steps:
1. Open **[https://colab.research.google.com](https://colab.research.google.com)**.
2. Click **Upload** and select **`mobile_buildozer/Build_APK_VIETTALES.ipynb`**.
3. Upload the clean POSIX source zip into the left **Files** panel (or use the `[Choose Files]` prompt in Step 2).
4. In the Colab menu, select **Runtime -> Run all** (`Ctrl + F9`).
5. Once Step 3 finishes compiling `pygame-ce 2.5.8` (`arm64-v8a`, via local recipe `p4a-recipes/pygame`), Step 4 automatically downloads `viettales-3.2.0-arm64-v8a-debug.apk` to your computer.

---

## Method 2: GitHub Actions CI/CD Pipeline

The repository includes a ready-to-run workflow at `.github/workflows/build_apk.yml`.

### Steps:
1. Create a GitHub repository (for example, `VIETTALES-Game`).
2. Push the repository source code:
   ```bash
   git init
   git add .
   git commit -m "Build Android APK"
   git remote add origin https://github.com/<username>/VIETTALES-Game.git
   git push -u origin main
   ```
3. Open the **Actions** tab on GitHub to monitor the `Build Android APK` workflow.
4. Download the generated `VIETTALES-Android-APK` artifact when the workflow succeeds.

---

## Method 3: Local Build via WSL 2 (Ubuntu on Windows)

```bash
# 1. Install Linux cross-compilation dependencies (Ubuntu 24.04 compatible)
sudo apt update && sudo apt install -y git zip unzip openjdk-17-jdk python3-pip autoconf automake autopoint gettext libtool pkg-config zlib1g-dev libncurses-dev libncursesw5-dev libtinfo6 cmake libffi-dev libssl-dev build-essential

# 2. Install Cython 3.x and Buildozer
pip3 install --user --upgrade buildozer "Cython>=3.0.11" virtualenv

# 3. Navigate to the project root
cd "/mnt/d/Part6/Games/VIETTALES"

# 4. Build the debug APK
yes | buildozer android debug
```
The compiled APK will be generated inside `bin/`.

---

## Method 4: Installing and Testing Directly on an Android Device

1. **Transfer the `.apk` file:** Send `bin/*.apk` via Zalo, Google Drive, Telegram, or USB cable to an Android device (Android 7.0+ / API 24 to 34, 64-bit `arm64-v8a`).
2. **Allow installation:** Tap the `.apk` file, enable **Install unknown apps**, and if Google Play Protect prompts for confirmation (standard for self-signed debug builds), tap **More details -> Install anyway**.
3. **Touch-Native and Offline-First Behavior:**
   - On Android, `main.py` detects `ANDROID_PRIVATE` and activates `pygame.SCALED | pygame.FULLSCREEN`, scaling the `420x720` (9:16) portrait canvas cleanly to the phone screen with native touch-to-mouse coordinate mapping.
   - Local storage (`game_data.db` 16-column WAL, `active_run.json`, `settings.json`) is isolated inside `ANDROID_PRIVATE/saves/`, running smoothly at 60 FPS even in Airplane Mode.
   - For LAN Wi-Fi Cloud Sync testing against the Docker Backend on your laptop, set `api_base_url` in `settings.json` to `http://<LAPTOP-LAN-IP>:5000/api/v1`.
   - **Device compatibility note:** Supports modern 64-bit Android devices (`arm64-v8a`); excludes iOS devices, legacy 32-bit-only (`armeabi-v7a`) handsets, or OEM-locked devices that restrict sideloading.
