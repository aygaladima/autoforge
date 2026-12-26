"""Generate private review sources. Use XlsxWriter 3.2.9 and a fresh directory."""
from datetime import datetime
from pathlib import Path
import sys
import xlsxwriter

DATA = {
    "cash": ("13-week cash forecast", "Identify weeks when cash falls below a minimum cash reserve.",
             ["Week of", "Opening", "Receipts", "Payroll", "Purchases", "Other out", "Closing", "Reserve gap"]),
    "stock": ("Stock & reorder planner", "Review current stock, incoming units and the cost of replenishing each line.",
              ["Item / SKU", "On hand", "On order", "Trigger", "Target", "Unit cost", "Buy units", "Buy cost"]),
    "billing": ("Quote & invoice follow-up", "Separate open quotes from money owed. Update the review date before each collection round.",
                ["Reference", "Customer", "Type", "Due / expiry", "Value", "Paid", "Open USD", "Next action"]),
}
MONEY = '#,##0.00;[Red](#,##0.00);"-"'
DATE = "dd mmm yyyy"


def build(folder, key, example):
    title, subtitle, labels = DATA[key]
    cash, stock = key == "cash", key == "stock"
    last = 22 if cash else 29
    book = xlsxwriter.Workbook(folder / (key + ("-example" if example else "-blank") + ".xlsx"))
    ws = book.add_worksheet("Plan")
    ws.hide_gridlines(2)
    ws.set_landscape()
    ws.set_paper(9)
    ws.fit_to_pages(1, 1)
    ws.set_margins(.3,.3,.32,.55)
    ws.set_footer("&LAutoForge    /    Business tools&RVersion 1.0    •    USD", {"margin": .24})
    ws.set_zoom(90)
    ws.freeze_panes(9, 1)
    ws.print_area(0, 0, last+3, 7)
    for i, width in enumerate([19,20,15,19,15,15,16,20]):
        ws.set_column(i,i,width)

    def style(bg, fg, size=11, bold=False, align="left", number=None):
        spec=dict(font_name="Liberation Sans",font_size=size,bold=bold,font_color=fg,
                  bg_color=bg,align=align,valign="vcenter",indent=1,bottom=1,bottom_color="#FFFFFF")
        if number:
            spec["num_format"]=number
        return book.add_format(spec)

    navy, teal, white = "#112F43", "#006959", "#FFFFFF"
    head = style(navy,white,10,True)
    note = style("#F2F5F6",navy,10)
    date = style("#E3F2FF","#13568E",11,True,"right",DATE)
    blue = style("#E3F2FF","#13568E",11,True,"right",MONEY)
    def band(row, text, fmt, height):
        ws.merge_range("A%d:H%d"%(row,row),text,fmt)
        ws.set_row(row-1,height)
    band(1,"AUTOFORGE     /     SMALL BUSINESS                                         "+("WORKED EXAMPLE" if example else "WORKING COPY")+"     /     USD",style(teal,white,10,True),21)
    band(2,title,style(navy,white,22,True),35)
    band(3,subtitle,note,21)
    ws.set_row(3,6)
    if stock:
        band(5,"BLUE   Enter quantities and cost.      GREEN   Suggested order.      CHECK   Target must be at least the trigger.",note,23)
    else:
        ws.merge_range("A5:B5","First Monday" if cash else "Review date",head)
        ws.write("C5",datetime(2027,1,4) if example else None,date)
        ws.data_validation("C5",dict(validate="date",criteria="between",minimum=datetime(2000,1,1),maximum=datetime(2099,12,31)))
        if cash:
            ws.write("D5","Opening USD",head)
            ws.write("E5",1200 if example else None,blue)
            ws.write("F5","Reserve",head)
            ws.write("G5",500 if example else None,blue)
            ws.data_validation("G5",dict(validate="decimal",criteria=">=",value=0))
            ws.write("H5","USD",note)
        else:
            ws.merge_range("D5:H5","Use Quote or Invoice. Enter one unique reference per row.",note)
        ws.set_row(4,23)
    if cash:
        metrics=[("FINAL CASH","G22"),("LOWEST CLOSE","MIN(G10:G22)"),("PEAK GAP","MAX(H10:H22)"),("NET CHANGE","G22-E5")]
    elif stock:
        metrics=[("ITEMS",'COUNTA(A10:A29)'),("UNITS TO BUY","SUM(G10:G29)"),("ORDER COST","SUM(H10:H29)"),("CHECK ROWS",'COUNTIF(G10:G29,"Check")')]
    else:
        metrics=[("OPEN INVOICES",'SUMIF(C10:C29,"Invoice",G10:G29)'),("OPEN QUOTES",'SUMIF(C10:C29,"Quote",G10:G29)'),("OVERDUE USD",'SUMIF(H10:H29,"Collect",G10:G29)'),("CHECK ROWS",'COUNTIF(H10:H29,"Check")')]
    for i,(label,formula) in enumerate(metrics):
        ws.merge_range(5,2*i,5,2*i+1,label,style(teal,white,9,True))
        fmt=style("#D9F2E8",teal,15,True,"left","0" if (stock and i!=2) or (not cash and i==3) else MONEY)
        ws.merge_range(6,2*i,6,2*i+1,"",fmt)
        ws.write_formula(6,2*i,"="+formula,fmt)
    for row,height in [(5,18),(6,28),(7,6),(8,21)]:
        ws.set_row(row,height)
    ws.write_row("A9",labels,head)
    if cash:
        rows=[[v,450,800 if i in (2,7) else 180,95] for i,v in enumerate([820,740,400,550,900,1100,850,300,990,1450,650,850,1800])]
    elif stock:
        rows=[["A5 pad",8,4,15,40,2.5],["Blue pen",11,12,10,40,.6],["Gift box",0,0,5,15,1.4],["Mailers",12,3,15,25,.75]]
    else:
        rows=[["I-011","Fern Studio","Invoice",datetime(2026,12,21),650,300],["Q-017","Gallery","Quote",datetime(2027,1,31),153,0],["I-019","River Co","Invoice",datetime(2027,1,8),425,0],["I-018","Oak Co","Invoice",datetime(2027,1,3),100,100]]
    for r in range(10,last+1):
        ws.set_row(r-1,23 if cash else 18)
        if cash:
            formulas={0:f'=IF($C$5="","",$C$5+{(r-10)*7})',1:"=$E$5" if r==10 else f"=G{r-1}",6:f"=B{r}+C{r}-SUM(D{r}:F{r})",7:f"=MAX(0,$G$5-G{r})"}
        elif stock:
            formulas={6:f'=IF(COUNTA(A{r}:F{r})=0,"",IF(OR(A{r}="",COUNT(B{r}:F{r})<>5,E{r}<D{r},MIN(B{r}:F{r})<0,COUNTIF(A$10:A$29,A{r})>1),"Check",IF(B{r}+C{r}<=D{r},MAX(0,E{r}-B{r}-C{r}),0)))',7:f'=IF(ISNUMBER(G{r}),G{r}*F{r},"")'}
        else:
            formulas={6:f'=IF(OR(H{r}="Check",H{r}="",H{r}="Expired"),"",E{r}-F{r})',7:f'=IF(COUNTA(A{r}:F{r})=0,"",IF(OR(A{r}="",B{r}="",COUNTIF(A$10:A$29,A{r})>1,COUNT(D{r}:F{r})<>3,$C$5="",MIN(E{r}:F{r})<0,F{r}>E{r},AND(C{r}="Quote",F{r}<>0)),"Check",IF(C{r}="Quote",IF(D{r}<$C$5,"Expired","Follow up"),IF(C{r}="Invoice",IF(E{r}=F{r},"Paid",IF(D{r}<$C$5,"Collect","Monitor")),"Check"))))'}
        for i in range(8):
            output=i in formulas
            text=(not cash and (i==0 or (not stock and i in (1,2,7))))
            number=None if text else DATE if (cash and i==0 or not cash and not stock and i==3) else "0" if stock and i in (1,2,3,4,6) else MONEY
            fmt=style(("#E3F5EF" if output else "#EAF4FF") if r%2==0 else ("#F0FAF6" if output else "#F4F9FF"),teal if output else "#13568E",10,output,"left" if text else "right",number)
            if output:
                ws.write_formula(r-1,i,formulas[i],fmt)
            else:
                value=rows[r-10][i-(2 if cash else 0)] if example and r-10<len(rows) else None
                ws.write(r-1,i,value,fmt)
    for area,kind in ([("C10:F22","decimal")] if cash else [("B10:E29","integer"),("F10:F29","decimal")] if stock else [("E10:F29","decimal")]):
        ws.data_validation(area,dict(validate=kind,criteria=">=",value=0,error_message="Use zero or a positive amount."))
    if not cash and not stock:
        ws.data_validation("C10:C29",dict(validate="list",source=["Quote","Invoice"]))
        ws.data_validation("D10:D29",dict(validate="date",criteria="between",minimum=datetime(2000,1,1),maximum=datetime(2099,12,31)))
    warning=book.add_format(dict(bg_color="#FFE4CA",font_color="#803200",bold=True))
    ws.conditional_format("G10:H"+str(last),dict(type="formula",criteria='=$H10>0' if cash else '=OR($G10="Check",$G10>0)*($A10<>"")' if stock else '=OR($H10="Collect",$H10="Check")',format=warning))
    tips={
        "cash":["Enter the first Monday, opening bank balance and minimum reserve. Use positive figures for payments.","Use actual collection dates. A gap is the extra cash needed to meet the reserve at that week’s close.","Blank flows count as zero. Review each week, especially before committing to a large purchase."],
        "stock":["Count each SKU once. Include confirmed incoming units only. Enter zero rather than leaving a field empty.","When on hand plus on order reaches or falls below the trigger, buy enough to reach target.","Resolve Check rows before using totals. Freight and tax are excluded. No orders are sent."],
        "billing":["Enter a review date and all six fields. Use zero for unpaid amounts. Use one reference per item.","Replace an accepted quote with its invoice. Clear declined quotes. Expired quotes are excluded.","Collect means past due. Correct Check rows before using totals. No reminders are sent."]}[key]
    band(last+1,"WORKING NOTES     /     Blue cells are inputs. Green cells calculate. A dash represents zero.",head,19)
    for i,t in enumerate(tips):
        band(last+2+i,f"0{i+1}     {t}",note,18)
    book.close()
    # Remove placeholder results so Calc computes formulas even on first import.
    from zipfile import ZipFile, ZIP_DEFLATED
    path = Path(book.filename)
    with ZipFile(path) as z, ZipFile(path.with_suffix(".tmp"), "w", ZIP_DEFLATED) as out:
        for name in z.namelist():
            raw = z.read(name)
            if name == "xl/worksheets/sheet1.xml":
                raw = raw.replace(b"</f><v>0</v>", b"</f>")
            out.writestr(name, raw)
    path.with_suffix(".tmp").replace(path)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir()
    for key in DATA:
        for example in (False, True):
            build(folder, key, example)
