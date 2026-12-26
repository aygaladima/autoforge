"""Run with python check.py <converted directory>. Requires local worker image."""
from datetime import datetime
from pathlib import Path
import subprocess, sys, tempfile
import fitz, openpyxl

if not __debug__:
    raise SystemExit("Run with assertions enabled")
base = Path(sys.argv[1])
masters = Path(__file__).resolve().parents[1]
names = {"cash":"cash13-v1", "stock":"reorder-v1", "billing":"followup-v1"}
def inspect(folder, stem, expected):
    path = folder / (stem+'.xlsx')
    sheet = openpyxl.load_workbook(path,data_only=True).active
    values = [sheet[k+'7'].value for k in 'ACEG']
    assert values == expected, (stem,values,expected)
    assert not any(c.data_type=='e' for row in sheet for c in row)
    formulas=openpyxl.load_workbook(path).active
    n=sum(c.data_type=='f' for row in formulas for c in row)
    key, _, variant = stem.partition("-")
    if variant:
        original = masters / names[key] / ("Working copy.xlsx" if variant=="blank" else "Worked example.xlsx")
        reference = openpyxl.load_workbook(original).active
        assert list(reference.values) == list(formulas.values), stem
        assert list(openpyxl.load_workbook(original,data_only=True).active.values) == list(sheet.values), stem
    assert n==(56 if stem.startswith('cash') else 44), n
    with fitz.open(path.with_suffix('.pdf')) as doc:
        text=doc[0].get_text()
        assert len(doc)==1 and 'WORKING NOTES' in text and 'Version 1.0' in text
        assert not any(t in text for t in ('###','Err:','#VALUE!','#REF!'))
    print(stem, values, n, 'formulas, one PDF page')
    return sheet

with tempfile.TemporaryDirectory() as temp:
    src=Path(temp)/'input'
    src.mkdir()
    dest=Path(temp)/'out'
    for key,values in [('cash',[1935,-180,680,735]),('stock',[4,53,98.5,0]),('billing',[775,153,350,0])]:
        inspect(base,key+'-example',values)
        inspect(base,key+'-blank',[0]*4)
        book=openpyxl.load_workbook(base/(key+'-blank.xlsx'))
        s=book.active
        today=datetime(2027,1,4)
        past=datetime(2027,1,3)
        if key=='cash':
            s['C5'],s['E5'],s['G5']=today,100,50
            s['D10'],s['C11']=120,80
        else:
            if key=='billing':
                s['C5']=today
                rows=[['A','Co','Invoice',past,100,30],['B','Co','Quote',past,50,0],
                      ['C','Co','Invoice',today,5,0],['D','Co','Quote',today,30,0],
                      ['E','Co','Invoice',today,10,15],['F','Co','Invoice',today,15,15],
                      ['G','Co','Quote',today,10,0],['G','Co','Quote',today,10,0]]
            else:
                rows=[['A',1,2,3,8,2],['B',4,0,3,9,1],['C',1,0,3,2,1],
                      ['D',1,0,2,4,1],['D',1,0,2,4,1],['E',0,0,1,5,None]]
            for i,row in enumerate(rows,10):
                for j,v in enumerate(row,1):
                    s.cell(i,j).value=v
        book.save(src/(key+'.xlsx'))
    subprocess.run(['bash',str(Path(__file__).with_name('convert.sh')),src,dest],check=True)
    assert inspect(dest,'cash',[60,-20,70,-40])['B11'].value==-20
    assert inspect(dest,'stock',[6,5,10,4])['G11'].value==0
    b=inspect(dest,'billing',[75,30,70,3])
    assert [b['H'+str(i)].value for i in range(10,18)]==['Collect','Expired','Monitor','Follow up','Check','Paid','Check','Check']
    print('PASS')
