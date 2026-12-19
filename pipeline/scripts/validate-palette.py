import json,pathlib
p=json.loads(pathlib.Path('palette.json').read_text())
print('Palette OK',p['rules'])
