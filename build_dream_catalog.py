from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
import re
from typing import Any
import requests

OUTPUT_DIR = "بيانات"
DEFAULT_MAX_PART_MB = 85
REQUEST_TIMEOUT = 20
MAX_ITEMS_PER_REPO_INDEX = 2500

# كل مدخل يتكون من:
# (الرقم 1..150, التصنيف, الاسم, قائمة الروابط أو العناوين المرجعية المتاحة)
ENTRIES_150: list[tuple[int, str, str, list[str]]] = [
    # 1. الفهارس العامة الكبرى وأرشيفات FOSS (1 - 18)
    (1, "الفهارس العامة الكبرى وأرشيفات FOSS", "F-Droid Main", ["https://f-droid.org/repo/index-v1.json"]),
    (2, "الفهارس العامة الكبرى وأرشيفات FOSS", "F-Droid Archive", ["https://f-droid.org/archive/index-v1.json"]),
    (3, "الفهارس العامة الكبرى وأرشيفات FOSS", "IzzyOnDroid", ["https://apt.izzysoft.de/fdroid/repo/index-v1.json"]),
    (4, "الفهارس العامة الكبرى وأرشيفات FOSS", "Zapstore", ["https://zapstore.dev"]),
    (5, "الفهارس العامة الكبرى وأرشيفات FOSS", "Accrescent", ["https://accrescent.app"]),
    (6, "الفهارس العامة الكبرى وأرشيفات FOSS", "FDroid-List-Repository (droidify_repos.json - 414 مستودعاً)", ["https://raw.githubusercontent.com/ekspla/FDroid-List-Repository/master/droidify_repos.json"]),
    (7, "الفهارس العامة الكبرى وأرشيفات FOSS", "FDroid-List-Repository (links.md - 100 مستودع)", ["https://raw.githubusercontent.com/ekspla/FDroid-List-Repository/master/links.md"]),
    (8, "الفهارس العامة الكبرى وأرشيفات FOSS", "Neo Store Built-in Repos (~100 مستودع)", ["https://github.com/NeoApplications/Neo-Store"]),
    (9, "الفهارس العامة الكبرى وأرشيفات FOSS", "Netsyms Technologies", ["https://repo.netsyms.com/fdroid/repo/index-v1.json"]),
    (10, "الفهارس العامة الكبرى وأرشيفات FOSS", "NanoDroid", ["https://gitlab.com/Nanolx/NanoDroid"]),
    (11, "الفهارس العامة الكبرى وأرشيفات FOSS", "mobilsicher Ethical Apps", ["https://www.mobilsicher.de"]),
    (12, "الفهارس العامة الكبرى وأرشيفات FOSS", "Patched Apps", []),
    (13, "الفهارس العامة الكبرى وأرشيفات FOSS", "Wind Offline", []),
    (14, "الفهارس العامة الكبرى وأرشيفات FOSS", "Zimbelstern", []),
    (15, "الفهارس العامة الكبرى وأرشيفات FOSS", "SpiritCroc.de", []),
    (16, "الفهارس العامة الكبرى وأرشيفات FOSS", "BeoCode Repo", []),
    (17, "الفهارس العامة الكبرى وأرشيفات FOSS", "PeterCxy F-Droid", []),
    (18, "الفهارس العامة الكبرى وأرشيفات FOSS", "Ember's Repo", []),

    # 2. فهارس أدوات التقنية ولينكس والمطورين (19 - 29)
    (19, "فهارس أدوات التقنية ولينكس والمطورين", "Termux Main (packages.termux.dev)", ["https://packages.termux.dev/apt/termux-main/dists/stable/main/binary-aarch64/Packages"]),
    (20, "فهارس أدوات التقنية ولينكس والمطورين", "Termux Root", ["https://packages.termux.dev/apt/termux-root/dists/root/stable/binary-aarch64/Packages"]),
    (21, "فهارس أدوات التقنية ولينكس والمطورين", "Termux Extra (holehan)", []),
    (22, "فهارس أدوات التقنية ولينكس والمطورين", "Kali NetHunter App Store", ["https://store.nethunter.com"]),
    (23, "فهارس أدوات التقنية ولينكس والمطورين", "KDE Android Stable", ["https://cdn.kde.org/android/fdroid/repo/index-v1.json"]),
    (24, "فهارس أدوات التقنية ولينكس والمطورين", "KDE Android Nightly", ["https://cdn.kde.org/android/fdroid-nightly/repo/index-v1.json"]),
    (25, "فهارس أدوات التقنية ولينكس والمطورين", "Shizuku F-Droid Repo", ["https://github.com/RikkaApps/Shizuku"]),
    (26, "فهارس أدوات التقنية ولينكس والمطورين", "best_shizuku_apps_for_android_no_root", []),
    (27, "فهارس أدوات التقنية ولينكس والمطورين", "Awesome Mobile Dev (Termux)", []),
    (28, "فهارس أدوات التقنية ولينكس والمطورين", "fdroid-store", []),
    (29, "فهارس أدوات التقنية ولينكس والمطورين", "GitJournal", ["https://github.com/GitJournal/GitJournal"]),

    # 3. فهارس الألعاب والمحاكيات وألعاب الكمبيوتر على الهاتف (30 - 35)
    (30, "فهارس الألعاب والمحاكيات وألعاب الكمبيوتر على الهاتف", "LibRetro / RetroArch F-Droid Repo", ["https://buildbot.libretro.com/repo/fdroid/repo/index-v1.json"]),
    (31, "فهارس الألعاب والمحاكيات وألعاب الكمبيوتر على الهاتف", "Obtainium Emulation Pack (RJNY)", []),
    (32, "فهارس الألعاب والمحاكيات وألعاب الكمبيوتر على الهاتف", "Obtainium Recomp/Decomp Pack", []),
    (33, "فهارس الألعاب والمحاكيات وألعاب الكمبيوتر على الهاتف", "ObtainX Mega Pack", []),
    (34, "فهارس الألعاب والمحاكيات وألعاب الكمبيوتر على الهاتف", "PikaSim Repo", []),
    (35, "فهارس الألعاب والمحاكيات وألعاب الكمبيوتر على الهاتف", "itch.io Android Indie Games", ["https://itch.io/games/platform-android"]),

    # 4. فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط (36 - 53)
    (36, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Obtainium Crowdsourced Apps", ["https://github.com/ImranR98/Obtainium"]),
    (37, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Awesome Android Apps (fiedri)", []),
    (38, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "awesome-android-apks", []),
    (39, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Molly", ["https://github.com/mollyim/mollyim-android"]),
    (40, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Molly FOSS", ["https://molly.im/fdroid/repo/index-v1.json"]),
    (41, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Session", ["https://github.com/oxen-io/session-android"]),
    (42, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Briar Project", ["https://briarproject.org/fdroid/repo/index-v1.json"]),
    (43, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Threema Libre", ["https://threema.ch/en/threema-libre"]),
    (44, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "TwinHelix Signal FOSS", []),
    (45, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Fedilab Apps", ["https://app.fedilab.app"]),
    (46, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "insporation* Repo", []),
    (47, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Pixelfed F-Droid Repo", ["https://github.com/pixelfed/pixelfed"]),
    (48, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Cromite", ["https://github.com/uazo/cromite"]),
    (49, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Bromite", ["https://github.com/bromite/bromite"]),
    (50, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Firefox Unofficial (rfc2822)", []),
    (51, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "NewPipe", ["https://github.com/TeamNewPipe/NewPipe"]),
    (52, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "OpenTubeX", []),
    (53, "فهارس التطبيقات الاستهلاكية والتواصل الاجتماعي والوسائط", "Collabora Office", ["https://github.com/CollaboraOnline/online"]),

    # 5. فهارس الكتب والقراءة والمانجا والأنمي والمعرفة أوفلاين (54 - 59)
    (54, "فهارس الكتب والقراءة والمانجا والأنمي والمعرفة أوفلاين", "Kiwix Android (موسوعات وكتب أوفلاين)", ["https://github.com/kiwix/kiwix-android"]),
    (55, "فهارس الكتب والقراءة والمانجا والأنمي والمعرفة أوفلاين", "Keiyoushi Extensions Repo (امتدادات Mihon/Tachiyomi للمانجا)", ["https://keiyoushi.github.io"]),
    (56, "فهارس الكتب والقراءة والمانجا والأنمي والمعرفة أوفلاين", "Cursed Manga Repo (امتدادات Komikku/Mihon)", []),
    (57, "فهارس الكتب والقراءة والمانجا والأنمي والمعرفة أوفلاين", "VideLibri", []),
    (58, "فهارس الكتب والقراءة والمانجا والأنمي والمعرفة أوفلاين", "OpenNoteScanner", ["https://github.com/ctodobom/OpenNoteScanner"]),
    (59, "فهارس الكتب والقراءة والمانجا والأنمي والمعرفة أوفلاين", "MuJing", []),

    # 6. فهارس التخصيص واللانشرات والروت والتلفاز (60 - 67)
    (60, "فهارس التخصيص واللانشرات والروت والتلفاز", "Kvaesitso Repo", ["https://kvaesitso.mm20.de/repo/index-v1.json"]),
    (61, "فهارس التخصيص واللانشرات والروت والتلفاز", "Magisk-Modules-Alt-Repo (modules.json)", ["https://raw.githubusercontent.com/Magisk-Modules-Alt-Repo/submission/master/modules.json"]),
    (62, "فهارس التخصيص واللانشرات والروت والتلفاز", "KernelSU Modules Repository", ["https://github.com/KernelSU-Modules-Repo"]),
    (63, "فهارس التخصيص واللانشرات والروت والتلفاز", "rvb (ReVanced / Magisk / KernelSU)", []),
    (64, "فهارس التخصيص واللانشرات والروت والتلفاز", "Jellyfin Android TV", ["https://github.com/jellyfin/jellyfin-androidtv"]),
    (65, "فهارس التخصيص واللانشرات والروت والتلفاز", "NextPlayer", ["https://github.com/aniyomi/nextplayer"]),
    (66, "فهارس التخصيص واللانشرات والروت والتلفاز", "Dicio Assistant", ["https://github.com/Stypox/dicio-android"]),
    (67, "فهارس التخصيص واللانشرات والروت والتلفاز", "KnoxPatch (LSPosed)", ["https://github.com/salvogiangri/KnoxPatch"]),

    # 7. فهارس الخصوصية والأمان وحجب الإعلانات والشبكات (68 - 77)
    (68, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "Guardian Project", ["https://guardianproject.info/fdroid/repo/index-v1.json"]),
    (69, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "Guardian Project Archive", ["https://guardianproject.info/fdroid/archive/index-v1.json"]),
    (70, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "DivestOS Official", ["https://divestos.org/fdroid/official/index-v1.json"]),
    (71, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "DivestOS Unofficial", ["https://divestos.org/fdroid/unofficial/index-v1.json"]),
    (72, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "CalyxOS Repo", ["https://calyxos.org"]),
    (73, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "microG F-Droid Repo", ["https://microg.org/fdroid/repo/index-v1.json"]),
    (74, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "Bitwarden", ["https://github.com/bitwarden/android"]),
    (75, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "Cryptomator", ["https://github.com/cryptomator/android"]),
    (76, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "AdAway (org.adaway)", ["https://github.com/AdAway/AdAway"]),
    (77, "فهارس الخصوصية والأمان وحجب الإعلانات والشبكات", "Umbrella (secfirst)", ["https://github.com/secfirst/umbrella-android"]),

    # 8. فهارس ومستودعات مركّزة ومتخصصة (78 - 100)
    (78, "فهارس ومستودعات مركّزة ومتخصصة", "IronFox F-Droid Repo (بديل متصفح Firefox/Mull مقوى للخصوصية)", ["https://gitlab.com/ironfox-oss/IronFox"]),
    (79, "فهارس ومستودعات مركّزة ومتخصصة", "FFUpdater (محدّث المتصفحات الخاصة: Fennec وIronFox وTor)", ["https://notabug.org/TobiWan/ffupdater"]),
    (80, "فهارس ومستودعات مركّزة ومتخصصة", "SimpleX Chat F-Droid Repo (مراسلة خاصة بدون معرف مستخدم)", ["https://github.com/simplex-chat/simplex-chat"]),
    (81, "فهارس ومستودعات مركّزة ومتخصصة", "Breezy Weather F-Droid Repo (تطبيق طقس مفتوح المصدر)", ["https://github.com/breezy-weather/breezy-weather"]),
    (82, "فهارس ومستودعات مركّزة ومتخصصة", "Riot / Element Stable Repo (مراسلة Matrix اللامركزية)", ["https://github.com/element-hq/element-android"]),
    (83, "فهارس ومستودعات مركّزة ومتخصصة", "Organic Maps (خرائط أوفلاين بديلة لخرائط جوجل)", ["https://github.com/organicmaps/organicmaps"]),
    (84, "فهارس ومستودعات مركّزة ومتخصصة", "Freeyourgadget / Gadgetbridge (إدارة الساعات الذكية بدون تتبع سحابي)", ["https://codeberg.org/Freeyourgadget/Gadgetbridge"]),
    (85, "فهارس ومستودعات مركّزة ومتخصصة", "Fennec F-Droid (relan/fennecbuild) (متصفح Firefox منزوع خدمات جوجل)", ["https://f-droid.org/packages/org.mozilla.fennec_fdroid/"]),
    (86, "فهارس ومستودعات مركّزة ومتخصصة", "Phoenix (celenity) (إعدادات تقوية خصوصية المتصفحات)", []),
    (87, "فهارس ومستودعات مركّزة ومتخصصة", "Proton Android (ProtonVPN / ProtonMail) (بريد وVPN مشفر)", ["https://github.com/ProtonVPN/android-app"]),
    (88, "فهارس ومستودعات مركّزة ومتخصصة", "DuckDuckGo Android (متصفح وحاجب متتبعات)", ["https://github.com/duckduckgo/Android"]),
    (89, "فهارس ومستودعات مركّزة ومتخصصة", "OpenNoteScanner (ماسح مستندات وPDF)", ["https://github.com/ctodobom/OpenNoteScanner"]),
    (90, "فهارس ومستودعات مركّزة ومتخصصة", "Tomato Pomodoro (مؤقت تركيز وإنتاجية)", []),
    (91, "فهارس ومستودعات مركّزة ومتخصصة", "Trime (Rime Input Method) (لوحة مفاتيح مفتوحة المصدر)", ["https://github.com/osfans/trime"]),
    (92, "فهارس ومستودعات مركّزة ومتخصصة", "Vtools (ضبط أداء النظام والمعالج)", []),
    (93, "فهارس ومستودعات مركّزة ومتخصصة", "F-Droid Mirror Monitor (قائمة المرايا الرسمية العالمية لـ F-Droid)", ["https://f-droid.org/en/docs/Mirror_Monitor/"]),
    (94, "فهارس ومستودعات مركّزة ومتخصصة", "F-Droid Known Repositories (الدليل الرسمي لمستودعات مجتمع F-Droid)", ["https://f-droid.org/en/docs/Known_Repositories/"]),
    (95, "فهارس ومستودعات مركّزة ومتخصصة", "emtee40 F-Droid List (قائمة منتقاة لبدائل Signal والخصوصية)", []),
    (96, "فهارس ومستودعات مركّزة ومتخصصة", "Patched Apps (thecapslock) (تطبيقات مفتوحة معدلة)", []),
    (97, "فهارس ومستودعات مركّزة ومتخصصة", "Obtainium (ImranR98) (متتبع الإصدارات المباشرة من المطورين)", ["https://github.com/ImranR98/Obtainium"]),
    (98, "فهارس ومستودعات مركّزة ومتخصصة", "ObtainX (bikram-agarwal) (عميل كتالوج تطبيقات متعدد المصادر)", []),
    (99, "فهارس ومستودعات مركّزة ومتخصصة", "Aegis Authenticator (إدارة رموز التحقق الثنائي 2FA محلياً)", ["https://github.com/beemdevelopment/Aegis"]),
    (100, "فهارس ومستودعات مركّزة ومتخصصة", "Syncthing-Fork (مزامنة الملفات بين الأجهزة دون خوادم وسيطة)", ["https://github.com/Catfriend1/syncthing-android"]),

    # 9. فهارس ومستودعات أفراد ومطورين مركّزة وعالية القيمة (101 - 150)
    (101, "مستودعات أفراد ومطورين مركّزة", "Mullvad VPN / Browser Release Repo", ["https://github.com/mullvad/mullvadvpn-app"]),
    (102, "مستودعات أفراد ومطورين مركّزة", "Tor Project Android Repo", ["https://www.torproject.org/download/tor-browser/"]),
    (103, "مستودعات أفراد ومطورين مركّزة", "Thunderbird / K-9 Mail Repo", ["https://github.com/thunderbird/thunderbird-android"]),
    (104, "مستودعات أفراد ومطورين مركّزة", "Delta Chat Repo", ["https://github.com/deltachat/deltachat-android"]),
    (105, "مستودعات أفراد ومطورين مركّزة", "Berty Messenger Repo", ["https://github.com/berty/berty"]),
    (106, "مستودعات أفراد ومطورين مركّزة", "PipePipe Repo", ["https://github.com/InfinityLoop1308/PipePipe"]),
    (107, "مستودعات أفراد ومطورين مركّزة", "Grayjay Repo", ["https://grayjay.app"]),
    (108, "مستودعات أفراد ومطورين مركّزة", "Seal Repo", ["https://github.com/JunkFood02/Seal"]),
    (109, "مستودعات أفراد ومطورين مركّزة", "YTdlnis Repo", ["https://github.com/deniscerri/ytdlnis"]),
    (110, "مستودعات أفراد ومطورين مركّزة", "Metrolist / SimpMusic Repo", ["https://github.com/mostafaalagamy/Metrolist"]),
    (111, "مستودعات أفراد ومطورين مركّزة", "RiMusic Repo", ["https://github.com/fast4x/RiMusic"]),
    (112, "مستودعات أفراد ومطورين مركّزة", "Auxio Repo", ["https://github.com/OxygenCobalt/Auxio"]),
    (113, "مستودعات أفراد ومطورين مركّزة", "VLC Android Repo", ["https://code.videolan.org/videolan/vlc-android"]),
    (114, "مستودعات أفراد ومطورين مركّزة", "Material Files Repo", ["https://github.com/zhanghai/MaterialFiles"]),
    (115, "مستودعات أفراد ومطورين مركّزة", "Amaze File Manager Repo", ["https://github.com/TeamAmaze/AmazeFileManager"]),
    (116, "مستودعات أفراد ومطورين مركّزة", "Aniyomi / Mihon Core Repo", ["https://github.com/mihonapp/mihon"]),
    (117, "مستودعات أفراد ومطورين مركّزة", "Komikku Repo", ["https://github.com/komikku-app/komikku"]),
    (118, "مستودعات أفراد ومطورين مركّزة", "Librera Reader Repo", ["https://github.com/foobnix/LibreraReader"]),
    (119, "مستودعات أفراد ومطورين مركّزة", "KOReader Repo", ["https://github.com/koreader/koreader"]),
    (120, "مستودعات أفراد ومطورين مركّزة", "Joplin Android Repo", ["https://github.com/laurent22/joplin"]),
    (121, "مستودعات أفراد ومطورين مركّزة", "Logseq / Markor Repo", ["https://github.com/gsantner/markor"]),
    (122, "مستودعات أفراد ومطورين مركّزة", "Fossify Gallery Repo", ["https://github.com/FossifyOrg/Gallery"]),
    (123, "مستودعات أفراد ومطورين مركّزة", "Fossify Contacts / Phone / Messages Suite", ["https://github.com/FossifyOrg"]),
    (124, "مستودعات أفراد ومطورين مركّزة", "FlorisBoard Repo", ["https://github.com/florisboard/florisboard"]),
    (125, "مستودعات أفراد ومطورين مركّزة", "HeliBoard Repo", ["https://github.com/HeliBoard/HeliBoard"]),
    (126, "مستودعات أفراد ومطورين مركّزة", "AnySoftKeyboard Repo", ["https://github.com/AnySoftKeyboard/AnySoftKeyboard"]),
    (127, "مستودعات أفراد ومطورين مركّزة", "RethinkDNS / Firewall Repo", ["https://github.com/celzero/rethink-app"]),
    (128, "مستودعات أفراد ومطورين مركّزة", "TrackerControl Repo", ["https://github.com/TrackerControl/tracker-control-android"]),
    (129, "مستودعات أفراد ومطورين مركّزة", "NetGuard Repo", ["https://github.com/M66B/NetGuard"]),
    (130, "مستودعات أفراد ومطورين مركّزة", "WireGuard Android Repo", ["https://git.zx2c4.com/wireguard-android"]),
    (131, "مستودعات أفراد ومطورين مركّزة", "Tailscale Android Repo", ["https://github.com/tailscale/tailscale-android"]),
    (132, "مستودعات أفراد ومطورين مركّزة", "Orbot Repo", ["https://github.com/guardianproject/orbot"]),
    (133, "مستودعات أفراد ومطورين مركّزة", "Invidious / Piped Client Repo", ["https://github.com/TeamPiped/Piped"]),
    (134, "مستودعات أفراد ومطورين مركّزة", "Feeder Repo", ["https://codeberg.org/spacekookie/feeder"]),
    (135, "مستودعات أفراد ومطورين مركّزة", "Read You Repo", ["https://github.com/Ashinch/Read-You"]),
    (136, "مستودعات أفراد ومطورين مركّزة", "Immich Android Repo", ["https://github.com/immich-app/immich"]),
    (137, "مستودعات أفراد ومطورين مركّزة", "Nextcloud Android Repo", ["https://github.com/nextcloud/android"]),
    (138, "مستودعات أفراد ومطورين مركّزة", "DAVx⁵ Repo", ["https://github.com/bitfireAT/davx5-ose"]),
    (139, "مستودعات أفراد ومطورين مركّزة", "Simple Mobile Tools / Fossify Notes & Calendar", ["https://github.com/FossifyOrg/Notes"]),
    (140, "مستودعات أفراد ومطورين مركّزة", "Lawnchair Launcher Repo", ["https://github.com/LawnchairLauncher/lawnchair"]),
    (141, "مستودعات أفراد ومطورين مركّزة", "Niagara / KISS Launcher Alternative Repo", ["https://github.com/Neamar/KISS"]),
    (142, "مستودعات أفراد ومطورين مركّزة", "Obtanium Custom Recipes Repo", []),
    (143, "مستودعات أفراد ومطورين مركّزة", "AppVerifier Repo", ["https://github.com/thestinger/appverifier"]),
    (144, "مستودعات أفراد ومطورين مركّزة", "Shelter / Insular Repo", ["https://gitlab.com/secure-system/Insular"]),
    (145, "مستودعات أفراد ومطورين مركّزة", "Hail Repo", ["https://github.com/aistra0528/Hail"]),
    (146, "مستودعات أفراد ومطورين مركّزة", "Shizuku / Sui Companion Tools Repo", ["https://github.com/RikkaApps/Sui"]),
    (147, "مستودعات أفراد ومطورين مركّزة", "Scrcpy / Termux:GUI Companion Repo", ["https://github.com/Genymobile/scrcpy"]),
    (148, "مستودعات أفراد ومطورين مركّزة", "OsmAnd~ Repo", ["https://github.com/osmandapp/Osmand"]),
    (149, "مستودعات أفراد ومطورين مركّزة", "StreetComplete Repo", ["https://github.com/streetcomplete/StreetComplete"]),
    (150, "مستودعات أفراد ومطورين مركّزة", "LocalSend Repo", ["https://github.com/localsend/localsend"]),
]


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def is_linux_item(name: str, category: str) -> bool:
    combined = f"{name} {category}".lower()
    keywords = ("termux", "linux", "لينكس", "nethunter", "packages.termux.dev")
    return any(k in combined for k in keywords)


def parse_fdroid_index_json(payload: dict[str, Any], entry_idx: int, category: str, entry_name: str, url: str) -> list[dict[str, Any]]:
    extracted: list[dict[str, Any]] = []
    apps = payload.get("apps")
    if isinstance(apps, list):
        for app in apps[:MAX_ITEMS_PER_REPO_INDEX]:
            if not isinstance(app, dict):
                continue
            pkg = str(app.get("packageName") or "").strip()
            title = str(app.get("name") or pkg or entry_name).strip()
            key = normalize_text(pkg or title)
            if not key:
                continue
            extracted.append({
                "key": key,
                "name": title,
                "packageName": pkg,
                "category": category,
                "entry_index": entry_idx,
                "entry_name": entry_name,
                "source_url": url,
                "kind": "linux_tool" if is_linux_item(title, category) else "app",
            })
    return extracted


def parse_json_list_or_dict(payload: Any, entry_idx: int, category: str, entry_name: str, url: str) -> list[dict[str, Any]]:
    extracted: list[dict[str, Any]] = []
    candidates: list[Any] = []
    if isinstance(payload, list):
        candidates = payload[:MAX_ITEMS_PER_REPO_INDEX]
    elif isinstance(payload, dict):
        for val in payload.values():
            if isinstance(val, dict):
                candidates.append(val)
            elif isinstance(val, list):
                candidates.extend(val[:500])

    for item in candidates[:MAX_ITEMS_PER_REPO_INDEX]:
        if isinstance(item, dict):
            title = str(item.get("name") or item.get("title") or item.get("packageName") or item.get("id") or "").strip()
            pkg = str(item.get("packageName") or item.get("pkg") or "").strip()
            if not title:
                continue
            extracted.append({
                "key": normalize_text(pkg or f"{title}|{entry_idx}"),
                "name": title,
                "packageName": pkg,
                "category": category,
                "entry_index": entry_idx,
                "entry_name": entry_name,
                "source_url": url,
                "kind": "linux_tool" if is_linux_item(title, category) else "app",
            })
    return extracted


def parse_termux_packages(text: str, entry_idx: int, category: str, entry_name: str, url: str) -> list[dict[str, Any]]:
    extracted: list[dict[str, Any]] = []
    blocks = text.split("\n\n")
    for block in blocks[:MAX_ITEMS_PER_REPO_INDEX]:
        pkg_match = re.search(r"^Package:\s*(.+)$", block, flags=re.MULTILINE)
        if not pkg_match:
            continue
        pkg_name = pkg_match.group(1).strip()
        if not pkg_name:
            continue
        extracted.append({
            "key": normalize_text(f"termux:{pkg_name}"),
            "name": pkg_name,
            "packageName": pkg_name,
            "category": category,
            "entry_index": entry_idx,
            "entry_name": entry_name,
            "source_url": url,
            "kind": "linux_tool",
        })
    return extracted


def parse_markdown_links(text: str, entry_idx: int, category: str, entry_name: str, url: str) -> list[dict[str, Any]]:
    extracted: list[dict[str, Any]] = []
    urls = re.findall(r"https?://[^\s\)\]>\"']+", text)
    seen_u: set[str] = set()
    for u in urls[:400]:
        clean_u = u.rstrip(".,;")
        if clean_u in seen_u:
            continue
        seen_u.add(clean_u)
        extracted.append({
            "key": normalize_text(clean_u),
            "name": clean_u,
            "packageName": "",
            "category": category,
            "entry_index": entry_idx,
            "entry_name": entry_name,
            "source_url": url,
            "kind": "linux_tool" if is_linux_item(clean_u, category) else "repo_link",
        })
    return extracted


def fetch_entry(entry_idx: int, category: str, entry_name: str, urls: list[str]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    items: list[dict[str, Any]] = []
    fetched_count = 0
    errors: list[str] = []

    headers = {"User-Agent": "DreamCatalogBot/1.0 (+https://github.com)"}

    for url in urls:
        try:
            resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers=headers)
            resp.raise_for_status()
            content_type = (resp.headers.get("Content-Type") or "").lower()

            if url.endswith(".json") or "application/json" in content_type:
                data = resp.json()
                if isinstance(data, dict) and "apps" in data:
                    parsed = parse_fdroid_index_json(data, entry_idx, category, entry_name, url)
                else:
                    parsed = parse_json_list_or_dict(data, entry_idx, category, entry_name, url)
                items.extend(parsed)
                fetched_count += len(parsed)
            elif url.endswith("/Packages") or "\nPackage:" in resp.text[:4000]:
                parsed = parse_termux_packages(resp.text, entry_idx, category, entry_name, url)
                items.extend(parsed)
                fetched_count += len(parsed)
            elif url.endswith(".md") or "markdown" in content_type:
                parsed = parse_markdown_links(resp.text, entry_idx, category, entry_name, url)
                items.extend(parsed)
                fetched_count += len(parsed)
            else:
                # صفحة مرجعية أو مستودع عام تم التحقق من استجابته
                items.append({
                    "key": normalize_text(f"ref:{entry_idx}:{url}"),
                    "name": f"{entry_name} ({url})",
                    "packageName": "",
                    "category": category,
                    "entry_index": entry_idx,
                    "entry_name": entry_name,
                    "source_url": url,
                    "kind": "linux_tool" if is_linux_item(entry_name, category) else "reference_source",
                })
                fetched_count += 1
        except Exception as exc:
            errors.append(f"{url} -> {type(exc).__name__}")

    # ضمان تسجيل المدخل نفسه دائماً ضمن السجل حتى لو لم يكن له رابط مباشر متاح
    items.append({
        "key": normalize_text(f"entry:{entry_idx}:{entry_name}"),
        "name": entry_name,
        "packageName": "",
        "category": category,
        "entry_index": entry_idx,
        "entry_name": entry_name,
        "source_url": urls[0] if urls else "",
        "kind": "linux_tool" if is_linux_item(entry_name, category) else "catalog_entry",
    })

    if fetched_count > 0 and not errors:
        status_text = f"تم الجلب والتحليل بنجاح ({fetched_count} عنصراً من المصدر)"
    elif fetched_count > 0 and errors:
        status_text = f"تم الجلب الجزئي ({fetched_count} عنصراً) مع ملاحظات: {', '.join(errors)}"
    elif errors:
        status_text = f"تعذر الاتصال المباشر ({', '.join(errors)}) — أُدرج المدخل ضمن الفهرس الأساسي"
    else:
        status_text = "مدخل مسجل ضمن القائمة المرجعية بانتظار ربط فهرس مباشر إضافي"

    return items, {
        "index": entry_idx,
        "category": category,
        "name": entry_name,
        "urls": urls,
        "status": status_text,
    }


def build_index_parts(records: list[dict[str, Any]], out_dir: str, max_part_mb: int) -> list[dict[str, Any]]:
    max_bytes = max_part_mb * 1024 * 1024
    for fname in os.listdir(out_dir):
        if fname.startswith("index-part-") and fname.endswith(".json"):
            os.remove(os.path.join(out_dir, fname))

    parts_meta: list[dict[str, Any]] = []
    part_num = 1
    current_items: list[dict[str, Any]] = []
    current_size = len(b"[]")

    for rec in records:
        encoded = json.dumps(rec, ensure_ascii=False).encode("utf-8")
        sep = 1 if current_items else 0
        if current_items and (current_size + sep + len(encoded) > max_bytes):
            part_file = f"index-part-{part_num}.json"
            full_path = os.path.join(out_dir, part_file)
            with open(full_path, "w", encoding="utf-8") as fh:
                json.dump(current_items, fh, ensure_ascii=False, indent=2)
            sz = os.path.getsize(full_path)
            parts_meta.append({
                "file": part_file,
                "count": len(current_items),
                "bytes": sz,
                "megabytes": round(sz / (1024 * 1024), 4),
            })
            part_num += 1
            current_items = [rec]
            current_size = len(b"[]") + len(encoded)
        else:
            current_items.append(rec)
            current_size += sep + len(encoded)

    if current_items or not parts_meta:
        part_file = f"index-part-{part_num}.json"
        full_path = os.path.join(out_dir, part_file)
        with open(full_path, "w", encoding="utf-8") as fh:
            json.dump(current_items, fh, ensure_ascii=False, indent=2)
        sz = os.path.getsize(full_path)
        parts_meta.append({
            "file": part_file,
            "count": len(current_items),
            "bytes": sz,
            "megabytes": round(sz / (1024 * 1024), 4),
        })

    return parts_meta


def write_loader_js(out_dir: str, parts_meta: list[dict[str, Any]], max_part_mb: int) -> None:
    content = f"""// أداة تحميل وتجميع أجزاء الفهرس لمستودع الحلم
// الحد الأقصى المسموح لكل جزء هو {max_part_mb} ميجابايت

const fs = require("fs");
const path = require("path");

const MAX_PART_MB = {max_part_mb};
const INDEX_PARTS = {json.dumps(parts_meta, ensure_ascii=False, indent=2)};

function getPartsManifest() {{
  return INDEX_PARTS.map((part, idx) => ({{
    partNumber: idx + 1,
    file: part.file,
    itemCount: part.count,
    sizeMB: part.megabytes,
    withinLimit: part.megabytes <= MAX_PART_MB,
  }}));
}}

function loadAllIndexParts(baseDir = __dirname) {{
  const combined = [];
  for (const part of INDEX_PARTS) {{
    const targetPath = path.join(baseDir, part.file);
    if (!fs.existsSync(targetPath)) {{
      throw new Error(`الملف المفقود: ${{part.file}}`);
    }}
    const actualMB = fs.statSync(targetPath).size / (1024 * 1024);
    if (actualMB > MAX_PART_MB) {{
      throw new Error(`حجم الملف ${{part.file}} (${{actualMB.toFixed(2)}} MB) تجاوز الحد المقرر ${{MAX_PART_MB}} MB`);
    }}
    const parsed = JSON.parse(fs.readFileSync(targetPath, "utf8"));
    for (const item of parsed) {{
      combined.push(item);
    }}
  }}
  return combined;
}}

if (require.main === module) {{
  const manifest = getPartsManifest();
  const records = loadAllIndexParts(__dirname);
  console.log("قائمة أجزاء الفهرس:");
  console.table(manifest);
  console.log("إجمالي السجلات المجمعة من الأجزاء:", records.length);
}}

module.exports = {{
  MAX_PART_MB,
  INDEX_PARTS,
  getPartsManifest,
  loadAllIndexParts,
}};
"""
    with open(os.path.join(out_dir, "تحميل.js"), "w", encoding="utf-8") as fh:
        fh.write(content)


def write_arabic_markdown_report(
    out_dir: str,
    total_entries: int,
    raw_total: int,
    unique_records: list[dict[str, Any]],
    removed_duplicates: list[dict[str, Any]],
    category_counts: dict[str, int],
    linux_records: list[dict[str, Any]],
    parts_meta: list[dict[str, Any]],
    entry_statuses: list[dict[str, Any]],
    max_part_mb: int,
) -> None:
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines: list[str] = [
        "# التقرير التفصيلي الشامل لفهرسة مستودع الحلم",
        "",
        f"تاريخ التوليد: {timestamp}",
        "",
        "## أولاً: الإحصاءات العامة والإجماليات",
        "",
        f"- عدد المدخلات والفهارس المحددة في القائمة: {total_entries} مدخلاً.",
        f"- إجمالي العناصر والمداخل قبل حذف التكرار: {raw_total} عنصراً.",
        f"- عدد العناصر والتطبيقات المكررة التي تم حذفها: {len(removed_duplicates)} عنصراً مكرراً.",
        f"- إجمالي التطبيقات والعناصر الحالية الفريدة بعد الترتيب وحذف التكرار: {len(unique_records)} عنصراً وتطبيقاً.",
        f"- إجمالي أدوات وحزم لينكس المحتسبة بالكامل: {len(linux_records)} عنصراً وأداة.",
        f"- عدد ملفات الفهرس المجزأة وفق حد أقصى قدره {max_part_mb} ميجابايت للملف الواحد: {len(parts_meta)} ملفاً.",
        "",
        "## ثانياً: التصنيفات وعدد التطبيقات والعناصر في كل صنف",
        "",
    ]

    for idx, (cat, cnt) in enumerate(sorted(category_counts.items(), key=lambda x: x[0]), start=1):
        lines.append(f"{idx}. {cat}: {cnt} عنصراً وتطبيقاً.")

    lines.extend([
        "",
        "## ثالثاً: أدوات وحزم لينكس المحتسبة بالكامل",
        "",
    ])

    if linux_records:
        for idx, item in enumerate(linux_records, start=1):
            pkg_part = f" — الحزمة: {item['packageName']}" if item.get("packageName") else ""
            lines.append(f"{idx}. {item['name']}{pkg_part} — التصنيف: {item['category']} — المدخل المصدر: {item['entry_name']}")
    else:
        lines.append("لا توجد عناصر مصنفة كأدوات لينكس في هذه الجولة.")

    lines.extend([
        "",
        "## رابعاً: التطبيقات والعناصر المكررة المحذوفة",
        "",
    ])

    if removed_duplicates:
        for idx, dup in enumerate(removed_duplicates, start=1):
            lines.append(f"{idx}. {dup['name']} — التصنيف: {dup['category']} — المدخل المصدر: {dup['entry_name']}")
    else:
        lines.append("لم يتم العثور على عناصر مكررة محذوفة في هذه الجولة.")

    lines.extend([
        "",
        "## خامساً: التطبيقات والعناصر الحالية المعتمدة في الفهرس",
        "",
    ])

    for idx, rec in enumerate(unique_records, start=1):
        pkg_part = f" — الحزمة: {rec['packageName']}" if rec.get("packageName") else ""
        lines.append(f"{idx}. {rec['name']}{pkg_part} — التصنيف: {rec['category']} — المدخل المصدر: {rec['entry_name']}")

    lines.extend([
        "",
        "## سادساً: حالة فحص وجلب المدخلات المئة والخمسين",
        "",
    ])

    for st in entry_statuses:
        urls_display = " ، ".join(st["urls"]) if st["urls"] else "لا يوجد رابط مباشر مرفق حالياً"
        lines.append(f"- المدخل رقم {st['index']}: {st['name']} — التصنيف: {st['category']} — الروابط: {urls_display} — الحالة: {st['status']}.")

    lines.extend([
        "",
        "## سابعاً: أجزاء ملف الفهرس المجزأة",
        "",
    ])

    for p in parts_meta:
        lines.append(f"- الملف {p['file']}: {p['count']} عنصراً — الحجم: {p['megabytes']} ميجابايت.")

    with open(os.path.join(out_dir, "تقرير_الفهرسة.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main() -> None:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    raw_max_mb = int(os.environ.get("MAX_PART_MB", str(DEFAULT_MAX_PART_MB)))
    max_part_mb = max(1, min(raw_max_mb, DEFAULT_MAX_PART_MB))

    all_raw_items: list[dict[str, Any]] = []
    entry_statuses: list[dict[str, Any]] = []

    for idx, category, name, urls in ENTRIES_150:
        items, status_info = fetch_entry(idx, category, name, urls)
        all_raw_items.extend(items)
        entry_statuses.append(status_info)

    seen_keys: set[str] = set()
    unique_records: list[dict[str, Any]] = []
    removed_duplicates: list[dict[str, Any]] = []

    for item in all_raw_items:
        key = normalize_text(item.get("key") or item.get("name") or "")
        if not key:
            continue
        if key not in seen_keys:
            seen_keys.add(key)
            unique_records.append({
                "uid": hashlib.sha256(key.encode("utf-8")).hexdigest()[:14],
                "name": item["name"],
                "packageName": item.get("packageName", ""),
                "category": item["category"],
                "entry_index": item["entry_index"],
                "entry_name": item["entry_name"],
                "source_url": item.get("source_url", ""),
                "kind": item.get("kind", "app"),
            })
        else:
            removed_duplicates.append(item)

    unique_records.sort(key=lambda r: (normalize_text(r["category"]), normalize_text(r["name"])))

    category_counts: dict[str, int] = defaultdict(int)
    linux_records: list[dict[str, Any]] = []

    for rec in unique_records:
        category_counts[rec["category"]] += 1
        if rec.get("kind") == "linux_tool":
            linux_records.append(rec)

    parts_meta = build_index_parts(unique_records, OUTPUT_DIR, max_part_mb)

    master_data = {
        "repository": "الحلم",
        "total_entries": len(ENTRIES_150),
        "raw_entries_count": len(all_raw_items),
        "duplicates_removed_count": len(removed_duplicates),
        "unique_items_count": len(unique_records),
        "linux_items_count": len(linux_records),
        "max_part_mb": max_part_mb,
        "categories_summary": dict(sorted(category_counts.items(), key=lambda x: x[0])),
        "index_parts": parts_meta,
        "entries_status": entry_statuses,
        "items": unique_records,
    }

    with open(os.path.join(OUTPUT_DIR, "داتا.json"), "w", encoding="utf-8") as fh:
        json.dump(master_data, fh, ensure_ascii=False, indent=2)

    write_loader_js(OUTPUT_DIR, parts_meta, max_part_mb)
    write_arabic_markdown_report(
        out_dir=OUTPUT_DIR,
        total_entries=len(ENTRIES_150),
        raw_total=len(all_raw_items),
        unique_records=unique_records,
        removed_duplicates=removed_duplicates,
        category_counts=category_counts,
        linux_records=linux_records,
        parts_meta=parts_meta,
        entry_statuses=entry_statuses,
        max_part_mb=max_part_mb,
    )


if __name__ == "__main__":
    main()
