import json, re
from datetime import datetime
from pathlib import Path

def timestamp(ms):
    minutes,seconds=divmod(ms,60000)
    return f'{minutes:02d}:{seconds//1000:02d}'+(f'.{seconds%1000:03d}' if seconds%1000 else '')

def draft(row,cfg=None):
    if cfg is None: cfg=json.loads(Path(__file__).with_name('metadata.json').read_text(encoding='utf-8-sig'))
    if not cfg['enabled']:
        return '', ''
    source=Path(row['source'])
    game=cfg['games'].get(source.parent.name,'Gaming')
    recorded=''
    match=re.search(r'(\d{4}\.\d\d\.\d\d) - (\d\d\.\d\d\.\d\d)',source.name)
    if match:
        try:
            date=datetime.strptime(match[0],'%Y.%m.%d - %H.%M.%S')
            recorded=f'Recorded {date:%Y-%m-%d at %H:%M:%S}.\n'
        except ValueError:
            pass
    span=json.loads(row['selection'] or 'null')
    selection='Full recording.' if not span else f'Clip range {timestamp(span[0])} to {timestamp(span[1])}.'
    values=dict(game=game,recorded=recorded,selection=selection,duration=f"{row['seconds']:.3f}".rstrip('0').rstrip('.')+'s')
    return tuple(cfg[k].format_map(values).strip() for k in ('title','description'))

def review(row):
    title,description=draft(row)
    print('Suggested title and description',title,description,sep='\n')
    title=input('Title (Enter keeps suggestion) > ').strip() or title
    replacement=input('Description (Enter keeps suggestion, - clears) > ').strip()
    description='' if replacement=='-' else replacement or description
    if not 1<=len(title)<=100 or len(description.encode())>5000 or any(c in title+description for c in '<>'):
        raise ValueError('Check title (1-100 characters), description (5000 bytes max) and remove angle brackets.')
    return title,description
