# NECTA BOX PRO V4.0

Offline-first learning app for Tanzanian secondary school students — available for **Windows**.
Students connect to the internet once, sync the shared library, and keep studying offline.

## Download (Windows)

1. Open the **Releases** page of this repository:
   https://github.com/codex-cassano/NECTA-BOX-PRO-V4/releases
2. Download `NECTA_BOX_PRO_V4_Windows_x64.zip` (Release `v4.0`).
3. Extract the whole ZIP to a folder (for example `C:\NECTA_BOX_PRO_V4`).
   Keep the `NECTA_BOX_PRO_V4` folder and its `_internal` folder together.
4. Install **VLC 64-bit** on the PC so video lessons can play:
   https://www.videolan.org/vlc/
5. Run `NECTA_BOX_PRO_V4\NECTA_BOX_PRO_V4.exe`.

The app works offline. When the PC has internet, it automatically checks the
shared content repository and downloads new materials and announcements; after
that everything stays available without internet.

## Features

- Subject library with custom covers (Biology, Chemistry, Physics, Mathematics,
  Book Keeping, Commerce, Geography, History, Civics, Kiswahili, English,
  Computer Science, Islamic Morals, Business and more).
- Materials: PDF notes, books, exams and video lessons, stored locally after download.
- Quizzes, announcements, in-app notifications for new content.
- Offline-first cloud sync from the public content repository
  `codex-cassano/NECTA-BOX-CONTENT` (admin publishes; every installed app
  downloads new items once internet is available).
- Admin panel: manage materials, announcements, students, quizzes, branding,
  activity logs and cloud publishing.
- Each device keeps its own local data (accounts, progress, quiz results and
  downloads) in `%LOCALAPPDATA%\NECTA_BOX_DATA`.

## Project structure

| File / folder | Purpose |
| --- | --- |
| `main.py` | Main application window, login, student pages |
| `admin_page.py` | Admin panel (materials, announcements, quizzes, cloud sync) |
| `database.py` | SQLite database layer (`%LOCALAPPDATA%\NECTA_BOX_DATA`) |
| `branding.py` | Branding / theme helpers |
| `cloud_sync.py` | Offline-first sync engine with GitHub content repository |
| `cloud_config.json` | Public cloud settings (owner, repo, branch) |
| `settings.json` | Default app settings (theme, font size) |
| `practice_covers/` | Logo, icons, banner and subject cover images |
| `build_exe.bat` | One-click Windows build with PyInstaller |
| `file.txt` | Full user guide (installation, admin, cloud sync, packaging) |

## Run from source

```bash
pip install ttkbootstrap pymupdf pillow python-vlc plyer pyinstaller
python main.py
```

## Build the Windows executable

Double-click `build_exe.bat` (or run it from Command Prompt).
Output: `dist\NECTA_BOX_PRO_V4\NECTA_BOX_PRO_V4.exe`.
Zip the `NECTA_BOX_PRO_V4` folder and attach it to a GitHub Release.

## Shared content repository

Published materials and announcements live in:

https://github.com/codex-cassano/NECTA-BOX-CONTENT

The admin publishes from the app: **Admin Panel -> Cloud Sync -> PUBLISH CONTENT**.
The GitHub token is stored only on the admin computer and is never committed here.
