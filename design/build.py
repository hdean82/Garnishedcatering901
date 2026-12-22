"""Builds the three design mockups from the real page markup in index.html, so the words are always the live ones.
Usage: python3 design/build.py OUT_DIR"""
import re,sys,shutil
from pathlib import Path
root=Path(__file__).resolve().parent.parent;out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
src=(root/'index.html').read_text()
css=src[src.index('<style>')+7:src.index('</style>')]
header=src[src.index('<header class="site-header">'):src.index('<div id="publicLanding"')]
home=src[src.index('<div id="publicLanding"'):src.index('<div id="contactLanding"')]
contact=src[src.index('<div id="contactLanding"'):src.index('<div id="authBox"')]
fix=lambda h:h.replace('style="display:none"','',1)
for d in 'abcdef':
    for mode,body in(('home',home),('contact',contact)):
        extra=(root/f'design/{d}.css').read_text()
        (out/f'{d}-{mode}.html').write_text(f'<!doctype html><html lang="en" data-mode="{mode}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>{css}\n{extra}</style></head><body>{header}{fix(body)}</body></html>')
shutil.copytree(root/'design/fonts',out/'fonts',dirs_exist_ok=True)
shutil.copytree(root/'assets',out/'assets',dirs_exist_ok=True)
shutil.copytree(root/'design/greens',out/'greens',dirs_exist_ok=True)
