[app]

# (str) Title of your application
title = VIETTALES - Vietnamese Folklore

# (str) Package name
package.name = viettales

# (str) Package domain (needed for android/ios packaging)
package.domain = org.greenwich.amd201

# (str) Source code where the main.py lives
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,jpeg,gif,wav,mp3,ttf,otf,json,db

# (list) List of directory to exclude (let empty to not exclude anything)
source.exclude_dirs = tests, tools, saves, mobile_buildozer, p4a-recipes, .github, bin, venv, .venv, .vscode, .idea, __pycache__, Server, docker

# (list) List of exclusions using pattern matching
source.exclude_patterns = license,*.pyc,*.pyo,*.tmp,*.log,*.zip,*.db-wal,*.db-shm

# (str) Application versioning
version = 0.0.1

# (list) Application requirements
# comma separated e.g. requirements = sqlite3,kivy
# Use local recipe ./p4a-recipes/pygame to build pygame-ce 2.5.8 (supports Python 3.14 + SDL2)
# and exclude numpy to avoid Fortran/BLAS compilation errors on Android NDK 26b
requirements = python3,sdl2,pygame,pillow,requests,urllib3,certifi,idna,charset_normalizer,sqlite3

# (str) python-for-android bootstrap, branch & local recipes (pygame-ce 2.5.8 via 'pygame' recipe)
p4a.bootstrap = sdl2
p4a.branch = develop
p4a.local_recipes = ./p4a-recipes

# (str) Supported orientation (one of landscape, sensorLandscape, portrait or all)
orientation = portrait

# (bool) Indicate if the application should be fullscreen to not
fullscreen = 1

#
# Android specific
#

# (int) Target Android API, should be as high as possible.
android.api = 34

# (int) Minimum API your APK / AAB will support.
android.minapi = 24

# (str) Android NDK version to use
android.ndk = 26b

# (bool) Use --private data storage (True) or --dir public storage (False)
android.private_storage = True

# (list) Permissions
android.permissions = INTERNET, ACCESS_NETWORK_STATE, WAKE_LOCK

# (list) The Android archs to build for, choices: armeabi-v7a, arm64-v8a, x86, x86_64
# Build only arm64-v8a (64-bit standard for 99% of 2018-2026 Android phones) to cut Colab build time by 50%
android.archs = arm64-v8a

# (bool) Allow backup
android.allow_backup = True

# (str) Presplash background color (for loading)
android.presplash_color = #261D17

# (bool) Automatically accept SDK licenses
android.accept_sdk_license = True

# (list) Gradle dependencies
android.gradle_dependencies = 

# Buildozer settings

[buildozer]

# (int) Log level (0 = error only, 1 = info, 2 = debug with command-output)
# Keep = 2 so buildozer_build.log always captures full compiler errors; Colab Step 3 filters out [DEBUG] lines
log_level = 2

# (int) Display warning if buildozer is run as root (0 = False, 1 = True)
# Set = 0 for fully automated execution on Google Colab & Docker without [y/n] prompts
warn_on_root = 0
