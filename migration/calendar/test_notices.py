from notices import connect,save,approve,withdraw,snapshot
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image
import sqlite3,json
with TemporaryDirectory() as tmp:
    folder=Path(tmp)
    db=connect(folder)
    Image.new('RGB',(80,80),'grey').save(folder/'fake.jpg')
    data=dict(title='Synthetic',publisher='A',date='2028-02-29',deadline='2028-02-29 14:00',avatar='fake.jpg',details='example',notes='local only')
    save(db,'n1',data,folder)
    save(db,'n1',data,folder)
    assert snapshot(db)==b'[]\n'
    try:save(db,'n2',dict(data,title='SYN THETIC'),folder)
    except sqlite3.IntegrityError:pass
    else:raise AssertionError('Duplicate')
    approve(db,'n1')
    before=snapshot(db)
    assert b'avatar' not in before and b'notes' not in before
    save(db,'n1',dict(data,details='updated'),folder)
    assert snapshot(db)==before
    db.close()
    db=connect(folder)
    assert snapshot(db)==before
    approve(db,'n1',True)
    event,=json.loads(snapshot(db))
    assert event['details']=='updated' and event['avatar'].startswith('data:image/jpeg;base64,')
    withdraw(db,'n1')
    assert snapshot(db)==b'[]\n'
    db.close()
print('Private drafts, deduplication, approval, persistence, avatar and withdrawal OK')
