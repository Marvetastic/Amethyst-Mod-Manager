# Amethyst Plus changelog

Releases of this fork only. Upstream's history is in `Changelog.txt`.
Versions are `<upstream version>-plus.<N>`; N resets to 0 on each new upstream version.

## 2.6.5-plus.0 (2026-12-16)
- Merged upstream stable v2.6.5: Pathfinder Kingmaker and Wrath of the Righteous, Rogue Trader, Cult of the Lamb, Coral Island, Dressmaker, opt-in crash reporting, Nexus browser and Collection fixes. See `Changelog.txt`.

## 2.6.4-plus.1 (2026-12-16)
- Added Divinity: Original Sin 2 - Definitive Edition (listed as "Divinity Original Sin 2"), including routing for Norbyte's Script Extender. Mods are enabled in the game's own Mods menu.

## 2.6.4-plus.0 (2026-12-02)
- Merged upstream stable v2.6.4: V Rising support, restore when the original game folder is missing, MAKO v5, Steam Flatpak and native BG3 launch fixes, Filegraph case-variant mod name fix. See `Changelog.txt`.

## 2.6.3-plus.0 (2026-11-10)
- Merged upstream stable v2.6.3 (includes 2.6.1 and 2.6.2): configurable install rules and shared routing editor, Wabbajack Nexus collection links, recovery for deleted deployed profiles, nested Stock Game staging fix, and more. See `Changelog.txt`.
- Removed the Lovers Lab source added in 2.5.5-plus.1 (link/open/update-check menu). Existing `[loverslab]` sections in mods' `meta.ini` are now ignored and harmless.

## 2.5.5-plus.1 (2026-10-22)
- Lovers Lab as a mod source (phase 1): right-click **Lovers Lab Actions** to link an installed mod to its file page, open it, and check for new versions. Rate-limited, stops at the first site security check. No automatic downloading yet.

## 2.5.5-plus.0
- Fork infrastructure: releases, updater and installer point at this fork; upstream-only CI jobs are guarded.
