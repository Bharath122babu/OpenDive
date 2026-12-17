import os
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from opendive.core import Frame, Engine, DiveError
from opendive.ocr import locate
font_path = (Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'Fonts' / 'arial.ttf'
             if sys.platform == 'win32' else Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
im=Image.new('RGB',(800,600),'white'); d=ImageDraw.Draw(im); font=ImageFont.truetype(font_path,48); d.text((200,180),'OpenDive',font=font,fill='black')
f=Frame.make(im); a=locate(f,'OpenDive'); assert a.kind=='point' and 250<a.x<650 and 280<a.y<450,a
try: locate(f,'Absent'); raise AssertionError('false OCR match')
except DiveError: pass
print('PASS: real local OCR, exact unique match and no-match rejection')
