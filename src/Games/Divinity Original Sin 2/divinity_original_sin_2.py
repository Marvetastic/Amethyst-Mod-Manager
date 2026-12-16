"""
divinity_original_sin_2.py
Game handler for Divinity: Original Sin 2 - Definitive Edition (Proton).

Mod structure:
  .pak mods deploy into the Proton prefix:
    drive_c/users/steamuser/Documents/Larian Studios/
      Divinity Original Sin 2 Definitive Edition/Mods/
  Loose override files (Public/, Mods/, ...) go to <game>/DefEd/Data/.
  Staged mods live in Profiles/Divinity Original Sin 2/mods/

The manager does not write modsettings.lsx: enable and order the deployed
mods in the game's own Mods menu.

Norbyte's Script Extender is a single DXGI.dll that sits beside EoCApp.exe.
The deploy pipeline gives a dxgi.dll found there a native-first Wine override.
The author's Proton instructions also set PROTON_NO_ESYNC=1 in the Steam
launch options, which the manager leaves to the user.
"""

from pathlib import Path

from Games.base_game import BaseGame
from Utils.deployment import (
    CustomRule, LinkMode, deploy_filemap, deploy_core,
    load_per_mod_strip_prefixes, load_separator_deploy_paths,
    expand_separator_deploy_paths, cleanup_custom_deploy_dirs, move_to_core,
    restore_data_core,
)
from Utils.mods.modlist import read_modlist
from Utils.config_paths import get_profiles_dir

_PROFILES_DIR = get_profiles_dir()

# Path inside the Proton prefix where the game reads .pak mods from
_MODS_SUBPATH = Path(
    "drive_c/users/steamuser/Documents/Larian Studios/"
    "Divinity Original Sin 2 Definitive Edition/Mods"
)


class DivinityOriginalSin2(BaseGame):

    def __init__(self):
        self._game_path: Path | None = None
        self._prefix_path: Path | None = None
        self._deploy_mode: LinkMode = LinkMode.HARDLINK
        self._staging_path: Path | None = None
        self.load_paths()

    # -----------------------------------------------------------------------
    # Identity
    # -----------------------------------------------------------------------

    @property
    def name(self) -> str:
        # No colon: the name is also used as a folder name.
        return "Divinity Original Sin 2"

    @property
    def game_id(self) -> str:
        return "divinity_original_sin_2"

    @property
    def exe_name(self) -> str:
        return "DefEd/bin/EoCApp.exe"

    @property
    def steam_id(self) -> str:
        return "435150"

    @property
    def nexus_game_domain(self) -> str:
        return "divinityoriginalsin2definitiveedition"

    @property
    def plugin_extensions(self) -> list[str]:
        return []

    @property
    def loot_sort_enabled(self) -> bool:
        return False

    @property
    def loot_game_type(self) -> str:
        return ""

    @property
    def loot_masterlist_url(self) -> str:
        return ""

    @property
    def conflict_ignore_filenames(self) -> set[str]:
        return {"info.json", "*.txt"}

    @property
    def frameworks(self) -> dict[str, str]:
        return {"Script Extender": "DefEd/bin/DXGI.dll"}

    # -- Mod structure -------------------------------------------------------

    @property
    def mod_required_top_level_folders(self) -> set[str]:
        return {"data", "bin", "public", "mods", "generated", "localization"}

    @property
    def mod_required_file_types(self) -> set[str]:
        return {".pak"}

    @property
    def mod_auto_strip_until_required(self) -> bool:
        return True

    @property
    def mod_install_as_is_if_no_match(self) -> bool:
        return True

    @property
    def custom_routing_rules(self) -> list:
        return [
            CustomRule(rule_id="divinity_original_sin_2:script_extender",
                       dest="DefEd/bin", filenames=["DXGI.dll"], flatten=True),
            CustomRule(rule_id="divinity_original_sin_2:public", dest="DefEd/Data",
                       folders=["Public"], flatten=True),
            # .pak files packaged under Mods/ must still reach the Documents
            # Mods folder; only unpacked mod files belong in the game Data.
            CustomRule(rule_id="divinity_original_sin_2:mods", dest="DefEd/Data",
                       folders=["Mods"], flatten=True, exclude_extensions=[".pak"]),
            CustomRule(rule_id="divinity_original_sin_2:generated", dest="DefEd/Data",
                       folders=["Generated"], flatten=True),
            CustomRule(rule_id="divinity_original_sin_2:localization", dest="DefEd/Data",
                       folders=["Localization"], flatten=True),
            CustomRule(rule_id="divinity_original_sin_2:bin", dest="DefEd",
                       folders=["bin"], flatten=True),
            CustomRule(rule_id="divinity_original_sin_2:data", dest="DefEd",
                       folders=["Data"], flatten=True),
        ]

    # -----------------------------------------------------------------------
    # Paths
    # -----------------------------------------------------------------------

    def get_game_path(self) -> Path | None:
        return self._game_path

    def get_mod_data_path(self) -> Path | None:
        if self._prefix_path is None:
            return None
        return self._prefix_path / _MODS_SUBPATH

    def get_mod_staging_path(self) -> Path:
        if self._staging_path is not None:
            return self._staging_path / "mods"
        return _PROFILES_DIR / self.name / "mods"

    def get_hardlink_deploy_targets(self) -> list[tuple[str, "Path | None"]]:
        return [
            ("Game directory", self._game_path),
            ("Proton prefix", self._prefix_path),
        ]

    def set_staging_path(self, path: "Path | str | None") -> None:
        self._staging_path = Path(path) if path else None
        self.save_paths()

    def get_prefix_path(self) -> Path | None:
        return self._prefix_path

    def get_deploy_mode(self) -> LinkMode:
        return self._deploy_mode

    def set_deploy_mode(self, mode: LinkMode) -> None:
        self._deploy_mode = mode
        self.save_paths()

    def set_prefix_path(self, path: Path | str | None) -> None:
        self._prefix_path = Path(path) if path else None
        self.save_paths()

    # -----------------------------------------------------------------------
    # Deployment
    # -----------------------------------------------------------------------

    def deploy(self, log_fn=None, mode: LinkMode = LinkMode.HARDLINK,
               profile: str = "default", progress_fn=None) -> None:
        """Deploy staged mods into the prefix Mods folder.

        Workflow:
          1. Move everything currently in Mods/ → Mods_Core/
          2. Route loose override files into the game's DefEd/Data/
          3. Transfer the remaining mod files into Mods/ (.pak flattened)
          4. Fill gaps with the files from Mods_Core/
        """
        _log = log_fn or (lambda _: None)

        if self._prefix_path is None:
            raise RuntimeError("Prefix path is not configured.")

        mods_dir = self._prefix_path / _MODS_SUBPATH
        filemap  = self.get_effective_filemap_path()
        staging  = self.get_effective_mod_staging_path()

        mods_dir.mkdir(parents=True, exist_ok=True)

        from Utils.filegraph.deploy import input_ready
        if not input_ready():
            raise RuntimeError(
                f"filemap.txt not found: {filemap}\n"
                "Run 'Build Filemap' before deploying."
            )

        _log("Step 1: Moving Mods/ → Mods_Core/ ...")
        move_to_core(mods_dir, log_fn=_log)

        profile_dir = self.get_profile_root() / "profiles" / profile
        per_mod_strip = load_per_mod_strip_prefixes(profile_dir)
        _sep_deploy = load_separator_deploy_paths(profile_dir)
        _sep_entries = read_modlist(profile_dir / "modlist.txt") if _sep_deploy else []
        per_mod_deploy = expand_separator_deploy_paths(_sep_deploy, _sep_entries) or None
        custom_exclude: set[str] = set()
        if self._game_path is not None:
            _log("Step 2: Routing loose files into DefEd/Data/ ...")
            custom_exclude = self._deploy_custom_routing_rules(mode, log_fn)

        _log(f"Step 3: Transferring mod files into Mods/ ({mode.name}) ...")
        linked_mod, placed = deploy_filemap(filemap, mods_dir, staging,
                                            exclude=custom_exclude or None,
                                            mode=mode,
                                            strip_prefixes=self.mod_folder_strip_prefixes,
                                            per_mod_strip_prefixes=per_mod_strip,
                                            per_mod_deploy_dirs=per_mod_deploy,
                                            log_fn=_log,
                                            progress_fn=progress_fn,
                                            core_dir=mods_dir.parent / (mods_dir.name + "_Core"),
                                            # Mods ship .pak files in assorted
                                            # wrapper folders; the game reads
                                            # them from the top of Mods/.
                                            flatten_extensions={".pak"})

        _log("Step 4: Filling gaps with existing files from Mods_Core/ ...")
        linked_core = deploy_core(mods_dir, placed, mode=mode, log_fn=_log)

        _log(
            f"Deploy complete. {linked_mod} mod + {linked_core} existing "
            f"file(s) in Mods/. Enable new mods in the game's Mods menu."
        )

    def restore(self, log_fn=None, progress_fn=None) -> None:
        """Remove deployed mods and restore the original Mods folder."""
        self._restore_custom_routing_rules(log_fn)
        _log = log_fn or (lambda _: None)

        if self._prefix_path is None:
            raise RuntimeError("Prefix path is not configured.")

        mods_dir = self._prefix_path / _MODS_SUBPATH

        _profile_dir = self._active_profile_dir
        _entries = read_modlist(_profile_dir / "modlist.txt") if _profile_dir else []
        cleanup_custom_deploy_dirs(_profile_dir, _entries, log_fn=_log, game=self)

        _log("Restore: clearing Mods/ and moving Mods_Core/ back ...")
        restored = restore_data_core(
            mods_dir, overwrite_dir=self.get_effective_overwrite_path(),
            log_fn=_log, game=self, profile_dir=self._active_profile_dir)
        _log(f"  Restored {restored} file(s). Mods_Core/ removed.")
        _log("Restore complete.")
