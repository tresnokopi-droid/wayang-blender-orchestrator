import json,pathlib
for f in pathlib.Path('episodes').rglob('storyboard.json'):
 d=json.loads(f.read_text()); assert d['fakta_inti']; print(f,len(d['shots']),'shot OK')
print('Storyboard OK')
