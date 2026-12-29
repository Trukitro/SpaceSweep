# Changelog

## 2.1.0 — 2026-12-29

- **Move a big folder, from simple mode.** It finds folders over 1 GB you haven't changed in a while, proposes one at a time with the disk already chosen, and explains it in three lines.
  - The folder still opens from its usual place. Every file is copied and checked, and the original stays on C: until you have looked and press *Free*. A card on Home reminds you of that last step.
  - Only disks inside the PC with a clean record are used: no USB disks, none that Windows flagged for repair, that disconnected this week or lost writes this month. If the record can't be read, the disk isn't used.
  - Folders opened by a task, service or shortcut, tools on PATH, code projects and old builds are left for advanced mode. The engine repeats every check before moving.
  - A note inside the `SpaceSweep` folder on the other disk says not to delete it.
- Fixed: an entry could be missing from Activity if another program had the log open while it was being trimmed, and two actions at the same instant could be listed in the wrong order.

## 2.0.0 — 2026-12-29

- **Simple mode**, on by default: one page that says how your PC is doing and one button. It looks for what can be freed, lists it in plain words, and frees it when you press again.
  - It deletes only what programs **recreate or download again**. Temporary files that can't be recovered, the Recycle Bin and anything of yours are left out. The engine enforces this, not just the page.
  - *Need more space?* opens the Windows Recycle Bin or its list of programs, where you decide.
  - The menu has only Home and Activity.
- **Advanced mode** is everything SpaceSweep already had. The button is at the bottom of the menu, and your choice is remembered.
- Activity now says when what was cleaned is something programs recreate or download again, instead of just *Can't be recovered*.
- The make-believe PC test also runs simple mode, and fails if it deletes anything outside its short list.

## 1.10.0 — 2026-12-29

- **Activity** (new page): everything SpaceSweep deleted, moved or changed, with date, size and files, including what the weekly cleanup and the Downloads rules did on their own. The log starts with this version and stays on your PC.
  - **Undo** from the same page: files come back from the Recycle Bin to their folder, moved folders return, sorted files go back, and compressed folders, startup apps and turned-off disks go back to how they were. It never overwrites a file that is there now.
  - What can't be recovered says so. If Windows deleted something for good because it didn't fit in the Recycle Bin, that shows too.
- **The same card for every Cleanup item**: what it is, what happens if you remove it, whether it can be undone and why it's suggested. **Show files** lists what would be deleted before you decide.
- The confirmation now marks each item as *recreates itself*, *downloads again* or *can't be recovered*.
- **Tested against a make-believe PC**: a test builds a user folder with documents, photos, mail, passwords, chats, saved games and projects, runs every cleanup rule and fails if a single personal file changes. The build stops if it fails.
- Fix: the guard that refuses to delete inside Windows let through any path with `\temp` in it. Now only the contents of `Windows\Temp` and `SoftwareDistribution` pass.
- Fix: cancelling *Sort* halfway lost the undo for the files already moved.

## 1.9.0 — 2026-12-29

- **Find big folders** (Move to another drive page): looks through your own folders for what can leave C: and says what each one is and which disk suits it. It never looks inside Windows, Program Files, ProgramData or AppData, and moves nothing by itself.
  - **Untouched for 30 days**: an archive disk.
  - **AI models**: an internal SSD, where they load much faster.
  - **Old builds**: in a folder of numbered versions it keeps the last three and archives the rest as one group. *Bring back* returns each one to its place.
  - **Idle projects**: whole code projects untouched for 90 days.
- **What it leaves out:** installed programs, folders on PATH, cloud-only files, and source code of active projects. In a git repository it only suggests what git ignores.
- If a scheduled task, a service or a shortcut opens something in a folder, the finder says so, keeps the path working with a link and recommends an internal disk.
- The move dialog now **selects the recommended disk** by itself, and lets you choose between leaving a link and just archiving.
- *Free N GB* counts what the finder found in the last 7 days.
- Fix: archiving a folder without a link now also checks for open programs and the health of the disk.

## 1.8.0 — 2026-12-29

- **Temp cleanup no longer touches work in progress.** It used to delete any file older than 1 day inside `%TEMP%`, even in the middle of a project a tool was still using. Now each folder is all or nothing: it goes only if nothing inside changed in 3 days, holds no git repository and no program has it open.
- **Old Claude sessions** is a new, unchecked item under *Your call*: session folders in `%TEMP%\claude` unchanged for 14 days. The weekly automatic cleanup never includes them.
- **Move to another drive reads every file back.** Before, it compared a sample. Now each file is read again from the target disk itself, not from Windows' memory, and compared. If the folder changes during the copy, the move stops and nothing is altered.
- **The original is kept after a move** until you press **Free original**, which first checks that the copy is still readable and intact. We suggest waiting 7 days; nothing is deleted on its own. The space on C: comes back at that point. *Bring back* is instant while the original is there and the copy hasn't changed.
- **Disks that lost data are called out.** The safety check now counts the times Windows failed to save data on a disk in the last 30 days. Programs and settings are not allowed there; other folders get a warning.
- **The right disk for each folder:** the dialog recommends an internal SSD for programs, build caches and AI models, and an archive disk for folders untouched for a month.

## 1.7.0 — 2026-12-07

- **Move to another drive now checks the app keeps working.** Before moving it reads what the folder holds: programs (exe/dll, folders on PATH such as `.cargo\bin` or the Android `platform-tools`), settings files, caches or plain data, and whether a program from it is open. It also reads what the target disk is: a dock/USB disk or internal, SSD or spinning, and how many times it disconnected or was flagged for repair in the last 7 days.
- Each target gets a verdict with the reasons in plain language. **Safe**, **Careful** (slower disk, or files missing while the dock is off), **Risk** (the app breaks while the dock is off: you must tick that you understand) or **Not allowed**. A disk Windows flagged for repair is never allowed. Programs or settings are never moved to a dock disk that keeps disconnecting. A folder with a running program must be closed first.
- The dialog now proposes the best disk first (internal SSD, then internal HDD, then the dock) instead of the one with the most free space. It shows each disk's kind and stability.
- **Safer suggestions:** instead of a whole tool folder, the list proposes only its heavy cache (`.gradle\caches`, `.cargo\registry` and `.cargo\git`). The programs and their settings stay on C:. Each suggestion shows what it holds.
- **Proof after the move:** a sample of files is compared byte for byte before the swap and again through the link. The app's own check (`cargo --version`, `rustc --version`, `adb version`) runs before and after. If the app worked before and not after, the move is undone automatically and the folder is back as it was.
- The tray warns when a disk holding moved folders isn't connected ("H: is missing: Rust (cargo) won't work"), at most every 6 hours per disk. The Moved folders list shows the same.

## 1.6.0 — 2026-12-07

- **Startup apps** (new page, *Understand the drive* group): lists everything that starts when you sign in, including what Task Manager doesn't show. That covers Run keys (LM Studio appears as `electron.app.LM Studio`), Startup folders, Store apps (Teams, ChatGPT/Codex), scheduled tasks (OneDrive's own start-up task) and services set to Automatic (SQL Server, the ChatGPT/Codex sandbox service).
- For each entry: **how many seconds after sign-in it started**, measured from its process start time. It also shows the memory and CPU it uses now, an estimated impact, and a plain-language note on what it is and whether it's safe to turn off. A timeline shows what started when, and the last 15 boots are kept so you can compare.
- **A switch per entry** that works the way Windows does: the Task Manager flag for Run/Startup folder entries, the Store app's own startup state, `schtasks` for tasks and Automatic → Manual for services (the previous type is remembered). Nothing is deleted, and turning an entry back on restores it exactly. Entries for all users and services ask for administrator once. Windows Defender can't be turned off here.
- **Close now** for a running startup app, after a confirmation.

## 1.5.0 — 2026-12-05

- **Repair disks** (Dock Lab page): explains why Windows keeps asking to *Scan and fix* a drive. Windows asks while NTFS has the drive flagged as damaged, almost always because it dropped off in the middle of a write. **Check disks** lists every flagged or unstable drive with the evidence from the last 7 days: how many times it disconnected and came back, how many times Windows asked to check it, writes that could not be saved, read/write retries, and whether it is plugged in through a hub.
- **Repair** runs `chkdsk X: /f /x` on that drive after one administrator prompt, shows chkdsk's result and output, and checks that the flag is gone, so Windows stops asking. It never runs on its own, never on the system drive, and waits if a fast copy or speed test is using the dock. Past repairs are kept in a short history.
- The tray now warns when a drive gets flagged again ("I: needs repair"), at most every 6 hours per drive, and opens Dock Lab when you click it.

## 1.4.0 — 2026-12-05

- **Fast copy to the dock** (Dock Lab page): pick folders or files and a folder on a dock disk. SpaceSweep copies to one disk at a time with Windows' own copy engine: big files one after another without the cache, small files with several threads (2× faster than one by one), or packed into one uncompressed .zip (about 5× faster). It shows live MB/s against the speed Dock Lab measured for that disk, and the time left. Analyze first to see what will be copied and how long it should take.
- Never overwrites or deletes: files already there and identical are skipped, files with the same name but different content are left alone and listed. If a copy is cancelled or cut off, copying again continues where it stopped. The PC does not go to sleep during a copy.
- Honest limits: on a dock like the DS-4SSD the bays share one channel, so copying to two disks at once is not faster, and big files already go at the disk's maximum (about 65–115 MB/s on a 2.5" HDD).

## 1.3.1 — 2026-12-05

- **Dock Lab** (new page, or `SpaceSweep --dock` for its own window): finds each USB dock, its bridge chip, whether it uses UASP and the real link speed (fix: a USB 3 link is no longer shown as USB 2 behind some hubs). Reads SMART per physical disk with the bundled smartmontools (needs administrator), keeps a local history and exports a JSON report. Old Windows disk errors are no longer blamed on whichever disk has that number now.
- **Speed test per disk**: reads three zones of the disk and can write a temporary file that is verified and deleted. One disk at a time or all together, so you see whether the dock adds up speed or shares one channel. Writes are blocked when a disk has recent errors or SMART alerts.
- **Transfer monitor**: watches a real copy (for example C: → H:) without adding load: speed, IOPS, average I/O size, latency, queue and Windows disk events, with charts, export and the last 8 sessions. Missing data is shown as missing, never as zero.
- Link to the maker's downloads page for the exact dock model. SpaceSweep never flashes firmware.

## 1.2.2 — 2026-12-05

- **Turn off one problem disk**: a failing disk in a USB dock can make Windows run *Error Checking* on it and freeze Explorer every time the dock is plugged in. Each drive card on Home (and each disk on the USB disks page) now has **Turn off**: SpaceSweep finds the disk behind that letter and disables only that disk in Windows, like Device Manager does. Windows stops mounting and checking it, the other disks in the dock keep working, and it stays off across reconnects and restarts. Files are not touched. Turned-off disks are listed on Home and USB disks with **Turn back on**. Windows asks for administrator permission each time.

## 1.2.1 — 2026-12-05

- **Fix: the window stayed blank** when a drive stopped responding (for example a failing disk in a USB dock). Windows can block for minutes asking such a drive for its size, and SpaceSweep waited for it before drawing anything. Each drive is now asked separately with a 3-second limit. A drive that doesn't answer appears on Home as **Not responding**, and the rest of the app ignores it until it answers again.
- The interface texts are drawn before the drive list loads.

## 1.2.0 — 2026-12-05

- **Runs in the notification area**: closing the window keeps SpaceSweep next to the clock. Click the icon to open it; right-click for USB disks, Cleanup, *Start with Windows* and Quit. Opening SpaceSweep again just shows the running window.
- **Start with Windows** (off by default): starts hidden in the notification area when you sign in. Per-user, no administrator needed. Toggle it on the Automatic page or in the tray menu; the choice is saved.
- **Background notifications** while it runs:
  - a USB dock connected at USB 2 although it supports USB 3;
  - a dock that disconnects and reconnects 3 or more times in 10 minutes;
  - new disk errors or retries in the System log;
  - low space on the system drive (under 5 GB or 10% free).
  Clicking a notification opens the right page. Each kind waits between repeats (from 30 minutes to 6 hours), even across restarts.
- The tray icon's tooltip shows free space on C: and each dock's link speed.
- The Automatic page has a new **In the background** card with these switches and the latest notices.
- The installer closes a running SpaceSweep before updating, and the uninstaller removes the start-up entry.

## 1.1.0 — 2026-12-05

- **USB disks** page for external disks and multi-bay docks. For each dock it shows:
  - the speed the port really negotiated (USB 2 at 480 Mbps vs USB 3 at 5/10 Gbps), read from the hub itself;
  - the full path of hubs between the dock and the PC, flagging the motherboard's internal USB 2 hub (the black ports);
  - the driver mode (UASP or BOT), the dock chip, and every disk with its drive letter, size, free space and errors.
- **Plain-language diagnosis with fixes**: USB 2 link, hub in between, disks that keep disconnecting right now, disk errors and retries from the last 30 days, the disk that has most of them, and how much bandwidth each disk gets when they share one cable.
- **Port finder**: re-checks every 2 seconds while you move the cable, and says straight away whether the new port is USB 3.
- **Speed test**: writes and reads a temporary file with the Windows cache bypassed, per disk or all at once (64 MB, 256 MB or 1 GB). The file is always deleted.
- **USB selective suspend**: shows whether Windows may power down USB ports, and turns it off after you confirm.
- **Move data onto USB disks** in *archive* mode: copy, verify, then free the source, with no junction left behind (safe if the dock is unplugged later; works on exFAT too). You are warned if the dock is unstable or on USB 2.
- *Move to another drive* shows archived folders correctly.

## 1.0.0 — 2026-11-11

First stable release.

- **Export report** (Home): one shareable HTML page plus CSV files for Excel. It covers drives, the Cleanup analysis, what grew since the previous scan, cache growth and automatic-task activity. Paths under your user folder are written as `~\…`.
- **GitHub Actions CI**: unit tests, JavaScript syntax check, and portable + installer builds on every push, downloadable as workflow artifacts.
- **winget manifests** for `Trukitro.SpaceSweep` in `packaging/winget`.
- The README is reorganized by what you want to do, with release and CI badges.
- The uninstaller also removes the Explorer right-click entry.

## 0.9.0 — 2026-11-11

- **Duplicates → hard links**: instead of deleting copies, turn them into hard links to the kept file. Both paths keep working and the space is freed. Content is re-verified before each swap, and the swap is atomic. Meant for files that aren't edited; same drive only.
- **Analyze with SpaceSweep** on the Explorer right-click menu for folders and drives. It's per-user, needs no admin, and can be toggled on the Automatic page; the uninstaller removes it. New `--open PATH` command-line option.
- **Restore points** (administrator, in Cleanup): list them with dates and the space they use, delete only the oldest, or open System Protection to set the maximum.

## 0.8.0 — 2026-11-11

- **Recordings** page: clips and screenshots from Xbox Game Bar, NVIDIA ShadowPlay / Instant Replay (path read from its settings), OBS Studio (every profile's recording path) and Steam. Shows size and age per source, with one click to select everything older than 90 days.
- **Smart Recycle Bin** (in Cleanup): reads each item's deletion date and empties only what has been there longer than 7, 30, 90 or 365 days. Recent deletions stay recoverable. The weekly automatic cleanup can do this too.
- **Teams, Slack and Zoom caches** added to *Safe to delete*.
- **Thunderbird search index** (`global-messages-db.sqlite`, often several GB) added to *Your call*. Your mail is not touched.
- **WhatsApp, Telegram and Thunderbird media** shown with step-by-step instructions to shrink them from each app. SpaceSweep never deletes chat media itself.
- Tests no longer leave a test file in your real Recycle Bin.

## 0.7.0 — 2026-11-11

- **Free N GB assistant**: say how much space you need and SpaceSweep builds one plan across all its sources (Cleanup, Recycle Bin, code projects, dev-tool leftovers, compression, moving to another drive, long-unplayed games). Steps are ordered from "nothing lost" to "needs reinstalling", with a running total toward your goal and a button to each page.
- **Compress without deleting**: transparent NTFS compression (LZX or XPRESS, the same as `compact /EXE` and CompactOS) for installed games and rarely-changing tools. It measures the real size on disk, estimates the saving first, and can decompress again. Nothing is deleted.
- **What's new** page: this changelog inside the app. After an update, a window shows only what changed since your previous version.
- **New-version check**: at most once a day against GitHub Releases, with installer or portable download buttons and a sidebar badge. It can be turned off; only public release data is requested.

## 0.6.0 — 2026-11-11

- **Similar photos**: bursts, edited copies and resized versions. Thumbnails come from Windows itself (IShellItemImageFactory through ctypes), so any format Explorer can preview works without an image library. A 64-bit dHash plus banded grouping avoids comparing every pair, and clusters are re-checked so A~B~C chains don't merge unrelated photos. Results show thumbnails, and *keep the largest* selects the rest.
- **Installer** (`SpaceSweepSetup.exe`, Inno Setup): per-user, no admin, Spanish/English. Uninstalling removes the scheduled tasks too. The portable `SpaceSweep.exe` is still published.
- **README screenshots**, generated from the real window by `tools/screenshots.py` with demo data.
- Home lists every section with a one-line description.
- Downloads and My folders show the folder as `~\…` like the rest of the app.

## 0.5.0 — 2026-11-11

- **Duplicates against a backup**: point at your backup folder (for example on J:). Only files that already have an identical copy there are listed, and nothing in the backup is ever offered for deletion.
- **Move to another drive**: copies a heavy folder to another drive, verifies files and bytes, then swaps the original for a directory junction, so programs keep the same path and C: gets the space back. A failure at any step leaves the original untouched. There's a lock test for files in use and a list of moved folders with *Bring back*. It suggests typical candidates (LM Studio, Ollama, Hugging Face, Android SDK, Rust/Cargo, Gradle, Maven, NuGet) and adds a *move* button to every folder in Disk explorer.
- **WinSxS through DISM** (administrator): *Analyze* shows the real component-store size and whether cleanup is recommended; *Clean* runs `StartComponentCleanup`, keeping installed updates uninstallable.

## 0.4.0 — 2026-11-11

- **Programs**: every installed program with size, which is measured when Windows doesn't record it, plus install date and drive. Repeated versions are grouped (Windows SDK, Visual Studio Build Tools, Java, Python, SSMS…), and the page says which groups are normal and must stay (Visual C++ redistributables, .NET runtimes). Uninstall opens the program's own uninstaller, re-checked against the registry first.
- **Games**: Steam (all libraries), Epic, GOG, Ubisoft and Xbox games with size, drive and **last played** for Steam. Shows how much space games untouched for 90+ days take. Uninstall goes through the game's launcher.
- **Dev tools & AI**:
  - Docker reclaimable space with a prune button.
  - WSL/Docker virtual disks, with one click to enable WSL sparse mode.
  - Leftovers: old LM Studio `llama.cpp` engines (keeps the newest per variant and the selected one), obsolete VS Code extension folders, old JetBrains versions, Cargo/pnpm/Yarn/Gradle/Maven caches, Android virtual phones.
  - Every local AI model on its own: LM Studio, Hugging Face, and Ollama via `ollama rm`.

## 0.3.0 — 2026-11-11

- **Automatic upkeep** page, run by Windows Task Scheduler. Nothing stays resident and no administrator rights are needed:
  - *Low-space alert*: a daily check (plus 5 minutes after sign-in) shows a Windows notification when the system drive drops below the chosen free percentage, at most once a day.
  - *Weekly cleanup* of the "Safe to delete" Cleanup group, with a notification saying how much was freed.
  - *Downloads rules*: unfinished downloads and installers older than N days, plus exact copies, go to the Recycle Bin. Loose files can optionally be sorted by type.
  - Log of everything that ran automatically, a "test notification" button, and buttons to run the check or the cleanup now.
- New command-line modes: `--check` and `--clean-safe`, which do their job and exit.
- The sidebar is grouped into Free up space / Understand the drive / Organize / Keep it clean.

## 0.2.0 — 2026-11-11

- **History**: every disk scan and folder analysis keeps a compact snapshot. A new page compares two dates and lists what grew or shrank, down to the most specific folder. It also charts used space over time and shows which caches refill fastest.
- **Home** warns when the system drive's used space changed by 1 GB or more in the last week.
- **Code projects**: new page that finds regenerable folders (node_modules, venvs, Rust target, .NET bin/obj, JS/Gradle build caches). It shows each project's last activity, including git, pre-selects only inactive projects and shows the command that recreates each folder.
- Permanent deletes now handle paths longer than 260 characters (deep `node_modules`).
- Paths in the UI are shortened to `~\…` instead of showing your user folder.
- The .exe has its own icon, drawn at build time from the logo geometry (no image library).

## 0.1.0 — 2026-11-11

First release.

- Cleanup catalogue for the system drive with five risk groups (safe, your call, managed elsewhere, Windows settings, never touch), each item explained in Spanish and English.
- Disk explorer with parallel scan, drill-down, largest files, space by file type and unreadable/system space.
- Downloads: exact copies, unfinished downloads, old installers, extracted zips; sort by type with undo.
- My folders: analysis of Documents/Pictures/Videos/any folder, leftover detection (node_modules, venvs, Rust target, zipped backups, Office lock files, big logs), photos/videos by EXIF date with undo.
- Exact duplicate finder (size → edge hash → full BLAKE2), hard links ignored, at least one copy always kept.
- Native window (pywebview) or `--browser` mode on localhost with a per-run token.
- Standalone `SpaceSweep.exe` (~11 MB) built in an isolated environment; installable with pip so `python -m spacesweep` works from any folder.
