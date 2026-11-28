"""Downloads the two fonts the bot needs next to the code (run at build time)."""
import os, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
FILES = {
    "NotoKufiArabic-Bold.ttf": "https://raw.githubusercontent.com/notofonts/noto-fonts/main/unhinted/ttf/NotoKufiArabic/NotoKufiArabic-Bold.ttf",
    "DejaVuSans-Bold.ttf": "https://raw.githubusercontent.com/matplotlib/matplotlib/main/lib/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf",
}
for name, url in FILES.items():
    dst = os.path.join(HERE, name)
    if not os.path.exists(dst):
        urllib.request.urlretrieve(url, dst)
        print("downloaded", name, os.path.getsize(dst))
