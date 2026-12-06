import glob
import os
import shutil
import subprocess
import pythonforandroid.recipes.pygame as _p4a_pygame

_BasePygameRecipe = type(_p4a_pygame.recipe)


class PygameCEAndroidRecipe(_BasePygameRecipe):
    """
    Local python-for-android recipe override for VIETTALES.
    Compiles pygame-ce 2.5.8 (native Python 3.14 + Android SDL2 support)
    while inheriting p4a's tested SDL2/Setup.Android.SDL2.in cross-compilation pipeline.
    """

    name = "pygame"
    site_packages_name = "pygame"
    version = "2.5.8"
    url = "https://github.com/pygame-community/pygame-ce/archive/refs/tags/{version}.tar.gz"
    md5sum = None
    sha512sum = None
    patches = []
    hostpython_prerequisites = ["Cython>=3.0.11", "setuptools", "wheel", "packaging"]

    def build_arch(self, arch):
        # Install Cython into hostpython3 right before compiling C extensions
        # (hostpython3 is guaranteed to exist in build_arch, unlike prebuild_arch)
        hp = getattr(self, "hostpython_location", None) or getattr(self.ctx, "hostpython", None)
        if hp and os.path.exists(hp):
            subprocess.run(
                [hp, "-m", "pip", "install", "-q", "Cython>=3.0.11", "setuptools", "wheel", "packaging"],
                check=True,
            )
        super().build_arch(arch)

    def get_recipe_env(self, arch):
        env = super().get_recipe_env(arch)
        env["PYGAME_DETECT_AVX2"] = "0"
        return env

    def install_python_package(self, arch, name=None, env=None, is_dir=True):
        """
        Bypass PEP-517 isolated pip install . (which triggers desktop SDL2 auto-config
        in pygame-ce's pyproject.toml). Instead, assemble Python modules alongside the
        already-compiled Android ARM64 .so extensions and copy directly into site-packages.
        """
        build_dir = self.get_build_dir(arch.arch)
        hp = getattr(self, "hostpython_location", None) or getattr(self.ctx, "hostpython", None)
        rec_env = env if env is not None else self.get_recipe_env(arch)
        subprocess.run([hp, "setup.py", "build_py"], cwd=build_dir, env=rec_env, check=True)
        lib_dirs = sorted(glob.glob(os.path.join(build_dir, "build", "lib*", "pygame")))
        if not lib_dirs:
            raise RuntimeError(f"Compiled pygame package not found under {build_dir}/build/lib*/pygame")
        src_pkg = lib_dirs[-1]
        dst_pkg = os.path.join(self.ctx.get_python_install_dir(arch.arch), "pygame")
        if os.path.exists(dst_pkg):
            shutil.rmtree(dst_pkg)
        shutil.copytree(src_pkg, dst_pkg)


recipe = PygameCEAndroidRecipe()
