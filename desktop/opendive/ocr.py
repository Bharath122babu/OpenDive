"""Optional local OCR: find an exact visible label, never click automatically."""
import csv, io, re, shutil, subprocess
from PIL import Image
from .core import Action, DiveError

def label_request(text):
    text = text.strip()
    match = re.fullmatch(r'(find|click) label (.{1,80})', text, re.I)
    if match is None:
        match = re.fullmatch(
            r'(find|click|point to) the (?:button|control) (?:labeled|labelled|named) "([^"\n]{1,80})"',
            text, re.I,
        )
    if match and match[2].strip():
        return ('click' if match[1].casefold() == 'click' else 'point', match[2].strip())
    return None


def query(text):
    request = label_request(text)
    return request[1] if request else None

def locate(frame, label):
    exe=shutil.which('tesseract')
    if not exe: raise DiveError('Install Tesseract OCR to use local find')
    try:
        # No shell, no user-controlled executable or arguments, and no image file written.
        result=subprocess.run([exe,'stdin','stdout','--psm','11','tsv'],input=frame.payload,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=8,check=True)
        if len(result.stdout)>1_000_000: raise DiveError('OCR output exceeds limit')
        rows=list(csv.DictReader(io.StringIO(result.stdout.decode('utf-8',errors='replace')),delimiter='\t'))
        with Image.open(io.BytesIO(frame.payload)) as im: w,h=im.size
        words=label.casefold().split(); found=[]; lines={}
        for row in rows:
            if row.get('level')=='5' and row.get('text','').strip() and float(row['conf'])>=50:
                key=tuple(row[k] for k in ('page_num','block_num','par_num','line_num'))
                lines.setdefault(key,[]).append(row)
        for line in lines.values():
            for i in range(len(line)-len(words)+1):
                group=line[i:i+len(words)]
                if [r['text'].casefold() for r in group]!=words: continue
                x=min(int(r['left']) for r in group); y=min(int(r['top']) for r in group)
                right=max(int(r['left'])+int(r['width']) for r in group); bottom=max(int(r['top'])+int(r['height']) for r in group)
                found.append(Action('point',max(0,min(1000,round((x+right)/2*1000/max(1,w-1)))),max(0,min(1000,round((y+bottom)/2*1000/max(1,h-1))))))
        if len(found)!=1: raise DiveError('No unique confident OCR match; try a more specific label')
        return found[0]
    except (subprocess.SubprocessError,OSError,ValueError,KeyError,TypeError): raise DiveError('Local OCR failed or timed out') from None
